import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import numpy as np
import cross_validate as cv
from test_training import fixture_cache
import train
from training_state import read_snapshot


class CrossValidationTests(unittest.TestCase):
    def test_each_group_is_tested_once_and_never_leaks_within_fold(self):
        source = fixture_cache()
        folds = cv.make_folds(source)
        seen = []
        for fold in folds:
            train.validate_manifest({"records": [i["record"] for i in fold]})
            partitions = {s: {i["record"]["speaker_group"] for i in fold if i["record"]["split"] == s}
                          for s in ("train", "validation", "test")}
            self.assertFalse(partitions["train"] & partitions["test"])
            self.assertFalse(partitions["validation"] & partitions["test"])
            seen.extend(partitions["test"])
        self.assertEqual(len(seen), len(source))
        self.assertEqual(len(set(seen)), len(source))
        self.assertEqual([i["record"]["split"] for i in folds[0]], [i["record"]["split"] for i in source])
        self.assertEqual(source[0]["record"]["split"], "train")

    def test_repeated_speaker_group_rejected_instead_of_counting_extra_clips(self):
        cache = fixture_cache()
        cache[1]["record"]["speaker_group"] = cache[0]["record"]["speaker_group"]
        with self.assertRaises(ValueError):
            cv.make_folds(cache)

    def test_aggregate_counts_unique_test_people_and_rejects_duplicate_folds(self):
        results = []
        for fold in cv.make_folds(fixture_cache()):
            rows = [{"record_id": item["record"]["id"], "true": item["record"]["label"],
                     "predicted": item["record"]["label"]}
                    for item in fold if item["record"]["split"] == "test"]
            results.append({str(epoch): {"test_predictions": rows,
                "report": {"splits": {"test": {"speaker_accuracy": 1, "majority_speaker_accuracy": 0.5}}}}
                for epoch in cv.PLAN["epochs"]})
        report = cv.aggregate(results, ["A", "B"])
        self.assertEqual(report["60"]["test_groups"], 8)
        self.assertEqual(report["60"]["speaker_accuracy"], 1)
        self.assertEqual(report["60"]["speaker_confusion_matrix"], [[4, 0], [0, 4]])
        with self.assertRaises(ValueError):
            cv.aggregate([results[0]] * 4, ["A", "B"])

    def test_resume_after_baseline_commit_recovers_snapshot_and_matches_normal(self):
        cache = cv.make_folds(fixture_cache())[0]
        config = {**train.TRAIN_CONFIG, "epochs": 3}
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            # Simulera avbrott efter batchcommit, före snapshot-callbacken.
            def interrupt(state):
                if state["epoch"] == 2 and state["offset"] == 0:
                    raise train.StopRequested()
            with self.assertRaises(train.StopRequested):
                train.train_batches(cache, root / "resumed", config=config, after_commit=interrupt)
            result = cv.run_fold(cache, root / "resumed", config, baseline_epoch=2)
            normal, _ = train.train_batches(cache, root / "normal", config=config)
            resumed = read_snapshot(root / "resumed/checkpoint.bin")
            prefix = read_snapshot(root / "resumed/epoch-2.bin")
            self.assertEqual(prefix["epoch"], 2)
            self.assertEqual(result["2"]["report"]["completed_epochs"], 2)
            np.testing.assert_array_equal(normal["model"].coef_, resumed["model"].coef_)
            self.assertEqual(normal["model"].t_, resumed["model"].t_)

    def test_scaler_reference_uses_float64_and_keeps_source_features_unchanged(self):
        cache = cv.make_folds(fixture_cache())[0]
        originals = [item["features"].copy() for item in cache]
        diagnose = cv.self_test.diagnose
        checked = []

        def check_precision(state, arrays, features):
            self.assertEqual(arrays["train"][0].dtype, np.float64)
            checked.append(state["epoch"])
            return diagnose(state, arrays, features)

        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()), patch.object(
                cv.self_test, "diagnose", side_effect=check_precision):
            cv.run_fold(cache, Path(tmp), {**train.TRAIN_CONFIG, "epochs": 3}, baseline_epoch=2)
        self.assertEqual(checked, [2, 3])
        for item, original in zip(cache, originals):
            np.testing.assert_array_equal(item["features"], original)
            self.assertEqual(item["features"].dtype, np.float32)


if __name__ == "__main__":
    unittest.main()
