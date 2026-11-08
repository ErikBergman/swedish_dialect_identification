import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import train_klang as klang
import train_klang_augmented as augmented


class AugmentedKlangTests(unittest.TestCase):
    def test_augmented_batches_resume_exactly_and_keep_original_budget(self):
        rng = np.random.default_rng(0)
        x, y = rng.normal(size=(10, 26)), rng.normal(size=(10, 2))
        variants = x[:, None, :] + rng.normal(size=(10, 2, 26))
        save = klang.save_checkpoint

        def interrupt(path, state):
            if state["step"] == 6:
                raise klang.train.StopRequested()
            save(path, state)

        with (tempfile.TemporaryDirectory() as directory, patch.object(klang, "EPOCHS", 4),
              patch.object(klang, "BATCH", 3), patch("training_state.check_space")):
            root = Path(directory)
            baseline = klang.fit(root / "original", "clean", x, y)
            expected = klang.fit(root / "full", "augmented", x, y, variants=variants)
            with patch.object(klang, "save_checkpoint", side_effect=interrupt):
                with self.assertRaises(klang.train.StopRequested):
                    klang.fit(root / "resumed", "augmented", x, y, variants=variants)
            actual = klang.fit(root / "resumed", "augmented", x, y, variants=variants)

        self.assertEqual(actual["step"], baseline["step"])
        self.assertFalse(np.array_equal(baseline["models"][0].coef_, actual["models"][0].coef_))
        np.testing.assert_array_equal(baseline["feature_scaler"].mean_, actual["feature_scaler"].mean_)
        for first, second in zip(expected["models"], actual["models"], strict=True):
            np.testing.assert_array_equal(first.coef_, second.coef_)
            np.testing.assert_array_equal(first.intercept_, second.intercept_)

    def test_saved_variants_skip_streaming_and_are_bound_to_split(self):
        row = {"id": "clip"}
        groups = [({"shard": 0}, {0: row})]
        audio = b"fixture"
        sample = {"row": row, "audio_sha256": hashlib.sha256(audio).hexdigest(), "features": np.zeros(26)}
        items = {"clip": ("test", sample)}
        variants = np.ones((len(augmented.EFFECTS), 26))
        with (tempfile.TemporaryDirectory() as directory, patch("training_state.check_space"),
              patch.object(klang, "read_audio", return_value=(item for item in [(0, audio)])) as read,
              patch.object(augmented, "variant_features", return_value=variants) as make):
            root = Path(directory)
            augmented.prepare_variants(root, groups, items, "fixture", "ffmpeg")
            result = augmented.prepare_variants(root, groups, items, "fixture", "ffmpeg")
            with self.assertRaisesRegex(ValueError, "körplanen"):
                augmented.prepare_variants(root, groups, {"clip": ("train", sample)}, "fixture", "ffmpeg")
        read.assert_called_once()
        make.assert_called_once_with(audio, sample["audio_sha256"], "test", "ffmpeg")
        np.testing.assert_array_equal(result["clip"], variants)
