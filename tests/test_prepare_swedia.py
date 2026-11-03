from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import prepare_swedia as prepare
from training_state import fingerprint, write_json


class ImportTests(unittest.TestCase):
    def test_discovery_resumes_completed_speaker_and_keeps_split(self):
        with tempfile.TemporaryDirectory() as directory:
            pages = []
            aborted = False

            def source(url, limit, head=False, headers=None):
                nonlocal aborted
                if head:
                    return b"", {"Content-Length": "1234", "Last-Modified": "fixed", "ETag": "fixed"}
                if url.endswith("index.html"):
                    return b'<a href="om.html">m</a><a href="ow.html">w</a>', {}
                pages.append(url)
                if url.endswith("ow.html") and not aborted:
                    aborted = True
                    raise KeyboardInterrupt()
                suffix = url.rsplit("/", 1)[-1].replace(".html", ".wav")
                return f'<a href="{suffix}">WAV</a>'.encode(), {}

            with patch.object(prepare, "TOWNS", {"A": "A"}), patch.object(
                    prepare, "CATEGORIES", ("om", "ow")), patch.object(
                    prepare, "source_request", side_effect=source):
                with self.assertRaises(KeyboardInterrupt):
                    prepare.discover(directory)
                manifest = prepare.discover(directory)
                self.assertEqual(len(manifest["records"]), 2)
                self.assertEqual(sum(u.endswith("om.html") for u in pages), 1)
                self.assertEqual(manifest["records"][0]["split"], "train")

    def test_completed_object_does_not_contact_source_or_remote(self):
        with tempfile.TemporaryDirectory() as directory:
            record = {"id": "test", "url": prepare.BASE + "test.wav"}
            saved = {"binding": fingerprint(record), "remote": "unused", "sha256": "fixed", "bytes": 1234}
            write_json(Path(directory) / "objects/test.json", saved)
            with patch.object(prepare, "source_request") as source, patch.object(prepare, "run_rclone") as remote:
                self.assertEqual(prepare.ensure_object(record, directory), saved)
                source.assert_not_called()
                remote.assert_not_called()

    def test_forbidden_is_not_retried(self):
        error = urllib.error.HTTPError(prepare.BASE, 403, "Forbidden", {}, None)
        with patch.object(prepare.urllib.request, "urlopen", side_effect=error) as request:
            with self.assertRaises(urllib.error.HTTPError):
                prepare.source_request(prepare.BASE, 1024)
            self.assertEqual(request.call_count, 1)

    def test_other_source_host_is_rejected(self):
        with patch.object(prepare.urllib.request, "urlopen") as request:
            with self.assertRaises(ValueError):
                prepare.source_request("https://example.com/test.wav", 1024)
            request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
