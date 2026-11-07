#!/usr/bin/env python3
"""Bygg och slå upp orter, postnummer och prefix i ett lokalt koordinatdataset."""

import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
import unicodedata
from urllib.request import urlopen
import zipfile

from training_state import atomic_write, check_space, run_lock, write_json


ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data/geography-v1"
SOURCES = {
    "postcodes": "https://download.geonames.org/export/zip/SE.zip",
    "places": "https://download.geonames.org/export/dump/SE.zip",
}
ATTRIBUTION = "GeoNames (https://www.geonames.org/), CC BY 4.0, bearbetad"
MAX_ARCHIVE = 8 * 1024**2
MAX_MEMBER = 32 * 1024**2
PLACE_CODES = {"PPL", "PPLA", "PPLA2", "PPLA3", "PPLA4", "PPLA5",
               "PPLC", "PPLL", "PPLX", "PPLS"}
FIELDS = ("kind", "key", "name", "municipality_code", "source_id", "source_accuracy",
          "latitude", "longitude", "supporting_postcodes", "distinct_points", "source_spread_km")


def place_key(value):
    return unicodedata.normalize("NFC", " ".join(value.split())).casefold()


def postal_key(value):
    match = re.fullmatch(r"(?:SE-)?([0-9]{3}) *([0-9]{2})", value.strip(), re.IGNORECASE)
    if match is None:
        raise ValueError("Ange ett femsiffrigt postnummer.")
    return "".join(match.groups())


def coordinates(latitude, longitude):
    point = float(latitude), float(longitude)
    if not (-90 <= point[0] <= 90 and -180 <= point[1] <= 180):
        raise ValueError("Koordinater utanför WGS84.")
    return point


def source_rows(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        member = archive.getinfo("SE.txt")
        if member.file_size > MAX_MEMBER:
            raise ValueError("GeoNames-arkivets SE.txt är för stor.")
        with io.TextIOWrapper(archive.open(member), encoding="utf-8") as stream:
            yield from csv.reader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)


def place_rows(content):
    for row in source_rows(content):
        if len(row) != 19 or row[8] != "SE":
            raise ValueError("Oväntad rad i GeoNames ortnamnsfil.")
        if row[6] == "P" and row[7] in PLACE_CODES:
            latitude, longitude = coordinates(row[4], row[5])
            yield {"kind": "place", "key": place_key(row[1]), "name": row[1],
                   "municipality_code": row[11], "source_id": row[0],
                   "latitude": latitude, "longitude": longitude}


def postcode_rows(content):
    for row in source_rows(content):
        if len(row) != 12 or row[0] != "SE":
            raise ValueError("Oväntad rad i GeoNames postnummerfil.")
        latitude, longitude = coordinates(row[9], row[10])
        yield {"kind": "postcode", "key": postal_key(row[1]), "name": row[2],
               "municipality_code": row[6], "source_accuracy": int(row[11]) if row[11] else None,
               "latitude": latitude, "longitude": longitude}


def distance_km(point, other):
    latitude, longitude, other_latitude, other_longitude = map(math.radians, (*point, *other))
    haversine = (math.sin((other_latitude - latitude) / 2)**2
                 + math.cos(latitude) * math.cos(other_latitude)
                 * math.sin((other_longitude - longitude) / 2)**2)
    return 6371.0088 * 2 * math.asin(min(1, math.sqrt(haversine)))


def prefix_rows(postcodes):
    by_postcode = defaultdict(list)
    for row in postcodes:
        by_postcode[row["key"]].append(row)
    groups = defaultdict(list)
    for key, matches in by_postcode.items():
        if len(matches) == 1 and (matches[0]["source_accuracy"] or 0) >= 4:
            row = matches[0]
            groups[key[:3]].append((row["latitude"], row["longitude"]))
    for key, points in sorted(groups.items()):
        unique = sorted(set(points))
        centre = tuple(math.fsum(axis) / len(unique) for axis in zip(*unique))
        spread = max(distance_km(centre, point) for point in unique) if len(unique) > 1 else None
        yield {"kind": "postal_prefix", "key": key, "latitude": round(centre[0], 6),
               "longitude": round(centre[1], 6), "supporting_postcodes": len(points),
               "distinct_points": len(unique), "source_spread_km": round(spread, 2) if spread is not None else None}


def archive_bytes(path, url, download):
    if path.is_file() and not download:
        with path.open("rb") as stream:
            content = stream.read(MAX_ARCHIVE + 1)
    else:
        with urlopen(url, timeout=30) as response:
            if response.geturl() != url:
                raise ValueError("Oväntad omdirigering vid hämtning från GeoNames.")
            content = response.read(MAX_ARCHIVE + 1)
    if not content or len(content) > MAX_ARCHIVE:
        raise ValueError("Oväntad storlek på GeoNames-arkivet.")
    return content


def build(directory, *, download=False):
    with run_lock(directory):
        check_space(directory)
        paths = {kind: directory / "sources" / f"{kind}-SE.zip" for kind in SOURCES}
        archives = {kind: archive_bytes(path, SOURCES[kind], download) for kind, path in paths.items()}
        places = list(place_rows(archives["places"]))
        postcodes = list(postcode_rows(archives["postcodes"]))
        if not places or not postcodes:
            raise ValueError("Både orter och postnummer måste finnas i källfilerna.")
        prefixes = list(prefix_rows(postcodes))
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(places + postcodes + prefixes,
                                key=lambda row: (row["kind"], row["key"], row.get("source_id", ""))))
        content = stream.getvalue().encode("utf-8")
        manifest = {
            "dataset": "geography-v1", "coordinate_system": "EPSG:4326",
            "targets": ["latitude", "longitude"], "attribution": ATTRIBUTION,
            "license": "https://creativecommons.org/licenses/by/4.0/",
            "row_counts": {"place": len(places), "postcode": len(postcodes), "postal_prefix": len(prefixes)},
            "source_prefixes": len({row["key"][:3] for row in postcodes}),
            "csv_sha256": hashlib.sha256(content).hexdigest(),
            "sources": {kind: {"url": SOURCES[kind], "archive": str(paths[kind].relative_to(directory)),
                               "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
                        for kind, data in archives.items()},
        }
        for kind, path in paths.items():
            if download or not path.is_file():
                atomic_write(path, archives[kind])
        atomic_write(directory / "locations.csv", content)
        write_json(directory / "manifest.json", manifest)
    return manifest


def lookup(directory, kind, value, municipality=None):
    if kind == "place":
        key = place_key(value)
    elif kind == "postcode":
        key = postal_key(value)
    else:
        key = value.strip()
        if re.fullmatch(r"[0-9]{3}", key) is None:
            raise ValueError("Ange ett tresiffrigt postnummerprefix.")
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    content = (directory / "locations.csv").read_bytes()
    if hashlib.sha256(content).hexdigest() != manifest["csv_sha256"]:
        raise ValueError("Koordinatfil och manifest hör inte ihop. Bygg om datasetet.")
    rows = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""))
    matches = [row for row in rows if row["kind"] == kind and row["key"] == key
               and (municipality is None or row["municipality_code"] == municipality)]
    for row in matches:
        for field in ("latitude", "longitude", "source_spread_km"):
            row[field] = float(row[field]) if row[field] else None
        for field in ("source_accuracy", "supporting_postcodes", "distinct_points"):
            row[field] = int(row[field]) if row[field] else None
    status = "matched" if len(matches) == 1 else "ambiguous" if matches else "missing"
    return {"status": status, "matches": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_command = commands.add_parser("build", help="Bygg datasetet från sparade eller publika källfiler")
    build_command.add_argument("--download", action="store_true", help="Hämta nya källfiler även om en kopia finns")
    lookup_command = commands.add_parser("lookup", help="Slå upp en ort, ett postnummer eller ett prefix")
    selection = lookup_command.add_mutually_exclusive_group(required=True)
    selection.add_argument("--place")
    selection.add_argument("--postcode")
    selection.add_argument("--prefix", dest="postal_prefix")
    lookup_command.add_argument("--municipality", help="Fyrsiffrig kommunkod för att skilja orter åt")
    args = parser.parse_args()
    try:
        if args.command == "build":
            result = build(DIRECTORY, download=args.download)
        else:
            kind = next(field for field in ("place", "postcode", "postal_prefix") if getattr(args, field) is not None)
            if args.municipality is not None and (kind == "postal_prefix" or not re.fullmatch(r"[0-9]{4}", args.municipality)):
                parser.error("Kommunkod ska ha fyra siffror och kan användas för ort eller postnummer.")
            result = lookup(DIRECTORY, kind, getattr(args, kind), args.municipality)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
