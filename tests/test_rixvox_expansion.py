import csv
import io
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from audit_rixvox_upbringing import candidates, summarize_archive
from index_rixvox import coverage


class RixVoxExpansionTests(unittest.TestCase):
    def test_recovers_old_csv_speech_and_preserves_intressent_id(self):
        header = ["dok_id", "dok_datum", "anforande_nummer", "anforandetext",
                  "intressent_id", "rel_dok_id", "replik"]
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(header)
        writer.writerow(["h001", "2000-01-12 00:00:00", "1",
                         "<p>Jag har vuxit upp i Norra Rörum, och flyttade senare.</p>\nAndra raden.",
                         "00123", "", "0"])
        buffer.write('h001,2000-01-12,2,"Han sa "något", men avslutade",00123,,0\n')
        buffer.write('h001,2000-01-12,3,"Äldre text",utanstyrktid,,0\n')
        raw_zip = io.BytesIO()
        with ZipFile(raw_zip, "w") as archive:
            archive.writestr("fixture.csv", buffer.getvalue().encode("utf-8-sig"))

        part = summarize_archive(raw_zip.getvalue(), {"norra rörum": [{"source_id": "test"}]})
        self.assertEqual((part["rows"], part["recovered_rows"], part["skipped_rows"]), (3, 1, 1))
        speaker, = candidates([part])
        proof, = speaker["evidence"]
        self.assertEqual(speaker["riksdagen_id"], "00123")
        self.assertEqual(speaker["other_transcript_rows"], 1)
        self.assertEqual(proof["date"], "2000-01-12")
        self.assertEqual(proof["possible_places"], [{"source_id": "test"}])

    def test_joins_ids_across_shards_and_skips_conflicts(self):
        rows, duration = coverage(
            [
                ["history", "", 2, 16000],
                ["history", "00123", 3, 20000],
                ["swerik-only", "", 1, 9000],
                ["00123", "00123", 1, 5000],
                ["conflict", "00123", 1, 6000],
                ["conflict", "00555", 1, 7000],
                ["unknown", "", 2, 12000],
            ],
            [("swerik-only", "00123")],
            {"00123", "00555"},
        )
        self.assertEqual(rows, {"00123": 7})
        self.assertEqual(duration, {"00123": 50000})
