"""Beständiga delsteg och processlås för den lilla träningspiloten."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pickle
import shutil

RESERVE_BYTES = 8 * 1024**3
MAX_STATE_BYTES = 16 * 1024**2
MAGIC = b"DIALECT-CHECKPOINT-1\n"


class CorruptCheckpoint(ValueError):
    pass


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def check_space(path):
    if shutil.disk_usage(path).free < RESERVE_BYTES:
        raise RuntimeError("Mindre än 8 GiB ledigt. Frigör utrymme och kör samma kommando igen.")


def atomic_write(path, content):
    """Lämna antingen föregående eller hela nya filen vid processavbrott."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    check_space(path.parent)
    pending = path.with_name(path.name + ".pending")
    descriptor = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as out:
        out.write(content)
        out.flush()
        os.fsync(out.fileno())
    os.replace(pending, path)
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def write_json(path, value):
    atomic_write(path, (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())


def read_json(path):
    path = Path(path)
    if path.stat().st_size > MAX_STATE_BYTES:
        raise ValueError("Oväntat stor metadatafil.")
    return json.loads(path.read_bytes())


def encode_snapshot(value):
    payload = pickle.dumps(value, protocol=5)
    if len(payload) > MAX_STATE_BYTES:
        raise ValueError("Checkpoint överskrider 16 MiB.")
    return MAGIC + hashlib.sha256(payload).hexdigest().encode() + b"\n" + payload


def decode_snapshot(content):
    if len(content) > MAX_STATE_BYTES + 100 or not content.startswith(MAGIC):
        raise CorruptCheckpoint("Felaktig checkpointheader eller storlek.")
    checksum, separator, payload = content[len(MAGIC):].partition(b"\n")
    if not separator or hashlib.sha256(payload).hexdigest().encode() != checksum:
        raise CorruptCheckpoint("Checkpointens kontrollsumma avviker.")
    # Endast egna betrodda lokala filer får läsas. Hash är inte autentisering.
    try:
        return pickle.loads(payload)
    except Exception as exc:
        raise CorruptCheckpoint("Checkpoint kunde inte läsas.") from exc


def read_snapshot(path):
    path = Path(path)
    if path.stat().st_size > MAX_STATE_BYTES + 100:
        raise CorruptCheckpoint("För stor checkpoint.")
    return decode_snapshot(path.read_bytes())


def load_checkpoint(path):
    path = Path(path)
    previous = path.with_name(path.name + ".previous")
    try:
        return read_snapshot(path)
    except (CorruptCheckpoint, FileNotFoundError):
        if previous.exists():
            print("Använder föregående verifierade checkpoint.", flush=True)
            return read_snapshot(previous)
        raise


def save_checkpoint(path, value):
    path = Path(path)
    content = encode_snapshot(value)
    if path.exists():
        try:
            old = path.read_bytes()
            decode_snapshot(old)
        except CorruptCheckpoint:
            pass
        else:
            atomic_write(path.with_name(path.name + ".previous"), old)
    atomic_write(path, content)


@contextmanager
def run_lock(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # Låsfilens inode behålls; kärnan släpper låset även efter SIGKILL.
    with (directory / "run.lock").open("a+") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("En träning kör redan mot samma arbetskatalog.") from exc
        try:
            lock.seek(0)
            lock.truncate()
            lock.write(str(os.getpid()))
            lock.flush()
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
