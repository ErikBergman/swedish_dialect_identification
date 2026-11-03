"""Begränsad import av SweDias publika ortsprov, en verifierad fil i taget."""

import hashlib
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from stream_poc import FLAGS, stream_object
from training_state import check_space, fingerprint, read_json, write_json

BASE = "https://swedia.ling.gu.se/"
REMOTE = "dialects_app_storage:swedish_dialect_identification/training/swedia-public-v1"
MAX_AUDIO_BYTES = 3 * 1024**2
TOWNS = {"Bara": "Gotaland/Skane/Bara", "Fole": "Gotaland/Gotland/Fole",
         "Orsa": "Svealand/Dalarna/Orsa", "Burträsk": "Norrland/Vasterbotten/Burtrask"}
CATEGORIES = ("om", "ow", "ym", "yw")
RIGHTS = {"reference": "https://researchdata.se/sv/catalogue/dataset/ext0020-1",
          "scope": "private_research_only_no_redistribution",
          "source": "SweDia 2000, universiteten i Lund, Stockholm och Umeå",
          "reviewed": "2026-11-03"}


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])


def source_request(url, limit, *, head=False, headers=None):
    if not url.startswith(BASE):
        raise ValueError("Endast den granskade publika SweDia-värden tillåts.")
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, method="HEAD" if head else "GET",
                headers={"Accept-Encoding": "identity", **(headers or {})})
            with urllib.request.urlopen(request, timeout=20) as response:
                if not response.url.startswith(BASE) or response.status != 200:
                    raise ValueError("Oväntad omdirigering eller HTTP-status.")
                metadata = {key: response.headers.get(key) for key in (
                    "Content-Length", "ETag", "Last-Modified", "Content-Type")}
                if head:
                    return b"", metadata
                if int(metadata["Content-Length"] or 0) > limit:
                    raise ValueError("Källfilen överskrider bytegränsen.")
                body = response.read(limit + 1)
                if len(body) > limit:
                    raise ValueError("Källsvaret överskrider bytegränsen.")
                if metadata["Content-Length"] and len(body) != int(metadata["Content-Length"]):
                    raise OSError("Ofullständigt HTTP-svar.")
                return body, metadata
        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (OSError, urllib.error.URLError):
            if attempt == 2:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("Källan kunde inte läsas.")


def find_links(body, url):
    parser = Links()
    parser.feed(body.decode("latin-1"))
    return sorted(set(urllib.parse.urljoin(url, link) for link in parser.links))


def discover(directory):
    directory = Path(directory)
    path = directory / "manifest.json"
    if path.exists():
        return read_json(path)
    progress_path = directory / "discovery.json"
    progress = read_json(progress_path) if progress_path.exists() else {}
    settings = fingerprint({"towns": TOWNS, "categories": CATEGORIES, "rights": RIGHTS})
    if progress and progress.get("settings") != settings:
        raise ValueError("Urvalet har ändrats; använd en ny arbetskatalog.")
    progress.setdefault("settings", settings)
    progress.setdefault("records", {})
    records = []
    for town_index, (town, relative) in enumerate(TOWNS.items()):
        page_url = BASE + relative + "/index.html"
        body, _ = source_request(page_url, 256 * 1024)
        links = find_links(body, page_url)
        for category_index, category in enumerate(CATEGORIES):
            key = f"{town}/{category}"
            if key not in progress["records"]:
                matches = [u for u in links if urllib.parse.urlsplit(u).path.endswith(f"/{category}.html")]
                if len(matches) != 1:
                    raise ValueError(f"{town}: saknat eller tvetydigt talarval {category}.")
                speaker_page = matches[0]
                speaker_body, _ = source_request(speaker_page, 256 * 1024)
                audio = [u for u in find_links(speaker_body, speaker_page) if u.lower().endswith(".wav")]
                if len(audio) != 1:
                    raise ValueError(f"{town}: talarval saknar entydig WAV-länk.")
                _, revision = source_request(audio[0], 0, head=True)
                size = int(revision["Content-Length"] or 0)
                if not 44 < size <= MAX_AUDIO_BYTES or not revision["Last-Modified"]:
                    raise ValueError("Oväntad källstorlek eller revisionsuppgift.")
                # Roterad ålders-/könsfördelning; alla klipp från personen följer denna split.
                slot = (category_index + town_index) % 4
                split = ("train", "train", "validation", "test")[slot]
                progress["records"][key] = {"id": hashlib.sha256(key.encode()).hexdigest()[:20],
                    "speaker_group": key, "recording_group": key, "label": town, "split": split,
                    "source_page": speaker_page, "source_page_sha256": hashlib.sha256(speaker_body).hexdigest(),
                    "url": audio[0], "bytes": size, "revision": revision,
                    "label_type": "source_local_dialect_sample",
                    "quality_flags": ["upbringing_not_individually_verified", "interviewer_not_diarized"]}
                write_json(progress_path, progress)
                print(f"Metadata sparad: {len(progress['records'])}/16", flush=True)
            records.append(progress["records"][key])
    if len({r["url"] for r in records}) != len(records):
        raise ValueError("Samma ljudlänk förekommer flera gånger.")
    manifest = {"version": "swedia-public-four-towns-v1", "rights": RIGHTS, "records": records}
    write_json(path, manifest)
    return manifest


def run_rclone(arguments, *, content=None):
    process = subprocess.Popen(["rclone", *arguments, *FLAGS], stdin=subprocess.PIPE if content is not None else None,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        stdout, stderr = process.communicate(content, timeout=90)
        if process.returncode:
            raise RuntimeError("rclone misslyckades: " + stderr.decode(errors="replace")[-2000:])
        return stdout
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def ensure_object(record, directory):
    path = Path(directory) / "objects" / (record["id"] + ".json")
    binding = fingerprint(record)
    if path.exists():
        saved = read_json(path)
        if saved["binding"] != binding:
            raise ValueError("Källposten har ändrats; använd en ny arbetskatalog.")
        return saved
    check_space(directory)
    headers = {"If-Unmodified-Since": record["revision"]["Last-Modified"]}
    if record["revision"].get("ETag"):
        headers["If-Match"] = record["revision"]["ETag"]
    content, revision = source_request(record["url"], MAX_AUDIO_BYTES, headers=headers)
    if len(content) != record["bytes"] or revision["Last-Modified"] != record["revision"]["Last-Modified"]:
        raise ValueError("Källans revision/storlek har ändrats.")
    if not content.startswith(b"RIFF") or content[8:12] != b"WAVE":
        raise ValueError("Svaret är ingen RIFF/WAVE-fil.")
    digest = hashlib.sha256(content).hexdigest()
    destination = REMOTE + "/" + digest + ".wav"
    # Innehållsadresserat projektobjekt. Återförsök efter avbrott skriver samma byte till samma väg.
    run_rclone(["rcat", destination, "--size", str(len(content)), "--immutable"], content=content)
    verified, _ = stream_object(destination, len(content))
    if hashlib.sha256(verified).hexdigest() != digest:
        raise ValueError("Koofr-kopian kunde inte verifieras.")
    saved = {"binding": binding, "remote": destination, "sha256": digest, "bytes": len(content)}
    write_json(path, saved)
    return saved
