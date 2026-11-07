"""Visa sparade träningsbatchar och uppskatta tiden utifrån verkligt arbete."""

from datetime import timedelta
import hashlib
import math
from time import monotonic


# Only these exact display-only revisions share their previous checkpoint binding.
# Any other edit to a bound source file changes its digest as before.
DISPLAY_ONLY_DIGESTS = {
    "634a085980ed7595077cb12c658b1bde495dbf2f8d9360ac8cbdd4880d3c818a":
        "b4d2529c0f0e73aeef79e343197ee45d2eaaac9a871136b3b489069a2f1b3c5d",  # train.py
    "bed9423edbac0d5d4d57b84f5e058622ad33b6bdee40d3279864a597efb89abd":
        "4a7606d23ddbf28562378240003e8ec3304a648f8a657ceafc88d3569fdced06",  # cross_validate.py
    "ba1da8e05052cc476f9dd5902e2cb1c49003e2fe44a1853d2f342ca377f1c435":
        "f1a33c783ca9c88fe271b28930daef0477407b1cccfea0be5417e0e8786f5166",  # train_long.py
}


def training_source_digest(path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return DISPLAY_ONLY_DIGESTS.get(digest, digest)


def format_time(seconds):
    return "<1 s" if seconds < 1 else str(timedelta(seconds=math.ceil(seconds)))


class TrainingProgress:
    def __init__(self, total):
        try:
            from rich.console import Console
            from rich.progress import BarColumn, MofNCompleteColumn, Progress, TaskProgressColumn, TextColumn
        except ModuleNotFoundError as error:
            raise RuntimeError("Installera träningspaketen från requirements-training.lock med projektets .venv.") from error

        self.console = Console(stderr=True)
        self.interactive = self.console.is_terminal and not self.console.is_dumb_terminal
        self.progress = Progress(
            TextColumn("Träning"), BarColumn(bar_width=None), TaskProgressColumn(),
            MofNCompleteColumn(), TextColumn("{task.fields[timing]}"),
            console=self.console, auto_refresh=False, disable=not self.interactive,
        )
        self.task = self.progress.add_task("Träning", total=total, timing="Mäter takt …")
        self.total = total
        self.completed = 0
        self.measured_batches = 0
        self.elapsed = 0.0
        self.last_render = 0.0

    def __enter__(self):
        self.progress.start()
        if self.interactive:
            self.last_render = monotonic()
        else:
            self.render(force=True)
        return self

    def __exit__(self, *exception):
        self.progress.stop()
        if not self.interactive:
            self.render(force=True)

    def advance(self, *, saved=0, batch_seconds=None):
        was_calibrating = self.elapsed < 3
        self.completed += saved
        if batch_seconds is not None:
            self.completed += 1
            self.measured_batches += 1
            self.elapsed += batch_seconds
        remaining = self.total - self.completed
        if remaining == 0:
            timing = f"Klart på {format_time(self.elapsed)}" if self.measured_batches else "Redan sparat"
        elif self.elapsed >= 3:
            remaining_time = remaining * self.elapsed / self.measured_batches
            timing = f"Totalt ~{format_time(self.elapsed + remaining_time)} · Kvar ~{format_time(remaining_time)}"
        else:
            timing = "Mäter takt …"
        self.progress.update(self.task, completed=self.completed, timing=timing)
        if remaining:
            self.render(force=(self.interactive and saved > 0) or (was_calibrating and self.elapsed >= 3))

    def render(self, *, force=False):
        now = monotonic()
        if force or now - self.last_render >= (0.25 if self.interactive else 30):
            if self.interactive:
                self.progress.refresh()
            else:
                self.console.print(self.progress.get_renderable())
            self.last_render = now
