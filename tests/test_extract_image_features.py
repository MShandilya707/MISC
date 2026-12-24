import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_image_features as ex
import failure_predictor as fp


class ExtractTests(unittest.TestCase):
    def test_pool_keeps_position(self):
        tokens = np.zeros((1, 256, 2))
        tokens[0, 0] = 16  # top-left patch
        pooled = ex.pool(tokens)
        self.assertEqual(pooled.shape, (1, 4, 4, 2))
        self.assertEqual(pooled[0, 0, 0, 0], 1)
        self.assertEqual(pooled[0, 3, 3, 0], 0)

    def test_extract_names_and_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "collect_x"
            cases = []
            for init in range(3):
                case_dir = folder / "task_00_init_{:03d}".format(init)
                case_dir.mkdir(parents=True)
                images = np.zeros((6, 8, 8, 3), np.uint8)
                images[:] = np.arange(6)[:, None, None, None] + 10 * init
                np.savez(case_dir / "trunk.npz", query_step=np.arange(6),
                         query_image=images, query_wrist_image=images + 100)
                cases.append({"task_id": 0, "init_state_id": init, "branches": {}})
            (folder / "report.json").write_text(json.dumps({"cases": cases}))

            def encode(images):
                return np.ones((len(images), 16, 1)) * images[:, :1, 0, :1]

            names, features = ex.extract([folder], encode, batch=2)
        self.assertEqual(names[2], "collect_x/task_00_init_002")
        self.assertEqual(features.shape, (3, 4, 4, 4, 1))
        self.assertEqual(features[2, :, 0, 0, 0].tolist(), [21, 121, 25, 125])

    def test_crossfit_uses_images(self):
        rng = np.random.default_rng(2)
        images = rng.normal(size=(200, 300))
        y = (rng.random(200) > 0.5).astype(float)
        images[:, :20] += 3 * y[:, None]
        groups = np.repeat(np.arange(20), 10)
        noise = rng.normal(size=(200, 2))
        risk = fp.crossfit(noise, y, groups, fp.group_folds(groups), images=images)
        self.assertGreater(fp.auroc(y, risk), 0.95)


if __name__ == "__main__":
    unittest.main()
