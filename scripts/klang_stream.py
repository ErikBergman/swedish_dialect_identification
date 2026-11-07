"""Intervalläsning av den låsta Klang-revisionen och FLAC-avkodning i RAM."""

import io
import subprocess
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
import wave


REVISION = "4117db6f1c53f5c1ca03309ce2a8060b96653708"
BASE = f"https://huggingface.co/datasets/KlangAI/klang-dialects/resolve/{REVISION}/data/sv/"
SHARDS = (
    ("clean/test-00000-of-00002.parquet", 124394521),
    ("clean/test-00001-of-00002.parquet", 87810714),
    ("raw-only/test-00000-of-00001.parquet", 11962409),
)
ROWS = 1883
BLOCK_BYTES = 4 * 1024**2
MAX_AUDIO_BYTES = 2 * 1024**2


class HubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlparse(newurl)
        host = target.hostname or ""
        if target.scheme != "https" or not (host == "huggingface.co" or host.endswith((".huggingface.co", ".hf.co"))):
            raise ValueError("Oväntad omdirigering från Hugging Face.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_range(url, start, end, size):
    request = Request(url, headers={"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"})
    for attempt in range(3):
        try:
            with build_opener(HubRedirect()).open(request, timeout=30) as response:
                if response.status != 206 or response.headers.get("Content-Range") != f"bytes {start}-{end}/{size}":
                    raise ValueError("Klang-servern gav ett annat intervall än det begärda.")
                data = response.read(end - start + 2)
                if len(data) != end - start + 1:
                    raise OSError("Ofullständig intervalläsning av Klang.")
                return data
        except HTTPError as error:
            code = error.code
            error.close()
            if code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise OSError(f"Klang-servern svarade HTTP {code}.") from None
        except OSError:
            if attempt == 2:
                raise OSError("Intervalläsningen från Klang kunde inte slutföras.") from None
        sleep(attempt + 1)


class RemoteParquet(io.RawIOBase):
    def __init__(self, shard):
        path, self.size = SHARDS[shard]
        self.url = BASE + path
        self.position = 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        origin = {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        position = origin + offset
        if not 0 <= position <= self.size:
            raise ValueError("Sökposition utanför Klang-filen.")
        self.position = position
        return position

    def read(self, size=-1):
        if size < 0:
            raise ValueError("Klang-filer läses i avgränsade intervall.")
        end = min(self.position + size, self.size)
        data = bytearray()
        for start in range(self.position, end, BLOCK_BYTES):
            data.extend(read_range(self.url, start, min(start + BLOCK_BYTES, end) - 1, self.size))
        self.position = end
        return bytes(data)


def decode_flac(audio, ffmpeg):
    if not audio or len(audio) > MAX_AUDIO_BYTES or not audio.startswith(b"fLaC"):
        raise ValueError("Oväntat Klang-ljudformat eller filstorlek.")
    result = subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-f", "flac", "-i", "pipe:0",
         "-t", "40", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1"],
        input=audio, capture_output=True, check=True, timeout=30,
    )
    if not 64000 <= len(result.stdout) < 40 * 32000:
        raise ValueError("Klang-klippets avkodade längd är utanför förväntat intervall.")
    wav = io.BytesIO()
    with wave.open(wav, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(result.stdout)
    return wav.getvalue()
