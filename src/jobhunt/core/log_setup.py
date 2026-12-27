"""Logging: every run writes logs/run-<time>.log, whether started from the terminal or the dashboard."""
import logging
import sys
from collections import deque
from datetime import datetime

from jobhunt.core import config

FILE_FORMAT = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S")
_NOISY = ("urllib3", "google", "gspread", "werkzeug")


def _root():
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for name in _NOISY:
        logging.getLogger(name).setLevel(logging.WARNING)
    return root


def run_file_handler(suffix=""):
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.LOGS_DIR / f"run-{datetime.now():%Y%m%d-%H%M}{suffix}.log"
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(FILE_FORMAT)
    return handler


def setup_cli_logging():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(FILE_FORMAT)
    root = _root()
    root.addHandler(console)
    root.addHandler(run_file_handler())


class MemoryLog(logging.Handler):
    """Keeps the latest lines so the dashboard can show a run's progress."""

    def __init__(self, maxlen=300):
        super().__init__()
        self.lines = deque(maxlen=maxlen)
        self.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))

    def emit(self, record):
        self.lines.append(self.format(record))

    def attach(self):
        _root().addHandler(self)
        return self
