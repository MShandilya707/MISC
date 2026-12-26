import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pack_detection as pd


class PackTests(unittest.TestCase):
    def test_offsets_cameras_and_labels_stay_with_their_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "settings.json").write_text("{}")
            for index, (name, queries) in enumerate((("a", 3), ("b", 2))):
                image = np.full((queries, 4, 4, 3), 10 * index + 1, np.uint8)
                arrays = {key: np.full((queries * 5, 2), index) for key in pd.STEP_KEYS}
                np.savez(folder / (name + ".npz"), query_step=np.arange(queries) * 5,
                         query_chunk=np.zeros((queries, 10, 7)), query_image=image,
                         query_wrist_image=image + 100, **arrays)
                (folder / (name + ".json")).write_text(json.dumps({"success": bool(index)}))
            # unfinished run: data without a label is left out
            np.savez(folder / "c.npz", query_step=np.arange(1))

            def encode(images):
                return np.ones((len(images), 16, 1)) * images[:, :1, 0, :1]

            result = pd.pack(folder, encode, batch=4)
        self.assertEqual(result["names"].tolist(), ["a", "b"])
        self.assertEqual(result["step_offsets"].tolist(), [0, 15, 25])
        self.assertEqual(result["query_offsets"].tolist(), [0, 3, 5])
        self.assertEqual(result["features"].shape, (5, 2, 2, 2, 1))
        self.assertEqual(result["features"][3, :, 0, 0, 0].tolist(), [11, 111])
        self.assertTrue(json.loads(str(result["labels"][1]))["success"])


if __name__ == "__main__":
    unittest.main()
