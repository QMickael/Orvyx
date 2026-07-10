import subprocess
import sys
from pathlib import Path


class PlayController:
    def __init__(self, project_manager):
        self._pm = project_manager
        self._process: subprocess.Popen | None = None

    def is_running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def play(self) -> bool:
        if not self._pm.is_open:
            return False

        if self.is_running():
            self.stop()

        root = self._pm.root
        main_py = root / "main.py"

        if not main_py.exists():
            return False

        self._process = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(root),
        )
        return True

    def stop(self) -> None:
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None