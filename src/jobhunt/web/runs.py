"""Runs the job hunt in the background, one at a time, and reports progress.

State lives in this process, so host the dashboard with ONE worker process (threads are fine).
This class is the seam for a task queue: a Celery version only has to offer the same start() and status().
"""
import logging
import threading
import time

from jobhunt.core.log_setup import run_file_handler
from jobhunt.pipeline import run


class RunManager:
    def __init__(self, memory_log, on_finish=lambda: None):
        self._log = memory_log
        self._on_finish = on_finish
        self._lock = threading.Lock()
        self._state = {"running": False, "started": None, "finished": None, "summary": None, "error": None}

    def start(self, what):
        """False if a run is already in progress."""
        with self._lock:
            if self._state["running"]:
                return False
            self._state.update(running=True, started=time.strftime("%H:%M:%S"), finished=None, summary=None, error=None)
        self._log.lines.clear()
        threading.Thread(target=self._work, args=(what,), daemon=True).start()
        return True

    def status(self):
        return {**self._state, "log": list(self._log.lines)[-60:]}

    def _work(self, what):
        handler = None
        try:
            handler = run_file_handler("-dashboard")
            logging.getLogger().addHandler(handler)
            self._state["summary"] = run(what)
            logging.info("Summary: %s", self._state["summary"])
        except Exception as e:
            logging.exception("run failed")
            self._state["error"] = str(e)
        finally:
            if handler:
                logging.getLogger().removeHandler(handler)
                handler.close()
            self._on_finish()
            self._state.update(running=False, finished=time.strftime("%H:%M:%S"))
