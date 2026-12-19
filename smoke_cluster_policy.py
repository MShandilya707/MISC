#!/usr/bin/env python3
"""Download public pi05 assets through the setup tunnel and test synthetic inference.

Run with ~/misc/openpi/.venv/bin/python. No simulator or robot is contacted.
Completed files are checked before reuse; partial files are never model inputs.
"""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import time
import traceback


ASSETS = (('big_vision/paligemma_tokenizer.model', False),
          ('openpi-assets/checkpoints/pi05_libero', True))
REVISION = '215abfb217dbac7d5f1273282331b9b1866c0479'


def write_json(path, value):
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def inventory(fs):
    objects = {}
    for root, directory in ASSETS:
        listed = fs.find(root, detail=True) if directory else {root: fs.info(root)}
        for name, info in sorted(listed.items()):
            if info.get('type') == 'directory' or name.endswith('/'):
                continue
            relative = PurePosixPath(name)
            if (relative.is_absolute() or '..' in relative.parts or '\\' in name
                    or not (name.startswith(root + '/') if directory else name == root)):
                raise ValueError('Unexpected public-asset path: ' + name)
            checksums = {key: info[key] for key in ('md5Hash', 'crc32c') if info.get(key)}
            if not checksums:
                raise ValueError('Missing source checksum; inspect metadata before downloading: ' + name)
            for key, value in checksums.items():
                if len(base64.b64decode(value, validate=True)) != {'md5Hash': 16, 'crc32c': 4}[key]:
                    raise ValueError('Invalid source checksum: ' + name)
            if int(info['size']) < 0:
                raise ValueError('Invalid source size: ' + name)
            objects[name] = {'size': int(info['size']), **checksums,
                             'generation': str(info.get('generation', ''))}
        if not any(name.startswith(root + '/') if directory else name == root for name in objects):
            raise ValueError('Public asset is empty: ' + root)
    return objects


def verified_file(path, info):
    if not path.is_file() or path.stat().st_size != info['size']:
        return None
    checksums = {}
    if info.get('md5Hash'):
        checksums['md5Hash'] = hashlib.md5(usedforsecurity=False)
    if info.get('crc32c'):
        import google_crc32c
        checksums['crc32c'] = google_crc32c.Checksum()
    if not checksums:
        raise ValueError('A published source checksum is required')
    fingerprint = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b''):
            for checksum in checksums.values():
                checksum.update(block)
            fingerprint.update(block)
    if any(base64.b64encode(checksum.digest()).decode('ascii') != info[key]
           for key, checksum in checksums.items()):
        return None
    return {'sha256': fingerprint.hexdigest(), **info}


def download_file(fs, cache, name, info, callback=None):
    cache = Path(cache).resolve()
    path = (cache / name).resolve()
    if not path.is_relative_to(cache):
        raise ValueError('Asset destination escapes the cache')
    checked = verified_file(path, info)
    if checked is not None:
        return checked, True
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.download')
    options = {'callback': callback} if callback is not None else {}
    fs.get_file(name, str(temporary), **options)
    checked = verified_file(temporary, info)
    if checked is None:
        raise RuntimeError('Downloaded file failed its source checksum/size: ' + name)
    temporary.replace(path)
    return checked, False


def main():
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError('Use the project policy environment, Python 3.11')
    root = Path.home() / 'misc'
    repo = root / 'openpi'
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(repo), text=True).strip()
    if actual != REVISION:
        raise RuntimeError('Unexpected OpenPI revision; inspect the policy environment first')
    for key in ('http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'all_proxy', 'ALL_PROXY'):
        os.environ[key] = 'http://127.0.0.1:18080'
    os.environ['NO_PROXY'] = os.environ['no_proxy'] = 'localhost,127.0.0.1,::1'
    os.environ['XLA_PYTHON_CLIENT_PREALLOCATE'] = 'false'
    cache = (root / 'cache/openpi').resolve()
    cache.mkdir(parents=True, exist_ok=True)
    os.environ['OPENPI_DATA_HOME'] = str(cache)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ')
    output = root / 'runs' / ('cluster_policy_smoke_' + stamp)
    output.mkdir(parents=True, exist_ok=False)
    report = {'completed': False, 'download_check_version': 2,
              'host': platform.node(), 'python': sys.version,
              'openpi_commit': actual, 'cache': str(cache), 'synthetic_input_only': True,
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'not_tested': ['simulation rendering', 'task success', 'cross-host reproducibility',
                             'full-trajectory policy repeatability']}
    path = output / 'report.json'
    write_json(path, report)
    print('Output:', output, flush=True)
    try:
        import gcsfs
        import google_crc32c
        from filelock import FileLock
        from fsspec.callbacks import TqdmCallback
        import jax
        import numpy as np
        from openpi.policies import policy_config
        from openpi.training import config

        if jax.default_backend() != 'gpu' or jax.__version__ != '0.5.3':
            raise RuntimeError('Expected JAX 0.5.3 using GPU')
        if google_crc32c.value(b'123456789') != 0xE3069283:
            raise RuntimeError('CRC32C library failed its standard-vector check')
        report['jax'] = jax.__version__
        report['devices'] = [str(device) for device in jax.devices()]
        # aiohttp does not assume that it should read the shell proxy variables.
        fs = gcsfs.GCSFileSystem(token='anon', session_kwargs={'trust_env': True},
                                skip_instance_cache=True)
        with FileLock(str(cache / '.misc-pi05-download.lock'), timeout=1):
            objects = inventory(fs)
            report['source_checksum_counts'] = {
                'with_md5': sum('md5Hash' in info for info in objects.values()),
                'with_crc32c': sum('crc32c' in info for info in objects.values()),
                'crc32c_only': sum('crc32c' in info and 'md5Hash' not in info for info in objects.values()),
            }
            print('Public assets: {} files, {:.2f} GiB'.format(
                len(objects), sum(info['size'] for info in objects.values()) / 2**30), flush=True)
            print('Published source checksums:', report['source_checksum_counts'], flush=True)
            report['assets'] = {}
            for index, (name, info) in enumerate(objects.items(), 1):
                print('[{}/{}] {}'.format(index, len(objects), name), flush=True)
                with TqdmCallback(tqdm_kwargs={'desc': PurePosixPath(name).name,
                                             'unit': 'B', 'unit_scale': True}) as callback:
                    checked, reused = download_file(fs, cache, name, info, callback)
                report['assets'][name] = dict(checked, reused=reused)
                write_json(path, report)
            fs.invalidate_cache()
            if inventory(fs) != objects:
                raise RuntimeError('Public asset metadata changed during download; review before inference')
        print('MODEL ASSETS VERIFIED', flush=True)
        checkpoint = cache / 'openpi-assets/checkpoints/pi05_libero'
        print('Loading pi05_libero from', checkpoint, flush=True)
        trained = policy_config.create_trained_policy(config.get_config('pi05_libero'), checkpoint)
        sys.path.insert(0, str(root / 'code'))
        from serve_seeded_policy import SeededPolicy, PROTOCOL
        adapter = SeededPolicy(trained, jax.random.key)
        inputs = {'observation/image': np.zeros((224, 224, 3), dtype=np.uint8),
                  'observation/wrist_image': np.zeros((224, 224, 3), dtype=np.uint8),
                  'observation/state': np.zeros(8, dtype=np.float64),
                  'prompt': 'pick up the black bowl and place it on the plate', 'misc_policy_seed': 7}
        report['adapter_sha256'] = hashlib.sha256((root / 'code/serve_seeded_policy.py').read_bytes()).hexdigest()
        report['policy_seed'] = 7
        report['inferences'] = []
        actions = []
        for repeat in range(3):
            request = {key: value.copy() if isinstance(value, np.ndarray) else value for key, value in inputs.items()}
            start = time.monotonic()
            result = adapter.infer(request)
            action = np.array(result['actions'], copy=True)
            elapsed = time.monotonic() - start
            if (result.get('misc_policy_seed') != 7 or result.get('misc_seed_protocol') != PROTOCOL
                    or action.ndim != 2 or action.shape[0] < 5 or action.shape[1] != 7
                    or not np.isfinite(action).all()):
                raise RuntimeError('Invalid model output or missing seed acknowledgement')
            actions.append(action)
            difference = float(np.max(np.abs(action - actions[0]))) if action.shape == actions[0].shape else None
            report['inferences'].append({'repeat': repeat, 'shape': list(action.shape),
                'elapsed_seconds': elapsed, 'maximum_difference_from_first': difference})
            write_json(path, report)
            print('Inference {}: shape={} elapsed={:.3f}s difference={}'.format(
                repeat + 1, action.shape, elapsed, difference), flush=True)
        report['same_input_seed_outputs_match'] = all(
            action.dtype == actions[0].dtype and np.array_equal(action, actions[0]) for action in actions)
        np.savez_compressed(str(output / 'synthetic_actions.npz'), **{
            'repeat_{}'.format(i): action for i, action in enumerate(actions)})
        if not report['same_input_seed_outputs_match']:
            raise RuntimeError('Same-input/key inference differs within this process; stop before experiment collection')
        report['completed'] = True
    except Exception:
        report['error'] = traceback.format_exc()
        raise
    finally:
        write_json(path, report)
    print('PI05 MODEL INFERENCE PASSED', flush=True)
    print('Same input/key: 3/3 calls agree. Full trajectory controls remain pending.', flush=True)
    print('Report:', path, flush=True)


if __name__ == '__main__':
    main()
