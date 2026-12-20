# @Author: Ibrahim Bashir
# @Date: 20 December 2026
# @Version: 1.0.0
# Checks for analysis.py and sampler.py. Run with: python -m unittest -v

import os
import unittest

from analysis import Sample, analyse, format_bytes
from sampler import take_snapshot

MIB = 1024 * 1024


def make_series(pid, name, rss_mib, cpu_values, start=0, step=60):
    # Invented data: one program seen once a minute with the given CPU times.
    return [Sample(start + i * step, pid, 1, name, rss_mib * MIB, cpu)
            for i, cpu in enumerate(cpu_values)]


class AnalysisTests(unittest.TestCase):
    def test_quiet_program_counts_after_five_minutes(self):
        # CPU time never changes, so from minute 5 on it is idle.
        samples = make_series(1, "quiet.exe", 100, [1.0] * 10)
        report = analyse(samples, idle_seconds=300)
        self.assertEqual(report.warm_up_snapshots, 5)
        self.assertAlmostEqual(report.avg_idle, 100 * MIB)

    def test_busy_program_never_counts(self):
        # CPU time grows every minute, so it is never idle.
        samples = make_series(2, "busy.exe", 200, [float(i) for i in range(10)])
        samples += make_series(1, "quiet.exe", 100, [1.0] * 10)
        report = analyse(samples, idle_seconds=300)
        self.assertAlmostEqual(report.avg_idle, 100 * MIB)
        self.assertAlmostEqual(report.avg_total, 300 * MIB)
        self.assertEqual(report.top_programs[0][0], "quiet.exe")

    def test_work_resets_the_idle_clock(self):
        # Still for 4 minutes, a burst of work, then still again.
        samples = make_series(1, "x.exe", 50, [1, 1, 1, 1, 1, 5, 5, 5, 5, 5, 5, 5])
        report = analyse(samples, idle_seconds=300)
        # Idle again only at minute 10 and 11 (five minutes after the burst at minute 5).
        self.assertAlmostEqual(report.peak_idle, 50 * MIB)
        idle_times = [t for t, _, idle in report.timeline if idle > 0]
        self.assertEqual(idle_times, [10 * 60, 11 * 60])

    def test_recording_gap_resets_the_clock(self):
        # A 30-minute hole in the data: we cannot claim it stayed idle across it.
        samples = make_series(1, "x.exe", 50, [1.0] * 6)
        samples += make_series(1, "x.exe", 50, [1.0] * 6, start=60 * 40)
        report = analyse(samples, idle_seconds=300)
        idle_times = [t for t, _, idle in report.timeline if idle > 0]
        self.assertNotIn(60 * 40, idle_times)   # first snapshot after the hole
        self.assertIn(60 * 40 + 300, idle_times)

    def test_too_little_data_gives_a_friendly_error(self):
        with self.assertRaises(ValueError):
            analyse(make_series(1, "x.exe", 10, [1.0] * 3), idle_seconds=300)

    def test_format_bytes(self):
        self.assertEqual(format_bytes(1536 * MIB), "1.5 GiB")
        self.assertEqual(format_bytes(10), "10 B")


class SnapshotTests(unittest.TestCase):
    def test_snapshot_includes_this_program(self):
        rows = take_snapshot()
        self.assertIn(os.getpid(), [row[1] for row in rows])
        self.assertTrue(all(row[4] > 0 for row in rows))


if __name__ == "__main__":
    unittest.main()
