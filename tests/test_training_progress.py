import contextlib
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from training_progress import TrainingProgress


class TrainingProgressTests(unittest.TestCase):
    def test_multiunit_batch_uses_actual_elapsed_time(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), TrainingProgress(10) as display:
            display.advance(batch_seconds=3, units=3)
            self.assertEqual(display.completed, 3)
            self.assertEqual(display.elapsed, 3)
            self.assertIn("Totalt ~0:00:10 · Kvar ~0:00:07", output.getvalue())

    def test_resumed_batches_count_toward_progress_but_not_training_speed(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), TrainingProgress(12) as display:
            display.advance(saved=5)
            display.advance(batch_seconds=1.5)
            self.assertNotIn("Totalt", output.getvalue())
            display.advance(batch_seconds=1.5)
            self.assertIn("7/12", output.getvalue())
            self.assertIn("Totalt ~0:00:11 · Kvar ~0:00:08", output.getvalue())
            display.advance(saved=4)
            display.advance(batch_seconds=1)
        self.assertIn("12/12", output.getvalue())
        self.assertIn("Klart på 0:00:04", output.getvalue())

    def test_short_run_and_already_completed_run(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output), TrainingProgress(1) as display:
            display.advance(batch_seconds=0.1)
        self.assertIn("Klart på <1 s", output.getvalue())

        output = io.StringIO()
        with contextlib.redirect_stderr(output), TrainingProgress(1) as display:
            display.advance(saved=1)
        self.assertIn("Redan sparat", output.getvalue())
        self.assertNotIn("Totalt", output.getvalue())
