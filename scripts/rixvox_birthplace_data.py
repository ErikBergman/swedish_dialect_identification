"""Versionslåsta personkopplingar, födelseortskoordinater och strömmade ljudfeatures."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sqlite3
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pyarrow.parquet as pq

from audit_rixvox import REVISION, RixVoxParquet, source_catalogue
import train
from training_progress import TrainingProgress
from training_state import atomic_write, check_space, fingerprint, read_json, write_json


SWERIK_REVISION = "886131d8338105fac866866913bceb051b50fc4c"
SWERIK = f"https://raw.githubusercontent.com/swerik-project/riksdagen-persons/{SWERIK_REVISION}/data/"
USER_AGENT = "SwedishDialectIdentification/1.0 (https://github.com/ErikBergman/swedish_dialect_identification)"
COLUMNS = ["speaker_id", "riksdagen_id", "duration", "is_silence", "lang_prob_sv", "wer_whisper"]
ATTRIBUTION = {
    "audio": "KBLab, RixVox-v2, ODC-BY 1.0. Originalkälla Sveriges riksdags öppna data.",
    "dataset": "https://huggingface.co/datasets/KBLab/rixvox-v2",
    "license": "https://opendatacommons.org/licenses/by/1.0/",
    "birthplaces": "SWERIKs Wikidata-baserade personmetadata; Wikidata CC0.",
    "coordinates": "Wikidata P625, CC0; exakta entitetsrevisioner sparas i källcachen.",
    "wikidata_license": "https://www.wikidata.org/wiki/Wikidata:Licensing",
}


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            digest.update(block)
    return digest.hexdigest()


def cached_download(directory, name, url, limit=16 * 1024**2):
    path = directory / name
    receipt = path.with_suffix(path.suffix + ".receipt.json")
    if path.exists() and receipt.exists():
        reference = read_json(receipt)
        if reference["url"] != url or path.stat().st_size > limit or sha256(path) != reference["sha256"]:
            raise ValueError(f"Källcachen är ändrad eller skadad: {path}")
        return path.read_bytes()
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
    for attempt in range(6):
        try:
            with urlopen(request, timeout=60) as response:
                content = response.read(limit + 1)
            if not content or len(content) > limit:
                raise ValueError(f"Oväntad svarsstorlek från {url.split('?')[0]}")
            if name.endswith(".json"):
                document = json.loads(content)
                if "error" in document or "entities" not in document:
                    raise OSError("Wikidatas API returnerade ett fel. Försöker igen.")
            break
        except HTTPError as error:
            code = error.code
            error.close()
            if code not in (408, 429, 500, 502, 503, 504) or attempt == 5:
                raise OSError(f"Källservern svarade HTTP {code}.") from None
        except OSError:
            if attempt == 5:
                raise
        sleep(min(2 ** attempt, 30))
    atomic_write(path, content)
    write_json(receipt, {"url": url, "sha256": hashlib.sha256(content).hexdigest()})
    return content


def coordinate(entity):
    claims = [claim for claim in entity.get("claims", {}).get("P625", [])
              if claim.get("rank") != "deprecated"]
    preferred = [claim for claim in claims if claim.get("rank") == "preferred"]
    points = set()
    for claim in preferred or claims:
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
        if value.get("globe", "").endswith("/Q2"):
            point = value.get("latitude"), value.get("longitude")
            if all(isinstance(v, (int, float)) and np.isfinite(v) for v in point):
                if -90 <= point[0] <= 90 and -180 <= point[1] <= 180:
                    points.add(point)
    return list(next(iter(points))) if len(points) == 1 else None


def person_links(person_rows, birth_rows):
    aliases = defaultdict(set)
    births = defaultdict(set)
    for row in person_rows:
        person = row["person_id"]
        aliases[person].add(person)
        if row["riksdagen_id"]:
            aliases[row["riksdagen_id"]].add(person)
    for row in birth_rows:
        match = re.fullmatch(r"https?://www.wikidata.org/entity/(Q[0-9]+)", row["link"])
        # A missing or malformed link also makes a person's birthplace unresolved.
        births[row["person_id"]].add(match[1] if match else None)
    unambiguous = {person: next(iter(values)) for person, values in births.items()
                   if len(values) == 1 and None not in values and person in aliases}
    return {key: sorted(values) for key, values in aliases.items()}, unambiguous


def load_people(directory, seed):
    path = directory / "people-private.json"
    if path.exists():
        result = read_json(path)
        if result["swerik_revision"] != SWERIK_REVISION or result["seed"] != seed:
            raise ValueError("Personregistret hör till en annan körplan.")
        return result
    source = directory / "sources"
    tables = {}
    with TrainingProgress(2, description="SWERIK-personregister") as progress:
        for name in ("person.csv", "place_of_birth.csv"):
            started = monotonic()
            content = cached_download(source, name, SWERIK + name, 2 * 1024**2)
            tables[name] = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
            progress.advance(batch_seconds=monotonic() - started)
    aliases, births = person_links(tables["person.csv"], tables["place_of_birth.csv"])
    ids = sorted(set(births.values()))
    entities = {}
    with TrainingProgress((len(ids) + 19) // 20, description="Födelseortskoordinater") as progress:
        for start in range(0, len(ids), 20):
            started = monotonic()
            batch = ids[start:start + 20]
            url = "https://www.wikidata.org/w/api.php?" + urlencode({
                "action": "wbgetentities", "ids": "|".join(batch), "props": "claims", "format": "json", "maxlag": 5})
            content = cached_download(source / "wikidata", fingerprint(batch) + ".json", url)
            response = json.loads(content)
            if "error" in response or not set(batch) <= response.get("entities", {}).keys():
                raise ValueError("Wikidatas koordinatsvar saknar begärda entiteter.")
            for key, entity in response["entities"].items():
                entities[key] = {"coordinates": coordinate(entity), "revision": entity.get("lastrevid")}
            progress.advance(batch_seconds=monotonic() - started)
    people = {}
    for person, place in births.items():
        entry = entities[place]
        if entry["coordinates"] is not None:
            bucket = int(fingerprint([seed, person])[:8], 16) % 100
            people[person] = {"place_id": place, **entry,
                              "split": "train" if bucket < 70 else "validation" if bucket < 85 else "test"}
    if not people:
        raise ValueError("Inga entydiga födelseortskoordinater hittades.")
    result = {"swerik_revision": SWERIK_REVISION, "seed": seed, "aliases": aliases, "people": people,
              "source_people": len(tables["person.csv"]), "unambiguous_birthplaces": len(births),
              "source_sha256": {name: sha256(source / name) for name in tables}, "attribution": ATTRIBUTION}
    write_json(path, result)
    return result


def resolve_person(speaker, riksdagen, aliases):
    candidates = set(aliases.get(speaker, ())) | set(aliases.get(riksdagen, ()))
    return next(iter(candidates)) if len(candidates) == 1 else None


def open_parquet(item):
    stream = RixVoxParquet(item["path"], item["size"])
    try:
        parquet = pq.ParquetFile(stream, pre_buffer=True)
    except BaseException:
        stream.close()
        raise
    return stream, parquet


def inspect_shard(item, registry, binding):
    stream, parquet = open_parquet(item)
    with stream, parquet:
        rows = parquet.read(columns=COLUMNS, use_threads=False).to_pylist()
        groups, counts = [], Counter()
        absolute = 0
        for group in range(parquet.num_row_groups):
            count = parquet.metadata.row_group(group).num_rows
            retained = []
            for offset, row in enumerate(rows[absolute:absolute + count]):
                person = resolve_person(row["speaker_id"], row["riksdagen_id"], registry["aliases"])
                if person not in registry["people"]:
                    counts["unresolved_person_or_birthplace"] += 1
                    continue
                duration, wer = row["duration"] or 0, row["wer_whisper"]
                if (row["is_silence"] is not False or not 6000 <= duration <= 30000
                        or not 0.9 <= (row["lang_prob_sv"] or 0) <= 1 or wer is None or not 0 <= wer <= 0.5):
                    counts["quality_filter"] += 1
                    continue
                retained.append({"offset": offset, "person": person, "duration_ms": duration})
            groups.append({"group": group, "rows": retained})
            absolute += count
        if absolute != len(rows):
            raise ValueError("Parquet-grupper och metadatarader har olika längd.")
    return {"binding": binding, "groups": groups, "source_rows": len(rows), "excluded": dict(counts)}


def metadata(directory, registry, binding, shards):
    catalogue_path = directory / "catalogue.json"
    if not catalogue_path.exists():
        write_json(catalogue_path, source_catalogue())
    catalogue = {int(key): value for key, value in read_json(catalogue_path).items()}
    parts = {}
    for number in shards:
        path = directory / "metadata" / f"{number:04d}.json"
        if path.exists():
            part = read_json(path)
            if part["binding"] != binding:
                raise ValueError("Metadata hör till en annan körplan.")
            parts[number] = part
    with TrainingProgress(len(shards), description="RixVox-metadata", saved=len(parts)) as progress:
        started = monotonic()
        with ThreadPoolExecutor(max_workers=4) as workers:
            jobs = {workers.submit(inspect_shard, catalogue[n], registry, binding): n
                    for n in shards if n not in parts}
            for job in as_completed(jobs):
                number = jobs[job]
                parts[number] = job.result()
                write_json(directory / "metadata" / f"{number:04d}.json", parts[number])
                progress.advance(batch_seconds=monotonic() - started)
                started = monotonic()
    return catalogue, parts


def feature_database(path, binding):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA synchronous=FULL")
    connection.execute("PRAGMA cache_size=-16000")
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS settings (binding TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS groups (id TEXT PRIMARY KEY, clips INTEGER NOT NULL, rejected INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS clips (
            id TEXT PRIMARY KEY, person TEXT NOT NULL, split TEXT NOT NULL,
            latitude REAL NOT NULL, longitude REAL NOT NULL, audio_hash TEXT NOT NULL,
            features BLOB NOT NULL);
    """)
    previous = connection.execute("SELECT binding FROM settings").fetchall()
    if previous and previous != [(binding,)]:
        connection.close()
        raise ValueError("Featurecachen hör till en annan körplan.")
    if not previous:
        with connection:
            connection.execute("INSERT INTO settings VALUES (?)", (binding,))
    return connection


def save_audio_group(connection, number, group, item, registry):
    key = f"{number:04d}-{group['group']:04d}"
    if connection.execute("SELECT 1 FROM groups WHERE id=?", (key,)).fetchone():
        return
    records, rejected = [], 0
    if group["rows"]:
        stream, parquet = open_parquet(item)
        with stream, parquet:
            meta = parquet.metadata.row_group(group["group"])
            columns = [meta.column(i) for i in range(meta.num_columns)
                       if meta.column(i).path_in_schema == "audio.bytes"]
            if (len(columns) != 1 or meta.num_rows > 100
                    or max(columns[0].total_compressed_size, columns[0].total_uncompressed_size) > 128 * 1024**2):
                raise ValueError("RixVox-ljudgruppen överskrider RAM-budgeten.")
            table = parquet.read_row_group(group["group"], columns=["audio", "speaker_id", "riksdagen_id", "duration"],
                                           use_threads=False)
            for row in group["rows"]:
                offset, person = row["offset"], row["person"]
                actual = resolve_person(table["speaker_id"][offset].as_py(), table["riksdagen_id"][offset].as_py(),
                                        registry["aliases"])
                if actual != person or table["duration"][offset].as_py() != row["duration_ms"]:
                    raise ValueError("Ljudraden stämmer inte med metadataurvalet.")
                audio = table["audio"][offset].as_py()["bytes"]
                if not audio or len(audio) > 2 * 1024**2:
                    raise ValueError("Ljudklippet har oväntad storlek.")
                signal = train.decode_audio(audio)
                if abs(len(signal) / 16 - row["duration_ms"]) > 350:
                    raise ValueError("Ljudlängden stämmer inte med källmetadata.")
                if float(np.std(signal)) < 10 ** (-45 / 20):
                    rejected += 1
                    continue
                features = train.extract_features(audio).mean(axis=0).astype("<f4")
                label = registry["people"][person]
                # Hash decoded mono PCM, including a fixed common sample rate.
                digest = hashlib.sha256(signal.astype("<f4").tobytes()).hexdigest()
                records.append((f"{key}-{offset:03d}", person, label["split"], *label["coordinates"],
                                digest, features.tobytes()))
    with connection:
        connection.executemany("INSERT INTO clips VALUES (?,?,?,?,?,?,?)", records)
        connection.execute("INSERT INTO groups VALUES (?,?,?)", (key, len(records), rejected))


def prepare_features(directory, connection, catalogue, parts, registry, *, check_only=False):
    groups = [(number, group) for number in sorted(parts) for group in parts[number]["groups"]]
    saved = connection.execute("SELECT COUNT(*) FROM groups").fetchone()[0]
    with TrainingProgress(len(groups), description="Ljudfeatures · grupper", saved=saved) as progress:
        for number, group in groups:
            key = f"{number:04d}-{group['group']:04d}"
            if connection.execute("SELECT 1 FROM groups WHERE id=?", (key,)).fetchone():
                continue
            started = monotonic()
            check_space(directory)
            save_audio_group(connection, number, group, catalogue[number], registry)
            progress.advance(batch_seconds=monotonic() - started)
            if check_only and group["rows"]:
                return
