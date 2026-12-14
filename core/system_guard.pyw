"""
system_guard.pyw

Mutex-backed master system guard process (disguised as WinLogonAssist.exe).
Monitors the execution state of all background helpers and respawns them if killed.
"""

import time
import os
import sys
import ctypes
from typing import List, Tuple

BASE_DIR: str = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

if sys.stdout is None:
    class DummyStream:
        def write(self, text: str) -> None: pass
        def flush(self) -> None: pass
    sys.stdout = DummyStream()
    sys.stderr = DummyStream()

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(os.path.dirname(sys.executable))
    ROOT_DIR: str = os.path.dirname(BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(BASE_DIR)
PYTHON_BIN: str = os.path.join(ROOT_DIR, "bin")
WRITABLE_DIR: str = os.path.join(ROOT_DIR, "authenticated_users_kakikomi_true")
os.makedirs(WRITABLE_DIR, exist_ok=True)

from win_utils import ensure_processes_running

TARGETS: List[Tuple[str, str]] = [
    ("main.pyw", os.path.join(PYTHON_BIN, "AudioDG_helper.exe")),
    ("watcher.pyw", os.path.join(PYTHON_BIN, "FontHost_worker.exe")),
    ("monitor.pyw", os.path.join(PYTHON_BIN, "SpoolerSub_helper.exe")),
    ("system_guard.pyw", os.path.join(PYTHON_BIN, "WinLogonAssist.exe")),
]
MY_FILENAME: str = "system_guard.pyw"


def main() -> None:
    """
    Main system guard loop. Acquires primary guard mutex and continuously enforces process persistence.
    """
    ERROR_ALREADY_EXISTS = 183
    ctypes.windll.kernel32.SetLastError(0)
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "URLBlocker_Guard_Mutex_08")  # noqa: F841
    last_err = ctypes.windll.kernel32.GetLastError()
    if last_err == ERROR_ALREADY_EXISTS:
        return

    while True:
        try:
            ensure_processes_running(BASE_DIR, MY_FILENAME, TARGETS)
        except Exception:
            import traceback
            with open(os.path.join(WRITABLE_DIR, "guard_fatal.txt"), "a") as f:
                f.write(traceback.format_exc() + "\n")
        time.sleep(0.2)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(os.path.join(WRITABLE_DIR, "guard_fatal.txt"), "w") as f:
            f.write(traceback.format_exc())
