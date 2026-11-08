from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from rixvox_local import (MAX_AUDIO_GROUPS_PER_SPEAKER, MAX_CLIPS_PER_SPEAKER,
                          MAX_CLIPS_PER_SPEECH, choose_clips)
from train_rixvox_local import unique_records


def clip(speech, group, offset):
    return {"person": "test-person", "speech": speech, "group": group, "offset": offset}


def record(person, digest, *, usable=True):
    return {"row": {"person": person}, "audio_sha256": digest, "source_sha256": digest + "-raw",
            "features": np.zeros(26) if usable else None}


class RixVoxLocalTests(unittest.TestCase):
    def test_selection_excludes_entire_speech_across_shards_and_caps_repetition(self):
        parts = {
            8: {"excluded_speeches": ["proof"], "rows": [clip("proof", 0, 0)]},
            9: {"excluded_speeches": [], "rows": [clip("proof", 0, 0)] + [
                clip(f"speech-{offset // 9}", group, offset)
                for group in range(5) for offset in range(1, 99)
            ]},
        }
        result = choose_clips(parts, {"test-person": {}})
        self.assertEqual(len(result), MAX_CLIPS_PER_SPEAKER)
        self.assertNotIn("proof", {row["speech"] for row in result})
        self.assertLessEqual(len({(row["shard"], row["group"]) for row in result}), MAX_AUDIO_GROUPS_PER_SPEAKER)
        for speech in {row["speech"] for row in result}:
            self.assertLessEqual(sum(row["speech"] == speech for row in result), MAX_CLIPS_PER_SPEECH)
        self.assertEqual(choose_clips(dict(reversed(list(parts.items()))), {"test-person": {}}), result)

    def test_preparation_excludes_silence_test_duplicates_and_cross_speaker_matches(self):
        data = [record("a", "x"), record("b", "x"), record("a", "heldout"), record("b", "heldout2"),
                record("a", "silent", usable=False), record("a", "one"), record("a", "one"), record("b", "two")]
        retained = unique_records(data, {"a": {}, "b": {}}, {"heldout", "heldout2-raw"})
        self.assertEqual([row["audio_sha256"] for row in retained], ["one", "two"])
