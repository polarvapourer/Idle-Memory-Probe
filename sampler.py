# @Author: Ibrahim Bashir
# @Date: 20 December 2026
# @Version: 1.0.0
# Records how much memory each running program holds, and how much CPU time it has used.

import csv
import threading
import time
from pathlib import Path

import psutil

# The columns of the data file, in order.
FIELDS = ["ts", "pid", "created", "name", "rss", "cpu"]


def take_snapshot(now=None):
    """Look at every running program once and return one row per program.

    ts      = the moment of the snapshot (seconds since 1970)
    pid     = the program's process number
    created = when that process started (pid + created together identify it)
    name    = the program's file name, for example "chrome.exe"
    rss     = memory it holds in RAM right now, in bytes
    cpu     = total CPU time it has used so far, in seconds
    """
    moment = int(now if now is not None else time.time())
    rows = []
    # process_iter hands us each program; the listed fields are fetched safely.
    for proc in psutil.process_iter(["pid", "name", "create_time", "memory_info", "cpu_times"]):
        info = proc.info
        memory = info.get("memory_info")
        cpu = info.get("cpu_times")
        # Windows refuses to share details of some system programs. Those come
        # back as None, so we skip them instead of crashing.
        if memory is None or cpu is None or info.get("create_time") is None:
            continue
        rows.append([
            moment,
            info["pid"],
            int(info["create_time"]),
            info["name"] or "?",
            memory.rss,
            round(cpu.user + cpu.system, 2),
        ])
    return rows


def append_rows(path, rows):
    # Add rows to the end of the data file, creating it (with a header) if needed.
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if is_new:
            writer.writerow(FIELDS)
        writer.writerows(rows)


class Recorder:
    # Takes a snapshot every few seconds on a background thread.

    def __init__(self, path, interval_seconds=60):
        self.path = Path(path)
        self.interval_seconds = interval_seconds
        self.snapshots = 0          # how many snapshots were saved this run
        self.last_error = None      # a friendly message if saving failed
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self.last_error = None
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _loop(self):
        while not self._stop.is_set():
            try:
                append_rows(self.path, take_snapshot())
                self.snapshots += 1
                self.last_error = None
            except OSError as problem:
                # Most likely the file is open in another program such as Excel.
                self.last_error = f"Could not save a snapshot ({problem}). Close the file if it is open elsewhere."
            # wait() sleeps for the interval but wakes at once if stop() is called.
            self._stop.wait(self.interval_seconds)
