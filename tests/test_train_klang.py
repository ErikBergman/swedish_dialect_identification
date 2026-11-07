from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import klang_stream
import train_klang


class KlangTrainingTests(unittest.TestCase):
    def test_feature_progress_starts_at_cached_count_and_counts_new_saves(self):
        first, second = {"id": "cached"}, {"id": "pending"}
        group = {"shard": 0, "group": 0}
        groups = [(group, {0: first, 1: second})]
        cached = {"row": first, "binding": "fixture"}
        pending = {"row": second}
        with (patch.object(train_klang, "read_snapshot", side_effect=[cached, FileNotFoundError]),
              patch.object(train_klang, "read_features", return_value=(row for row in [(1, pending)])) as read,
              patch.object(train_klang, "save_checkpoint") as save,
              patch.object(train_klang, "TrainingProgress") as display):
            result = train_klang.prepare_features(Path("/unused"), groups, "fixture", "ffmpeg")
        self.assertEqual(result, [cached, {"row": second, "binding": "fixture"}])
        display.assert_called_once_with(2, description="Ljudfeatures", saved=1)
        display.return_value.__enter__.return_value.advance.assert_called_once()
        read.assert_called_once_with(group, {1: second}, "ffmpeg")
        save.assert_called_once()

    def test_range_reader_keeps_requests_bounded(self):
        data = b"0123456789"
        calls = []

        def read_range(url, start, end, size):
            calls.append((start, end, size))
            return data[start:end + 1]

        with (patch.object(klang_stream, "SHARDS", [("fixture", len(data))]),
              patch.object(klang_stream, "BLOCK_BYTES", 3),
              patch.object(klang_stream, "read_range", side_effect=read_range)):
            with klang_stream.RemoteParquet(0) as stream:
                stream.seek(2)
                self.assertEqual(stream.read(7), b"2345678")
                self.assertEqual(stream.tell(), 9)
                self.assertEqual(stream.read(4), b"9")
        self.assertEqual(calls, [(2, 4, 10), (5, 7, 10), (8, 8, 10), (9, 9, 10)])

    def test_split_keeps_speakers_apart_and_drops_cross_id_duplicates(self):
        samples = [{"row": {"speaker": str(i)}, "audio_sha256": str(i)} for i in range(8)]
        samples += [{"row": {"speaker": "0"}, "audio_sha256": "1"},
                    {"row": {"speaker": "2"}, "audio_sha256": "extra"},
                    {"row": {"speaker": "2"}, "audio_sha256": "2"}]
        training, held_out = train_klang.split_samples(samples)
        a = {s["row"]["speaker"] for s in training}
        b = {s["row"]["speaker"] for s in held_out}
        self.assertFalse(a & b)
        self.assertEqual(a | b, set("234567"))
        self.assertEqual(len(training) + len(held_out), 7)

    def test_interrupted_batch_resumes_with_same_weights(self):
        rng = np.random.default_rng(0)
        x, y = rng.normal(size=(10, 26)), rng.normal(size=(10, 2))
        save = train_klang.save_checkpoint

        def interrupt(path, state):
            if state["step"] == 3:
                raise train_klang.train.StopRequested()
            save(path, state)

        with (tempfile.TemporaryDirectory() as path,
              patch.object(train_klang, "EPOCHS", 2),
              patch.object(train_klang, "BATCH", 3),
              patch("training_state.check_space")):
            root = Path(path)
            expected = train_klang.fit(root / "full", "fixture", x, y)
            with patch.object(train_klang, "save_checkpoint", side_effect=interrupt):
                with self.assertRaises(train_klang.train.StopRequested):
                    train_klang.fit(root / "resumed", "fixture", x, y)
            actual = train_klang.fit(root / "resumed", "fixture", x, y)
        self.assertEqual(expected["step"], actual["step"])
        for first, second in zip(expected["models"], actual["models"], strict=True):
            np.testing.assert_array_equal(first.coef_, second.coef_)
            np.testing.assert_array_equal(first.intercept_, second.intercept_)
