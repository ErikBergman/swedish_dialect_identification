import contextlib
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import training_state as state


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.silence = contextlib.redirect_stdout(io.StringIO())
        self.silence.__enter__()
        self.addCleanup(self.silence.__exit__, None, None, None)

    def test_previous_checkpoint_recovers_corrupt_latest(self):
        path = self.root / "model.bin"
        state.save_checkpoint(path, {"step": 1})
        state.save_checkpoint(path, {"step": 2})
        path.write_bytes(b"broken")
        self.assertEqual(state.load_checkpoint(path), {"step": 1})

    def test_second_process_cannot_acquire_run_lock(self):
        script = "import sys;sys.path.insert(0,sys.argv[1]);from training_state import run_lock\nwith run_lock(sys.argv[2]): pass"
        with state.run_lock(self.root):
            result = subprocess.run([sys.executable, "-c", script, str(Path(state.__file__).parent),
                                     str(self.root)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        with state.run_lock(self.root):
            pass

    def test_sigkill_during_atomic_commit_preserves_previous(self):
        path = self.root / "model.bin"
        state.save_checkpoint(path, {"step": 1})
        script = '''
import os,signal,sys
sys.path.insert(0,sys.argv[1])
import training_state as s
original=s.os.replace
def stop_before_replace(source,target):
    if str(target).endswith('model.bin'):
        os.kill(os.getpid(),signal.SIGSTOP)
    original(source,target)
s.os.replace=stop_before_replace
s.save_checkpoint(sys.argv[2],{'step':2})
'''
        process = subprocess.Popen([sys.executable, "-c", script, str(Path(state.__file__).parent), str(path)])
        try:
            deadline = time.monotonic() + 5
            while not path.with_name("model.bin.pending").exists():
                if time.monotonic() > deadline:
                    self.fail("Testprocessen hann inte förbereda checkpoint.")
                time.sleep(0.01)
            os.kill(process.pid, signal.SIGKILL)
            process.wait(timeout=5)
            self.assertEqual(state.load_checkpoint(path), {"step": 1})
            state.save_checkpoint(path, {"step": 2})
            self.assertEqual(state.load_checkpoint(path), {"step": 2})
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def test_low_disk_reserve_rejects_writes(self):
        with patch.object(state.shutil, "disk_usage") as usage:
            usage.return_value.free = state.RESERVE_BYTES - 1
            with self.assertRaises(RuntimeError):
                state.atomic_write(self.root / "blocked", b"data")


if __name__ == "__main__":
    unittest.main()
