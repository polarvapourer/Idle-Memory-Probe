# Idle-Memory-Probe

A small Windows desktop tool that records how much memory each running program holds, then adds up the memory of programs whose CPU time has not changed for a chosen idle time (five minutes by default).

It is a rough, back-of-the-envelope version of the counting step in (Zheng et al., 2026), who studied memory held by idle AI coding sessions. The result is an upper bound on what an idle rule could target. It says nothing about what restarting a program would cost.

## What it does

- Takes a snapshot of every readable program once per interval (default 60 seconds) and appends it to a CSV file in your home folder.
- Reports average and peak idle memory, the share of total memory that is idle, a chart over time, and the programs holding the most idle memory.
- Everything stays on your machine. There is no network code.

## Limits

- Memory is measured as resident set size (RSS) per program. Memory shared between programs is counted more than once.
- "Idle" means only that CPU time did not change. A program can be waiting on the disk or network and still be doing useful work.
- Gaps in recording (for example while the laptop sleeps) reset the idle clock, so the figure leans low.
- Some Windows system programs refuse to share details and are skipped.
- This is not a replication of the paper, and it does not measure restart cost or how often you would meet a restarted program.

## Setup

Requires Python 3.15 on Windows.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No secrets or `.env` file are needed.

## Run

```powershell
python app.py
```

Press Start recording, leave it running for a day, then press Show report.

Recorded data is stored in `.idle-memory-probe\samples.csv` inside your home folder. Program names in that file can reveal what you use, so keep it private. The Delete recorded data button removes it.

## Test

```powershell
python -m unittest -v
```

## Download

A Windows build, `Idle_Memory_Probe.exe`, is attached to each release. It is not code-signed, so Windows SmartScreen may warn on first run. Check the SHA256 value in the release notes with `Get-FileHash Idle_Memory_Probe.exe`.

[Download Idle_Memory_Probe.exe](https://github.com/polarvapourer/Idle-Memory-Probe/releases/download/v1.0.0/Idle_Memory_Probe.exe) · [Latest release](https://github.com/polarvapourer/Idle-Memory-Probe/releases/latest)

To build it yourself:

```powershell
pip install -r requirements-dev.txt
python -m unittest
pyinstaller --onefile --windowed --name IdleMemoryProbe --icon assets/idle-memory-probe.ico --add-data "assets/idle-memory-probe.ico;assets" app.py
```

The file appears in `dist\`.

## References

Zheng, Q., Xiang, G., Guo, P., Hai, J., Han, K., Han, Z., Hu, K., Li, B., Li, J., Liu, Y., Shen, W., Wang, X., Zhang, C., Zhang, X. and Rui, Z. (2026). Agent concurrency beyond paging: Lifecycle-level memory management for fleets of claude code sessions. arXiv. Available at: https://arxiv.org/abs/2612.27996v1 .

## License

MIT. See the [LICENSE](https://github.com/polarvapourer/Idle-Memory-Probe/blob/main/LICENSE).