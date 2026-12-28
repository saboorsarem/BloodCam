# BloodCam benchmarks

Reproducible recording benchmarks for `bloodcam.exe`. Every number in the README table comes
from a run of `scripts/benchmark.ps1` on the machine described below; nothing is estimated.

## Machine and toolchain

| | |
|---|---|
| CPU | 12th Gen Intel(R) Core(TM) i5-12450H — 8 cores, 12 logical processors |
| RAM | 15.7 GB |
| OS | Microsoft Windows 11 Pro for Workstations, 10.0.26200 |
| Display | 1920×1200 laptop panel (one monitor) |
| Toolchain | Blood 0.0.25 (`BLOOD_TOOLCHAIN=0.0.25`) |
| Binary | `bloodcam.exe` v0.1.1 (`BloodCam 0.1.1`), SHA-256 `0093f7f0452ea38c429f9cccda21b9d768dc211d5ddfd3f3fc7b42447bcc2d85`. v0.1.2 changes only the window title, the application icon and the docs, so the numbers apply to it as well. |
| Encoder | pure-Blood MJPEG 4:2:0 (`image.jpeg_encode_420`), AVI container |
| Capture path | GDI `BitBlt` fallback on this machine: Desktop Duplication returned blank frames in its session (see `GAP_ANALYSIS.md` §5), so each frame also goes through a CPU copy |

## Method

```powershell
python scripts/windows_toolchain.py build -o bloodcam.exe
powershell -File scripts/benchmark.ps1 -Seconds 10 -Fps 30 -Size 1280x720 -Bitrate 6000k
python scripts/bench_chart.py
```

`scripts/benchmark.ps1`:

1. Runs `bloodcam.exe record --out <temp>.avi --fps N --bitrate X --size WxH --duration 10 --quiet`
   as a child process.
2. Samples `WorkingSet64` and `TotalProcessorTime` of that process every 200 ms while it runs.
3. Reads the frame count, byte count and recorded time that the recorder prints when it
   finishes, and the size of the produced AVI.
4. Writes `result-<date>-<size>-<fps>fps.json` with the host, the tool versions, the command,
   every measured value, and appends one row to [`results.md`](results.md).

Definitions:

- **Effective fps** = captured frames / recorded time. When it is below the target, the
  machine could not encode every tick; the capture loop keeps the timeline by repeating the
  last frame, so a 10-second request still produces a 10-second clip.
- **Avg CPU** = process CPU time / wall time. *One core* means the sum over all logical
  processors (100 % = one core fully busy); *machine* divides that by the 12 logical
  processors.
- **Peak RAM** = peak `WorkingSet64` of the process during the run.
- **Output / Bitrate** = AVI size and the same expressed per second of recorded time.

## Results

| Date (UTC) | Size | Target fps | Duration | Frames | Effective fps | Output | Bitrate | Avg CPU | Peak RAM |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 2026-12-28 | 1280×720 | 30 | 10 s | 300 | 29.9 | 28.79 MB | 24.1 Mbps | 35.4 % of one core (2.9 % of the machine) | 91.3 MB |
| 2026-12-28 | 1280×720 | 60 | 10 s | 600 | 34.5 | 58.38 MB | 28.1 Mbps | 40.9 % of one core (3.4 %) | 128.2 MB |
| 2026-12-28 | 1920×1200 | 30 | 10 s | 300 | 19.6 | 63.02 MB | 34.5 Mbps | 55.2 % of one core (4.6 %) | 139.7 MB |
| 2026-12-28 | 1920×1200 | 60 | 10 s | 600 | 20.1 | 157.53 MB | 44.4 Mbps | 52.0 % of one core (4.3 %) | 331.2 MB |

<img src="chart.svg" width="820" alt="BloodCam benchmark chart">

Raw runs: [`result-2026-12-28-1280x720-30fps.json`](result-2026-12-28-1280x720-30fps.json),
[`result-2026-12-28-1280x720-60fps.json`](result-2026-12-28-1280x720-60fps.json),
[`result-2026-12-28-1920x1200-30fps.json`](result-2026-12-28-1920x1200-30fps.json),
[`result-2026-12-28-1920x1200-60fps.json`](result-2026-12-28-1920x1200-60fps.json).
The same rows, machine-readable, are in [`results.md`](results.md).

### What the numbers say

- 1280×720 @ 30 fps is real time: 29.9 effective fps, 91 MB of RAM, 35 % of one logical core.
- The pure-Blood JPEG encoder is the bottleneck above ~720p: at 1920×1200 the loop captures
  about 20 frames per second whether the target is 30 or 60.
- RAM tracks the size of the clip held before the AVI is written: 1920×1200 @ 60 fps for 10 s
  peaks at 331 MB.

## OBS Studio row

OBS Studio is **not installed** on this machine, so no OBS numbers are reported. Any OBS
figure you see elsewhere for size, RAM or CPU is not from this repository. The feature
comparison is in [`docs/demo/comparison.md`](../demo/comparison.md).

## Caveats

- These runs used the GDI fallback capture path; a session where Desktop Duplication produces
  real frames skips the CPU copy and should use less CPU.
- Single machine, single run per configuration, laptop power profile as configured. Numbers
  will differ on other hardware.
- Output size is MJPEG: it grows with bitrate and with frame content. The bitrate column is
  the achieved bitrate of the produced file, not a configured target.
