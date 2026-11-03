import gzip
import io
from pathlib import Path
import sys
import tarfile
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import import_nst_poc as importer


class Response(io.BytesIO):
    def __init__(self, body, status=206, etag=importer.AUDIO_ETAG):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Length": str(len(body)), "ETag": etag,
                        "Content-Range": f"bytes 0-{len(body)-1}/123456"}


def archive_body():
    wav_bytes = io.BytesIO()
    with wave.open(wav_bytes, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x00\x10" * 1600)
    content = wav_bytes.getvalue()
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w") as tar:
        folder = tarfile.TarInfo("audio")
        folder.type = tarfile.DIRTYPE
        tar.addfile(folder)
        for i in range(4):
            member = tarfile.TarInfo(f"audio/clip-{i}.wav")
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
    return gzip.compress(archive.getvalue())


class ImportTests(unittest.TestCase):
    def test_first_three_only_without_disk_extraction(self):
        with patch.object(importer.urllib.request, "urlopen", return_value=Response(archive_body())):
            clips, stats = importer.read_prefix()
        self.assertEqual([name for name, _, _ in clips], [f"audio/clip-{i}.wav" for i in range(3)])
        self.assertEqual(len(clips), 3)
        self.assertLessEqual(stats["compressed_bytes_read"], importer.PREFIX_LIMIT)
        self.assertEqual(clips[0][2]["duration_seconds"], 0.1)

    def test_full_response_rejected_before_body_read(self):
        response = Response(b"must not read", status=200)
        with patch.object(response, "read") as read, patch.object(
                importer.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "HTTP Range"):
                importer.read_prefix()
            read.assert_not_called()

    def test_changed_source_revision_rejected(self):
        response = Response(archive_body(), etag='"changed"')
        with patch.object(importer.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "revisionen"):
                importer.read_prefix()

    def test_large_response_rejected_before_body_read(self):
        response = Response(b"unused")
        response.headers["Content-Length"] = str(importer.PREFIX_LIMIT + 1)
        with patch.object(response, "read") as read, patch.object(
                importer.urllib.request, "urlopen", return_value=response):
            with self.assertRaisesRegex(ValueError, "HTTP-svar"):
                importer.read_prefix()
            read.assert_not_called()

    def test_reader_never_consumes_beyond_limit(self):
        raw = io.BytesIO(b"0123456789")
        reader = importer.LimitedReader(raw, 4)
        self.assertEqual(reader.read(100), b"0123")
        with self.assertRaises(ValueError):
            reader.read(1)
        self.assertEqual(raw.tell(), 4)


if __name__ == "__main__":
    unittest.main()
