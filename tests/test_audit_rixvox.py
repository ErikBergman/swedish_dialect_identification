from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_rixvox import candidates, summarize_rows


def speech(speaker, speech_id, text, duration):
    return {"speaker_id": speaker, "speech_id": speech_id, "text": text, "duration": duration,
            "protocol_id": "fixture", "year": 2023}


class RixVoxAuditTests(unittest.TestCase):
    def test_only_first_person_evidence_and_longest_place_match(self):
        places = {"norra rörum": [{"source_id": "expected"}], "norra": [{"source_id": "short"}]}
        part = summarize_rows([
            speech("one", "proof", "Jag är född och uppvuxen i Norra Rörum, men flyttade.", 10),
            speech("two", "about", "Hon växte upp i Norra Rörum.", 20),
            speech("three", "birth", "Jag är född i Norra Rörum.", 30),
        ], places)
        row, = part["evidence"]
        self.assertEqual(row["speaker_id"], "one")
        self.assertEqual(row["possible_places"], [{"source_id": "expected"}])

    def test_candidate_hours_exclude_all_segments_from_proof_speech(self):
        proof = summarize_rows([speech("one", "proof", "Jag växte upp i Fole.", 10)], {})
        others = summarize_rows([
            speech("one", "proof", "Ett annat segment i samma anförande.", 20),
            speech("one", "different", "Ett annat anförande.", 30),
            speech("two", "unlinked", "Ett annat anförande.", 40),
        ], {})
        row, = candidates([proof, others])
        self.assertEqual(row["other_speech_seconds"], 30)
        self.assertEqual(row["review_status"], "needs_manual_verification")
