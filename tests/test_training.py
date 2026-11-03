import contextlib
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import numpy as np
import train
import training_state as state


def wav_content(frequency=440):
    output = io.BytesIO()
    samples = (10000 * np.sin(np.arange(48000) * (2 * np.pi * frequency / 16000))).astype("<i2")
    with wave.open(output, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(samples.tobytes())
    return output.getvalue()


def fixture_manifest():
    records = []
    for label in ("A", "B"):
        for index, split in enumerate(("train", "train", "validation", "test")):
            key = label + str(index)
            records.append({"id": key, "speaker_group": key, "recording_group": key,
                            "label": label, "split": split})
    return {"records": records}


def fixture_cache():
    result = []
    rng = np.random.default_rng(7)
    for record in fixture_manifest()["records"]:
        features = rng.normal(size=(5, 26)) + (3 if record["label"] == "B" else -3)
        result.append({"record": record, "features": features.astype(np.float32),
                       "binding": state.fingerprint({"record": record, "fixture": 1})})
    return result


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.silence = contextlib.redirect_stdout(io.StringIO())
        self.silence.__enter__()
        self.addCleanup(self.silence.__exit__, None, None, None)

    def test_mfcc_is_finite_and_distinguishes_tones(self):
        first = train.extract_features(wav_content(220))
        second = train.extract_features(wav_content(880))
        self.assertEqual(first.shape, (1, 26))
        self.assertTrue(np.isfinite(first).all())
        self.assertFalse(np.allclose(first, second))

    def test_truncated_audio_rejected(self):
        with self.assertRaisesRegex(ValueError, "Trunkerad"):
            train.extract_features(wav_content()[:-100])

    def test_speaker_leakage_rejected(self):
        manifest = fixture_manifest()
        manifest["records"][-1]["speaker_group"] = manifest["records"][0]["speaker_group"]
        with self.assertRaisesRegex(ValueError, "läcker"):
            train.validate_manifest(manifest)

    def test_resume_after_unsaved_batch_matches_uninterrupted(self):
        config = {**train.TRAIN_CONFIG, "epochs": 3, "batch_size": 3}
        cache = fixture_cache()
        normal, arrays = train.train_batches(cache, self.root / "normal", config=config)
        original = train.save_checkpoint
        commits = 0

        def interrupt_before_commit(path, value):
            nonlocal commits
            commits += 1
            # Startsnapshot + två färdiga batcher. Den tredje är lärd men osparad.
            if commits == 4:
                raise train.StopRequested()
            return original(path, value)

        with patch.object(train, "save_checkpoint", side_effect=interrupt_before_commit):
            with self.assertRaises(train.StopRequested):
                train.train_batches(cache, self.root / "resume", config=config)
        resumed, _ = train.train_batches(cache, self.root / "resume", config=config)
        self.assertEqual(normal["step"], resumed["step"])
        np.testing.assert_array_equal(normal["model"].coef_, resumed["model"].coef_)
        np.testing.assert_array_equal(normal["model"].intercept_, resumed["model"].intercept_)
        self.assertEqual(normal["model"].t_, resumed["model"].t_)
        report = train.evaluate(resumed, arrays, cache)
        self.assertEqual(report["splits"]["test"]["speaker_accuracy"], 1.0)
        self.assertEqual(report["splits"]["test"]["speaker_groups"], 2)

    def test_scaler_uses_only_training_data(self):
        cache = fixture_cache()
        for item in cache:
            if item["record"]["split"] != "train":
                item["features"] += 1000
        model, arrays = train.train_batches(cache, self.root, config={**train.TRAIN_CONFIG, "epochs": 1})
        np.testing.assert_allclose(model["scaler"].mean_, arrays["train"][0].mean(axis=0), atol=1e-6)

    def test_changed_config_cannot_resume(self):
        cache = fixture_cache()
        train.train_batches(cache, self.root, config={**train.TRAIN_CONFIG, "epochs": 1})
        with self.assertRaisesRegex(ValueError, "ändrats"):
            train.train_batches(cache, self.root, config={**train.TRAIN_CONFIG, "epochs": 2})

    def test_feature_restart_does_not_reread_completed_audio(self):
        manifest = fixture_manifest()
        contents = {r["id"]: wav_content(220 + i * 75) for i, r in enumerate(manifest["records"])}
        calls = []

        def provider(record, directory):
            body = contents[record["id"]]
            return {"remote": record["id"], "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}

        def reader(key, size):
            calls.append(key)
            if len(calls) == 2:
                raise train.StopRequested()
            return contents[key], 0

        with self.assertRaises(train.StopRequested):
            train.prepare_features(manifest, self.root, object_provider=provider, reader=reader)
        cache = train.prepare_features(manifest, self.root, object_provider=provider,
            reader=lambda key, size: (calls.append(key) or contents[key], 0))
        self.assertEqual(calls.count(manifest["records"][0]["id"]), 1)
        self.assertEqual(len(cache), 8)



if __name__ == "__main__":
    unittest.main()
