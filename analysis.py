# @Author: Ibrahim Bashir
# @Date: 20 December 2026
# @Version: 1.0.0
# Turns the recorded snapshots into one number: how much memory sat in 'idle' programs.

import csv
import statistics
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

# CPU time that grows by less than this between snapshots counts as "unchanged".
CPU_EPSILON = 0.05


class Sample(NamedTuple):
    ts: int
    pid: int
    created: int
    name: str
    rss: int
    cpu: float


@dataclass
class Report:
    hours: float
    snapshots: int          # snapshots used for the averages
    warm_up_snapshots: int  # early snapshots skipped (no program can be idle yet)
    avg_total: float        # average bytes held by all programs
    avg_idle: float         # average bytes held by idle programs
    peak_idle: float
    top_programs: list      # [(name, average idle bytes)], biggest first
    timeline: list          # [(ts, total bytes, idle bytes)]

    @property
    def idle_share(self):
        return self.avg_idle / self.avg_total if self.avg_total else 0.0


def load_samples(path):
    # Read the data file. Returns (samples, number_of_damaged_lines_skipped).
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError("No data file yet. Press Start recording first.")
    samples, skipped = [], 0
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                samples.append(Sample(int(row["ts"]), int(row["pid"]), int(row["created"]),
                                      row["name"], int(row["rss"]), float(row["cpu"])))
            except (KeyError, TypeError, ValueError):
                skipped += 1  # a half-written or edited line: ignore it
    return samples, skipped


def analyse(samples, idle_seconds=300):
    # Add up the memory of programs whose CPU time has not changed for idle_seconds.
    if not samples:
        raise ValueError("The data file is empty. Record for a while first.")

    # Work out how far apart the snapshots normally are.
    stamps = sorted({s.ts for s in samples})
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    typical = statistics.median(gaps) if gaps else 60
    # A much longer gap means the recorder was off (or the laptop slept),
    # so we cannot claim a program stayed idle across it.
    max_gap = typical * 2.5

    first_countable = stamps[0] + idle_seconds
    countable = [t for t in stamps if t >= first_countable]
    if not countable:
        raise ValueError(f"Need at least {idle_seconds // 60} minutes of data before anything can count as idle.")

    total = defaultdict(int)       # time -> bytes held by every program
    idle = defaultdict(int)        # time -> bytes held by idle programs
    idle_by_name = defaultdict(int)

    for s in samples:
        total[s.ts] += s.rss

    # Follow each program separately. (pid, created) identifies one running program.
    by_program = defaultdict(list)
    for s in samples:
        by_program[(s.pid, s.created)].append(s)

    for history in by_program.values():
        history.sort(key=lambda s: s.ts)
        quiet_since = history[0].ts   # when its CPU time last changed
        for i, s in enumerate(history):
            if i > 0:
                before = history[i - 1]
                if s.ts - before.ts > max_gap or s.cpu - before.cpu > CPU_EPSILON:
                    quiet_since = s.ts   # it worked, or we lost sight of it: restart the clock
            if s.ts - quiet_since >= idle_seconds:
                idle[s.ts] += s.rss
                idle_by_name[s.name] += s.rss

    count = len(countable)
    top = sorted(((name, size / count) for name, size in idle_by_name.items()),
                 key=lambda item: item[1], reverse=True)
    return Report(
        hours=(stamps[-1] - stamps[0]) / 3600,
        snapshots=count,
        warm_up_snapshots=len(stamps) - count,
        avg_total=sum(total[t] for t in countable) / count,
        avg_idle=sum(idle[t] for t in countable) / count,
        peak_idle=max(idle[t] for t in countable),
        top_programs=top,
        timeline=[(t, total[t], idle[t]) for t in stamps],
    )


def format_bytes(amount):
    # Turn a byte count into text such as '312.4 MiB'.
    for unit in ("B", "KiB", "MiB", "GiB"):
        if abs(amount) < 1024 or unit == "GiB":
            return f"{amount:.1f} {unit}" if unit != "B" else f"{amount:.0f} B"
        amount /= 1024
