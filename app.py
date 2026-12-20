# @Author: Ibrahim Bashir
# @Date: 20 December 2026
# @Version: 1.0.0
# Idle Memory Probe: a small window to record memory use and report on idle programs.

import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from analysis import analyse, format_bytes, load_samples
from sampler import Recorder

# The data lives in the user's home folder, found with Path.home(), so no
# personal path is written into the code.
DATA_FILE = Path.home() / ".idle-memory-probe" / "samples.csv"


def resource_path(relative):
    # Find a bundled file, both when run as a script and as a PyInstaller .exe.
    base = getattr(sys, "_MEIPASS", Path(__file__).parent)
    return Path(base) / relative


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Idle Memory Probe")
        self.root.geometry("820x740")
        self.root.minsize(700, 700)
        try:
            self.root.iconbitmap(default=str(resource_path("assets/idle-memory-probe.ico")))
        except tk.TclError:
            pass  # no icon file found: the window still works

        self.recorder = Recorder(DATA_FILE)
        self.interval = tk.IntVar(value=60)   # seconds between snapshots
        self.idle_minutes = tk.IntVar(value=5)
        self.status = tk.StringVar(value="Not recording.")

        self._style()
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._refresh_status()

    # ---------- look and feel ----------
    def _style(self):
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure(".", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Hint.TLabel", foreground="#555555")

    def _build(self):
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill="both", expand=True)

        ttk.Label(outer, text="Idle Memory Probe", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, style="Hint.TLabel", wraplength=760, text=(
            "Records the memory of every program once per interval, then adds up the memory of "
            "programs whose CPU time has not changed for the idle time. This is a rough upper "
            "bound on what an idle rule could target, not what restarts would cost."
        )).pack(anchor="w", pady=(2, 12))

        # Settings row.
        settings = ttk.Frame(outer)
        settings.pack(fill="x")
        ttk.Label(settings, text="Snapshot every (seconds):").pack(side="left")
        ttk.Spinbox(settings, from_=5, to=600, width=5, textvariable=self.interval).pack(side="left", padx=(6, 18))
        ttk.Label(settings, text="Idle after (minutes):").pack(side="left")
        ttk.Spinbox(settings, from_=1, to=60, width=4, textvariable=self.idle_minutes).pack(side="left", padx=6)

        # Buttons row.
        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=12)
        self.start_button = ttk.Button(buttons, text="Start recording", command=self._start)
        self.start_button.pack(side="left")
        self.stop_button = ttk.Button(buttons, text="Stop recording", command=self._stop, state="disabled")
        self.stop_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="Show report", command=self._report).pack(side="left")
        ttk.Button(buttons, text="Delete recorded data", command=self._delete).pack(side="right")

        ttk.Label(outer, textvariable=self.status).pack(anchor="w")

        # Summary text.
        self.summary = tk.Text(outer, height=6, wrap="word", relief="flat", background="#f3f3f3",
                               font=("Segoe UI", 10), padx=10, pady=8, state="disabled")
        self.summary.pack(fill="x", pady=(10, 8))

        # Chart: grey = all programs, blue = idle programs.
        self.chart = tk.Canvas(outer, height=130, background="white", highlightthickness=1,
                               highlightbackground="#cccccc")
        self.chart.pack(fill="x")

        # Table of the programs holding the most idle memory.
        columns = ("program", "memory")
        self.table = ttk.Treeview(outer, columns=columns, show="headings", height=8)
        self.table.heading("program", text="Program (average idle memory)")
        self.table.heading("memory", text="Memory")
        self.table.column("program", width=520)
        self.table.column("memory", width=140, anchor="e")
        self.table.pack(fill="both", expand=True, pady=(10, 0))

    # ---------- actions ----------
    def _start(self):
        try:
            seconds = int(self.interval.get())
        except (tk.TclError, ValueError):
            messagebox.showwarning("Idle Memory Probe", "Please type a whole number of seconds.")
            return
        self.recorder.interval_seconds = max(5, seconds)
        self.recorder.start()
        self.start_button.config(state="disabled")
        self.stop_button.config(state="normal")

    def _stop(self):
        self.recorder.stop()
        self.start_button.config(state="normal")
        self.stop_button.config(state="disabled")

    def _report(self):
        try:
            idle_seconds = int(self.idle_minutes.get()) * 60
            samples, skipped = load_samples(DATA_FILE)
            report = analyse(samples, idle_seconds)
        except (FileNotFoundError, ValueError, tk.TclError) as problem:
            messagebox.showinfo("Idle Memory Probe", str(problem))
            return
        self._show(report, skipped, idle_seconds // 60)

    def _delete(self):
        if not DATA_FILE.exists():
            messagebox.showinfo("Idle Memory Probe", "There is no recorded data to delete.")
            return
        if self.recorder.running:
            messagebox.showinfo("Idle Memory Probe", "Stop recording first.")
            return
        if messagebox.askyesno("Idle Memory Probe", "Delete all recorded data? This cannot be undone."):
            DATA_FILE.unlink()

    def _close(self):
        self.recorder.stop()
        self.root.destroy()

    # ---------- showing results ----------
    def _refresh_status(self):
        if self.recorder.last_error:
            self.status.set(self.recorder.last_error)
        elif self.recorder.running:
            self.status.set(f"Recording: {self.recorder.snapshots} snapshots saved this run.")
        else:
            self.status.set("Not recording.")
        self.root.after(1000, self._refresh_status)   # look again in one second

    def _show(self, report, skipped, idle_minutes):
        lines = [
            f"Recorded {report.hours:.1f} hours. Averages use {report.snapshots} snapshots; "
            f"the first {report.warm_up_snapshots} are skipped while the {idle_minutes}-minute idle clock warms up.",
            f"Average memory held by all programs: {format_bytes(report.avg_total)}",
            f"Average memory held by idle programs: {format_bytes(report.avg_idle)} "
            f"({report.idle_share:.0%} of the total)",
            f"Largest idle total at one moment: {format_bytes(report.peak_idle)}",
            "Memory is counted per program, so memory shared between programs is counted more than once.",
        ]
        if skipped:
            lines.append(f"{skipped} damaged lines in the data file were ignored.")
        self.summary.config(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", "\n".join(lines))
        self.summary.config(state="disabled")

        self.table.delete(*self.table.get_children())
        for name, size in report.top_programs[:15]:
            self.table.insert("", "end", values=(name, format_bytes(size)))
        self._draw_chart(report.timeline)

    def _draw_chart(self, timeline):
        self.chart.delete("all")
        width = self.chart.winfo_width()
        height = self.chart.winfo_height()
        if len(timeline) < 2:
            return
        # Keep at most about 400 points so the chart stays quick to draw.
        step = max(1, len(timeline) // 400)
        points = timeline[::step]
        top = max(total for _, total, _ in points) or 1
        left, bottom, pad = 60, height - 18, 8

        def x(i):
            return left + (width - left - pad) * i / (len(points) - 1)

        def y(value):
            return bottom - (bottom - pad) * value / top

        for colour, index in (("#9a9a9a", 1), ("#1f6fd0", 2)):
            coords = []
            for i, point in enumerate(points):
                coords += [x(i), y(point[index])]
            self.chart.create_line(*coords, fill=colour, width=2)
        self.chart.create_text(left - 6, pad, text=format_bytes(top), anchor="e", font=("Segoe UI", 8))
        self.chart.create_text(left - 6, bottom, text="0", anchor="e", font=("Segoe UI", 8))
        self.chart.create_text(left, height - 2, text="grey = all programs, blue = idle programs",
                               anchor="sw", font=("Segoe UI", 8), fill="#555555")

    def run(self):
        self.root.mainloop()


def make_text_sharp():
    # Ask Windows not to blur the window on high-resolution screens.
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass  # not Windows, or an old version: nothing to do


if __name__ == "__main__":
    make_text_sharp()
    App().run()
