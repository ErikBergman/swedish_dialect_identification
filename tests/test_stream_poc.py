import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave

spec = importlib.util.spec_from_file_location("stream_poc", Path(__file__).parents[1] / "scripts/stream_poc.py")
poc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(poc)


class StreamingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            wav.writeframes(b"\x00\x10" * 65536)
        self.content = output.getvalue()
        self.audio = self.root / "control.wav"
        self.audio.write_bytes(self.content)
        self.manifest = self.root / "manifest.json"
        self.state = self.root / "result.json"
        self.item = {"id": "test", "remote": str(self.audio), "bytes": len(self.content),
                     "sha256": hashlib.sha256(self.content).hexdigest(),
                     "local_control": poc.audio_summary(self.content)}
        self.save_manifest()

    def save_manifest(self):
        poc.atomic_json(self.manifest, {"objects": [self.item]})

    def test_interruption_restart_and_idempotent_result(self):
        # Verklig rclone-process, men bara lokal testfil och inget nätverk.
        with self.assertRaises(InterruptedError):
            poc.consume(self.manifest, self.state, interrupt_after=65536)
        self.assertFalse(self.state.exists())
        report = poc.consume(self.manifest, self.state)
        self.assertEqual(report["transferred_bytes_this_run"], len(self.content))
        result = json.loads(self.state.read_text())
        self.assertEqual(result["results"]["test"]["summary"], self.item["local_control"])
        self.audio.unlink()  # Färdiga objekt ska inte läsas igen.
        report = poc.consume(self.manifest, self.state)
        self.assertEqual(report["transferred_bytes_this_run"], 0)
        self.assertEqual(len(json.loads(self.state.read_text())["results"]), 1)

    def test_bad_checksum_never_committed(self):
        self.item["sha256"] = "0" * 64
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "Kontrollsumman"):
            poc.consume(self.manifest, self.state)
        self.assertFalse(self.state.exists())

    def test_size_mismatch_never_committed(self):
        self.item["bytes"] -= 1
        self.save_manifest()
        with self.assertRaises(ValueError):
            poc.consume(self.manifest, self.state)
        self.assertFalse(self.state.exists())

    def test_oversized_object_rejected_before_start(self):
        with patch.object(poc.subprocess, "Popen") as process:
            with self.assertRaises(ValueError):
                poc.stream_object("unused", poc.MAX_OBJECT + 1)
            process.assert_not_called()

    def test_disk_reserve(self):
        with patch.object(poc.shutil, "disk_usage") as usage:
            usage.return_value.free = poc.RESERVE - 1
            with self.assertRaises(RuntimeError):
                poc.consume(self.manifest, self.state)

    def test_changed_manifest_rejected(self):
        poc.consume(self.manifest, self.state)
        self.item["id"] = "changed"
        self.save_manifest()
        with self.assertRaisesRegex(ValueError, "Manifest ändrat"):
            poc.consume(self.manifest, self.state)


if __name__ == "__main__":
    unittest.main()
