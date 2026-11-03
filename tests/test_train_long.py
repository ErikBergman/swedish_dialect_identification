from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import train_long


def results_fixture():
    results = []
    for fold in range(4):
        rows = [{"record_id": f"{fold}-{label}", "true": label, "predicted": label} for label in ("A", "B")]
        results.append({str(epoch): {"test_predictions": rows,
                        "report": {"splits": {"test": {"speaker_accuracy": 1}}}} for epoch in (35, 300)})
    return results


class LongTrainingTests(unittest.TestCase):
    def test_arbitrary_target_epoch_counts_each_test_group_once(self):
        report = train_long.summarize(results_fixture(), 300, ["A", "B"])
        self.assertEqual(report["300"]["test_groups"], 8)
        self.assertEqual(report["300"]["speaker_accuracy"], 1)
        self.assertEqual(report["300"]["speaker_confusion_matrix"], [[4, 0], [0, 4]])

    def test_duplicate_or_missing_folds_are_rejected(self):
        results = results_fixture()
        with self.assertRaises(ValueError):
            train_long.summarize(results[:3], 300, ["A", "B"])
        with self.assertRaises(ValueError):
            train_long.summarize([results[0]] * 4, 300, ["A", "B"])


if __name__ == "__main__":
    unittest.main()
