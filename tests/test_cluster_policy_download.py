"""Real file integrity and failed-download preservation; no GPU/network needed."""
import base64
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import smoke_cluster_policy as smoke


def metadata(data):
    return {'size': len(data), 'md5Hash': base64.b64encode(hashlib.md5(data).digest()).decode(),
            'generation': '1', 'type': 'file'}


class FakeFS:
    def __init__(self, body=b'correct', error=False):
        self.body, self.error, self.calls = body, error, 0

    def get_file(self, remote, local, **kwargs):
        self.calls += 1
        Path(local).write_bytes(self.body)
        if self.error:
            raise OSError('interrupted')


class ClusterDownloadTests(unittest.TestCase):
    def test_crc32c_only_composite_uses_standard_vector_and_repairs_corruption(self):
        # CRC32C('123456789') = 0xE3069283; GCS encodes its big-endian bytes.
        data = b'123456789'
        info = {'size': 9, 'crc32c': '4waSgw==', 'generation': '1', 'type': 'file'}
        class FS(FakeFS):
            def info(self, path):
                return metadata(b'token')
            def find(self, path, **kwargs):
                return {path + '/composite': info}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fs = FS(data)
            objects = smoke.inventory(fs)
            name = 'openpi-assets/checkpoints/pi05_libero/composite'
            self.assertNotIn('md5Hash', objects[name])
            checked, reused = smoke.download_file(fs, root, name, objects[name])
            self.assertFalse(reused)
            self.assertEqual(checked['crc32c'], '4waSgw==')
            self.assertEqual(checked['sha256'], hashlib.sha256(data).hexdigest())
            _, reused = smoke.download_file(fs, root, name, objects[name])
            self.assertTrue(reused)
            (root / name).write_bytes(b'123456780')
            self.assertIsNone(smoke.verified_file(root / name, objects[name]))
            smoke.download_file(fs, root, name, objects[name])
            self.assertEqual((root / name).read_bytes(), data)
            self.assertEqual(fs.calls, 2)

    def test_every_published_checksum_is_required_to_match(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'file'
            data = b'123456789'
            path.write_bytes(data)
            both = dict(metadata(data), crc32c='4waSgw==')
            self.assertIsNotNone(smoke.verified_file(path, both))
            self.assertIsNone(smoke.verified_file(path, dict(both, crc32c='AAAAAA==')))
            self.assertIsNone(smoke.verified_file(path, dict(both, md5Hash=metadata(b'wrong')['md5Hash'])))
            with self.assertRaisesRegex(ValueError, 'published source checksum'):
                smoke.verified_file(path, {'size': len(data)})

    def test_corrupt_crc32c_download_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / 'file'
            path.write_bytes(b'previous')
            info = {'size': 9, 'crc32c': '4waSgw==', 'generation': '1'}
            with self.assertRaisesRegex(RuntimeError, 'checksum/size'):
                smoke.download_file(FakeFS(b'123456780'), root, 'file', info)
            self.assertEqual(path.read_bytes(), b'previous')

    def test_verified_download_reuse_and_same_size_corruption_repair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fs = FakeFS()
            checked, reused = smoke.download_file(fs, root, 'bucket/model/file', metadata(b'correct'))
            self.assertFalse(reused)
            self.assertEqual(checked['sha256'], hashlib.sha256(b'correct').hexdigest())
            _, reused = smoke.download_file(fs, root, 'bucket/model/file', metadata(b'correct'))
            self.assertTrue(reused)
            self.assertEqual(fs.calls, 1)
            (root / 'bucket/model/file').write_bytes(b'corrupt')
            _, reused = smoke.download_file(fs, root, 'bucket/model/file', metadata(b'correct'))
            self.assertFalse(reused)
            self.assertEqual(fs.calls, 2)

    def test_corrupt_or_interrupted_download_never_replaces_previous_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / 'bucket/file'
            path.parent.mkdir()
            path.write_bytes(b'previous')
            for fs, error in ((FakeFS(b'corrupt'), RuntimeError), (FakeFS(b'partial', True), OSError)):
                with self.assertRaises(error):
                    smoke.download_file(fs, root, 'bucket/file', metadata(b'correct'))
                self.assertEqual(path.read_bytes(), b'previous')

    def test_inventory_rejects_bad_paths_and_missing_source_checksums(self):
        class FS:
            def __init__(self, name, info):
                self.name, self.detail = name, info
            def info(self, path):
                return metadata(b'token')
            def find(self, path, **kwargs):
                return {self.name: self.detail}
        for name, info in [
            ('openpi-assets/checkpoints/pi05_libero/../escape', metadata(b'x')),
            ('wrong-prefix/file', metadata(b'x')),
            ('openpi-assets/checkpoints/pi05_libero/file', {'size': 1}),
            ('openpi-assets/checkpoints/pi05_libero/file', {'size': 1, 'crc32c': 'YQ=='}),
        ]:
            with self.assertRaises(ValueError):
                smoke.inventory(FS(name, info))

    def test_asset_destination_cannot_escape_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            fs = FakeFS()
            with self.assertRaises(ValueError):
                smoke.download_file(fs, Path(temporary), '../escape', metadata(b'correct'))
            self.assertEqual(fs.calls, 0)


if __name__ == '__main__':
    unittest.main()
