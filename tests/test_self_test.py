import contextlib
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import numpy as np
import self_test
import train
from test_training import fixture_cache
from training_state import read_snapshot


class SelfTestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cache = fixture_cache()
        self.silence = contextlib.redirect_stdout(io.StringIO())
        self.silence.__enter__()
        self.addCleanup(self.silence.__exit__, None, None, None)
        train.train_batches(self.cache, self.root / "source", config={**train.TRAIN_CONFIG, "epochs": 2})
        self.source = self.root / "source/checkpoint.bin"

    def test_continuation_and_resume_match_uninterrupted_with_source_unchanged(self):
        digest = hashlib.sha256(self.source.read_bytes()).hexdigest()
        output = self.root / "copy"
        self_test.continue_copy(self.cache, self.source, output, 1, max_new_batches=1)
        resumed, _ = self_test.continue_copy(self.cache, self.source, output, 1)
        normal, _ = train.train_batches(self.cache, self.root / "normal", config={**train.TRAIN_CONFIG, "epochs": 3})
        self.assertEqual(resumed["step"], normal["step"])
        self.assertEqual(resumed["model"].t_, normal["model"].t_)
        np.testing.assert_array_equal(resumed["model"].coef_, normal["model"].coef_)
        np.testing.assert_array_equal(resumed["model"].intercept_, normal["model"].intercept_)
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), digest)

    def test_changed_source_data_and_changed_continuation_plan_rejected(self):
        self.cache[0]["binding"] = "changed"
        with self.assertRaisesRegex(ValueError, "bindning"):
            self_test.continue_copy(self.cache, self.source, self.root / "copy", 1)
        self.cache = fixture_cache()
        self_test.continue_copy(self.cache, self.source, self.root / "copy", 1)
        with self.assertRaisesRegex(ValueError, "körplan"):
            self_test.continue_copy(self.cache, self.source, self.root / "copy", 2)

    def test_diagnostic_checks_scaler_and_reports_all_splits(self):
        source = read_snapshot(self.source)
        arrays = train.training_arrays(self.cache)
        report, predictions = self_test.diagnose(source, arrays, self.cache)
        self.assertEqual(set(report["splits"]), {"train", "validation", "test"})
        self.assertEqual(len(predictions["test"]), 2)
        self.assertEqual(report["splits"]["test"]["speaker_accuracy"], 1)
        source["scaler"].mean_ += 1
        with self.assertRaises(AssertionError):
            self_test.diagnose(source, arrays, self.cache)


if __name__ == "__main__":
    unittest.main()
