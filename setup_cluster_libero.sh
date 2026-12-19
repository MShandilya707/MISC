#!/usr/bin/env bash
# Install and render-test LIBERO in its own Python 3.8 environment.
set -euo pipefail

if [[ "${1:-}" == "--help" ]]; then
    printf 'Usage: bash setup_cluster_libero.sh [egl|osmesa]\nDefault: egl. Requires the laptop download tunnel on 127.0.0.1:18080.\n'
    exit 0
fi
if (( $# > 1 )); then
    printf 'Use --help for supported arguments.\n' >&2
    exit 2
fi
misc_backend="${1:-egl}"
case "$misc_backend" in egl|osmesa) ;; *) printf 'Expected egl or osmesa.\n' >&2; exit 2 ;; esac
for misc_tool in git uv python3 tee realpath; do
    command -v "$misc_tool" >/dev/null || { printf 'Missing tool: %s\n' "$misc_tool" >&2; exit 1; }
done
misc_script="$(realpath "${BASH_SOURCE[0]}")"
misc_root="$(realpath "$HOME/misc")"
misc_repo="$misc_root/openpi"
misc_stamp="$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$misc_root/logs" "$misc_root/cache/uv" "$misc_root/python"
misc_log="$misc_root/logs/cluster_libero_setup_${misc_stamp}.log"
misc_freeze="$misc_root/logs/cluster_libero_setup_${misc_stamp}.freeze.txt"
exec > >(tee "$misc_log") 2>&1
printf 'Setup log: %s\nWorkspace: %s\nRendering backend: %s\n' "$misc_log" "$misc_root" "$misc_backend"
df -h "$misc_root"
if [[ "$(git -C "$misc_repo" rev-parse HEAD)" != 215abfb217dbac7d5f1273282331b9b1866c0479 ]]; then
    printf 'Unexpected OpenPI checkout; inspect before installing simulator dependencies.\n' >&2
    exit 1
fi
if [[ "$(git -C "$misc_repo/third_party/libero" rev-parse HEAD)" != f78abd68ee283de9f9be3c8f7e2a9ad60246e95c ]]; then
    printf 'Unexpected LIBERO submodule; inspect before installing simulator dependencies.\n' >&2
    exit 1
fi

export http_proxy=http://127.0.0.1:18080
export https_proxy="$http_proxy" HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export all_proxy="$http_proxy" ALL_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,::1 NO_PROXY=localhost,127.0.0.1,::1
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=http.proxy GIT_CONFIG_VALUE_0="$http_proxy"
export GIT_CONFIG_KEY_1=http.https://github.com/.proxy GIT_CONFIG_VALUE_1="$http_proxy"
export UV_CACHE_DIR="$misc_root/cache/uv"
export UV_PYTHON_INSTALL_DIR="$misc_root/python"
export UV_LINK_MODE=copy UV_HTTP_TIMEOUT=300
export LIBERO_CONFIG_PATH="$misc_root/libero-config"
export MUJOCO_GL="$misc_backend" PYOPENGL_PLATFORM="$misc_backend"
export MPLBACKEND=Agg PYNPUT_BACKEND=dummy

cd "$misc_repo"
uv python install 3.8.20
misc_sim="$misc_repo/examples/libero/.venv"
if [[ ! -e "$misc_sim" ]]; then
    uv venv --python 3.8.20 "$misc_sim"
fi
if [[ ! -x "$misc_sim/bin/python" ]]; then
    printf 'Existing simulator environment is incomplete; inspect it before proceeding.\n' >&2
    exit 1
fi
"$misc_sim/bin/python" -I -c 'import sys; assert sys.version_info[:2] == (3, 8), sys.version; print(sys.version)'
uv pip install --python "$misc_sim/bin/python" \
    -r examples/libero/requirements.txt -r third_party/libero/requirements.txt \
    -e packages/openpi-client -e third_party/libero \
    --extra-index-url https://download.pytorch.org/whl/cu113 \
    --index-strategy unsafe-best-match
uv pip check --python "$misc_sim/bin/python"
uv pip freeze --python "$misc_sim/bin/python" > "$misc_freeze"

"$misc_sim/bin/python" -I -u - "$misc_script" "$misc_log" "$misc_freeze" <<'PY'
import ctypes.util
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import traceback

root = (Path.home() / 'misc').resolve()
repo = root / 'openpi'
output = root / 'runs' / ('cluster_render_check_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S_%fZ'))
output.mkdir(parents=True, exist_ok=False)
path = output / 'report.json'
report = {'completed': False, 'host': platform.node(), 'python': sys.version,
          'backend': os.environ['MUJOCO_GL'], 'log': sys.argv[2],
          'installer_sha256': hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest(),
          'package_freeze': sys.argv[3],
          'package_freeze_sha256': hashlib.sha256(Path(sys.argv[3]).read_bytes()).hexdigest(),
          'graphics_libraries': {name: ctypes.util.find_library(name) for name in ('EGL', 'GL', 'OSMesa')},
          'egl_vendor_files': [str(p) for p in Path('/usr/share/glvnd/egl_vendor.d').glob('*.json')],
          'not_tested': ['policy-controlled episode', 'task success', 'replay', 'cross-host image equivalence']}
env = None
print('Output:', output, flush=True)
try:
    import numpy as np
    import yaml
    import imageio

    libero_root = repo / 'third_party/libero/libero/libero'
    datasets = root / 'data/libero'
    datasets.mkdir(parents=True, exist_ok=True)
    config = {'benchmark_root': str(libero_root), 'bddl_files': str(libero_root / 'bddl_files'),
              'init_states': str(libero_root / 'init_files'), 'assets': str(libero_root / 'assets'),
              'datasets': str(datasets)}
    for key, value in config.items():
        if not Path(value).is_dir():
            raise RuntimeError('Missing LIBERO {} directory: {}'.format(key, value))
    config_dir = Path(os.environ['LIBERO_CONFIG_PATH'])
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / 'config.yaml'
    if config_file.exists():
        if yaml.safe_load(config_file.read_text()) != config:
            raise RuntimeError('Existing LIBERO paths differ; inspect config before changing it')
    else:
        config_file.write_text(yaml.safe_dump(config))
    report['libero_config'] = config

    import mujoco
    import robosuite
    from openpi_client import websocket_client_policy
    from libero.libero import benchmark
    from libero.libero.envs import OffScreenRenderEnv

    report.update({'mujoco': mujoco.__version__, 'robosuite': robosuite.__version__,
                   'numpy': np.__version__, 'policy_client_import_passed': True,
                   'openpi_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(repo), text=True).strip(),
                   'libero_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=str(repo / 'third_party/libero'), text=True).strip()})
    if (mujoco.__version__ != '3.2.3' or robosuite.__version__ != '1.4.1' or np.__version__ != '1.22.4'):
        raise RuntimeError('Unexpected core simulator versions')
    np.random.seed(7)
    suite = benchmark.get_benchmark_dict()['libero_spatial']()
    task = suite.get_task(0)
    report.update({'task_id': 0, 'init_state_id': 0, 'seed': 7, 'task': task.language})
    print('Task:', task.language, flush=True)
    env = OffScreenRenderEnv(bddl_file_name=str(libero_root / 'bddl_files' / task.problem_folder / task.bddl_file),
                             camera_heights=256, camera_widths=256)
    env.seed(7)
    env.reset()
    observation = env.set_init_state(suite.get_task_init_states(0)[0])
    for _ in range(10):
        observation, _, done, _ = env.step([0.0] * 6 + [-1.0])
        if done:
            raise RuntimeError('Environment ended during settling')
    report['controller'] = type(env.robots[0].controller).__name__
    report['control_frequency_hz'] = float(env.env.control_freq)
    if report['controller'] != 'OperationalSpaceController' or report['control_frequency_hz'] != 20:
        raise RuntimeError('Unexpected controller or simulation frequency')
    state = np.array(env.get_sim_state(), copy=True)
    if not np.isfinite(state).all():
        raise RuntimeError('Nonfinite simulator state')
    frames = {}
    report['cameras'] = {}
    for camera in ('agentview_image', 'robot0_eye_in_hand_image'):
        frame = np.array(observation[camera], copy=True)
        if frame.shape != (256, 256, 3) or frame.dtype != np.uint8 or int(np.ptp(frame)) == 0:
            raise RuntimeError('Invalid or uniform camera output: ' + camera)
        frames[camera] = frame
        imageio.imwrite(str(output / (camera + '.png')), np.ascontiguousarray(frame[::-1, ::-1]))
        report['cameras'][camera] = {'shape': list(frame.shape), 'dtype': str(frame.dtype),
            'minimum': int(frame.min()), 'maximum': int(frame.max()),
            'raw_sha256': hashlib.sha256(frame.tobytes()).hexdigest()}
        print('Saved:', output / (camera + '.png'), flush=True)
    np.savez_compressed(str(output / 'raw_observations.npz'), simulator_state=state, **frames)
    report['png_orientation'] = 'both axes flipped, matching policy display preprocessing; NPZ retains native arrays'
    try:
        from OpenGL import GL
        report['opengl'] = {}
        for name, enum in (('vendor', GL.GL_VENDOR), ('renderer', GL.GL_RENDERER), ('version', GL.GL_VERSION)):
            value = GL.glGetString(enum)
            report['opengl'][name] = value.decode('utf-8', errors='replace') if isinstance(value, bytes) else str(value)
    except Exception as error:
        report['opengl_query_error'] = str(error)
    report['completed'] = True
except Exception:
    report['error'] = traceback.format_exc()
    raise
finally:
    try:
        if env is not None:
            env.close()
    except Exception:
        report['completed'] = False
        report['cleanup_error'] = traceback.format_exc()
    path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
if not report['completed']:
    raise RuntimeError('Renderer cleanup failed; inspect ' + str(path))
print('LIBERO RENDER TEST PASSED', flush=True)
print('Report:', path, flush=True)
PY
printf 'SIMULATOR ENVIRONMENT READY. Policy-client integration and replay checks remain next.\n'
