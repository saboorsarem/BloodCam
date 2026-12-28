<div align="center">

<img src="docs/assets/icon.svg" width="104" height="104" alt="BloodCam icon">

# BloodCam

**Native Windows screen recorder in pure Blood — Desktop Duplication (D3D12) + WASAPI audio. No Electron, no Chromium, no OBS code.**

[![CI](https://github.com/saboorsarem/BloodCam/actions/workflows/windows.yml/badge.svg?branch=main)](https://github.com/saboorsarem/BloodCam/actions/workflows/windows.yml)
[![Release](docs/assets/badges/release.svg)](https://github.com/saboorsarem/BloodCam/releases/latest)
[![Downloads](docs/assets/badges/downloads.svg)](https://github.com/saboorsarem/BloodCam/releases)
[![License: MIT](docs/assets/badges/license.svg)](LICENSE)
[![Blood 0.0.25](docs/assets/badges/blood.svg)](https://github.com/anomalyco/blood)
[![Platform: Windows x64](docs/assets/badges/platform.svg)](#requirements)

<img src="docs/screenshots/window-mode.png" width="560" alt="BloodCam in window mode with the visible-window picker">

</div>

BloodCam records the screen or a single window on Windows and writes a file every player and
`ffprobe` can read back. The capture and encoding work is written in the
[Blood](https://github.com/anomalyco/blood) language; the small amount of Win32/DXGI/DWM that
Blood cannot express (COM calls on a `ID3D11Device` and `IDXGIOutputDuplication`) lives in one
C shim compiled into the same executable. Output is MJPEG inside a RIFF AVI with a full `idx1`
index.

**Honest print:** BloodCam v0.1.2 records **video only** (WASAPI loopback is blocked in the
current Blood toolchain — see [GAP_ANALYSIS.md](GAP_ANALYSIS.md)) and writes **AVI**, not MP4.
Windows Graphics Capture is blocked too, so window capture is a monitor crop of the window's
visible frame. Everything else on this page is implemented and measured.

## Why BloodCam

- **Native by construction** — Win32 + Direct3D 11/DXGI capture, DirectWrite UI through Blood's
  `ui` package, no browser engine, no runtime to install.
- **Small** — one `bloodcam.exe`, 2.0 MB, with the CRT, the C shim and the Blood runtime inside.
- **Low RAM** — 91 MB peak while recording 1280×720 @ 30 fps for 10 s (see [Performance](#performance)).
- **Pure Blood application logic** — capture loop, JPEG encode, AVI writer, CLI, settings and
  the GUI are `.blood` sources in [`src/`](src); the build links only what Windows ships.
- **MIT** — no OBS code, assets or branding; no Electron, no Chromium.

## Requirements

- Windows 10 or 11, x64.
- A display adapter that supports DXGI Desktop Duplication (any modern GPU). When duplication
  returns blank frames (RDP sessions, some virtual displays) BloodCam switches to a GDI `BitBlt`
  capture of the same rectangle for the rest of the session.
- Building from source: [Blood](https://github.com/anomalyco/blood) 0.0.25 and Python 3.

## Quick start

**Download** the latest release from [Releases](https://github.com/saboorsarem/BloodCam/releases/latest):

| Asset | What it is |
|---|---|
| `bloodcam-windows-x86_64.zip` | Portable build: `bloodcam.exe`, README, LICENSE, CHANGELOG, `GAP_ANALYSIS.md`, a 5-second sample |
| `bloodcam-v0.1.2.exe` | The same executable on its own |
| `SHA256SUMS.txt` | SHA-256 of both downloads |

Verify before running:

```powershell
certutil -hashfile bloodcam-windows-x86_64.zip SHA256
# compare against SHA256SUMS.txt, then
Expand-Archive bloodcam-windows-x86_64.zip -DestinationPath bloodcam
.\bloodcam\bloodcam-windows-x86_64\bloodcam.exe --version
```

Run `bloodcam.exe` with no arguments for the window, or drive it from a terminal:

```console
> bloodcam list-sources
Monitors (1):
  [0] 1920x1200 at 0,0
Windows (7):
  [0] 1920x1199 at 0,1  BloodBarInput
  ...

> bloodcam record --out clip.avi --fps 30 --bitrate 6000k --duration 10
wrote clip.avi (300 frames, 28800000 bytes, 10041 ms)

> bloodcam record --source window --window-title "Notepad" --out notepad.avi --duration 5
wrote notepad.avi (150 frames, 12800000 bytes, 5012 ms)

> bloodcam --version
BloodCam 0.1.2
> bloodcam --help
```

### CLI reference

| Command / option | Meaning |
|---|---|
| `bloodcam record [options]` | Record until `--duration` elapses or Ctrl+C (flushes the index). |
| `bloodcam list-sources` | Enumerate monitors and visible top-level windows. |
| `bloodcam gui` / no arguments | Open the window. |
| `bloodcam --version` / `--help` | Print the version / usage. |
| `--out <file>` | Output file (`.avi` in v0.1; other extensions are refused with a clear error). |
| `--source screen\|window` | Capture source (default `screen`). |
| `--window-title <text>` | Window title, or part of it (case-insensitive). |
| `--fps <n>` | 1–120 (default `30`). |
| `--bitrate <n>k` | 500k–50000k (default `6000k`); mapped to MJPEG quality. |
| `--duration <seconds>` | Stop after this long; omit to record until Ctrl+C. |
| `--size <w>x<h>` | Capture size, a centred crop of the monitor (default `1280x720`). |
| `--monitor <n>` | Monitor index from `list-sources` (default `0`). |
| `--quiet` | No per-second progress lines. |

Exit codes: `0` success, `1` capture/encode/IO failure, `2` usage error.

## Screenshots

<img src="docs/screenshots/screen-mode.png" width="820" alt="BloodCam in screen mode: source, frame rate, bitrate and the Record button">

<img src="docs/screenshots/window-mode.png" width="820" alt="BloodCam in window mode: the visible-window picker with a window selected">

<img src="docs/screenshots/settings.png" width="560" alt="BloodCam settings.json">

## Demo videos

Both clips were recorded by `bloodcam.exe` itself while its own window was being driven —
`scripts/make-demo.ps1` reproduces them (see [docs/demo/](docs/demo)).

| Clip | What it shows |
|---|---|
| [**screen-mode.mp4**](docs/demo/screen-mode.mp4) (14 s) | Screen source selected, Record pressed, live timer and frame counter, Stop, saved file. |
| [**window-mode.mp4**](docs/demo/window-mode.mp4) (14 s) | Source switched to Window, the visible-window picker, a window selected, recording that window, Stop, saved file. |

### Intro

[**bloodcam-intro.mp4**](docs/demo/bloodcam-intro.mp4) — the 9.5 s BloodCam title sequence
(1920×1080, 30 fps, H.264 + AAC): a blood drop falls, lands with a shockwave, the logo rises and
the title sweeps in. `scripts/make_intro.py` regenerates it: `scripts/intro/intro.html` is a
deterministic stage captured frame by frame with headless Chrome, and the soundtrack is
synthesized from scratch with numpy — no stock footage and no licensed music.

### How BloodCam compares with OBS Studio

Feature and footprint comparison only; no OBS code, logo or assets are used or copied.
[Full comparison and sources](docs/demo/comparison.md).

| | BloodCam 0.1.2 | OBS Studio |
|---|---|---|
| Scope | Screen and window recorder | Full production suite (scenes, sources, filters, transitions, streaming, recording, plugins) |
| Platform | Windows x64 | Windows, macOS, Linux |
| Implementation | Blood + one C shim, Win32 + D3D11/DXGI | C/C++ with Qt, libobs, FFmpeg |
| Licence | MIT | GPL-2.0 |
| Install size | 2.0 MB single executable | Installed OBS Studio is far larger (not measured here) |
| Output | MJPEG in AVI | H.264/HEVC/AV1 + AAC in MP4/MKV/FLV, plus RTMP/SRT/WHIP streaming |
| Audio | None in v0.1.2 (WASAPI loopback blocked) | WASAPI loopback, mic, filters, mixer |
| Pluggable / scripting | No | Yes |
| Footprint, measured on the [benchmark machine](#performance) | 91–331 MB peak RAM, 35–55 % of one logical core | Not measured here (OBS Studio is not installed on that machine) |

## Features

- **Screen capture** — DXGI Desktop Duplication of the chosen monitor, cropped to `--size`;
  automatic GDI `BitBlt` fallback when duplication returns blank frames.
- **Window capture** — picker list of visible top-level windows, a title search field, and a
  crop of the window's visible frame (`DwmGetWindowAttribute` / `DWMWA_EXTENDED_FRAME_BOUNDS`,
  `GetWindowRect` fallback, clamped to the monitor). A window that is closed or minimised
  stops the recording with a clear message and keeps the frames already captured.
- **Audio** — **not in v0.1.2.** WASAPI loopback is BLOCKED (no COM bindings in Blood 0.0.25);
  the design for it is in [GAP_ANALYSIS.md](GAP_ANALYSIS.md) §1. There is no silent audio
  track, so a recorded file never pretends to have sound.
- **Output** — MJPEG (baseline 4:2:0, quality from the bitrate) in a RIFF AVI with `avih`,
  `strh`, `strf`, `movi` and `idx1`. Constant frame rate: a still desktop repeats the last
  frame instead of dropping it.
- **Settings** — saved to `%APPDATA%\BloodCam\settings.json` (source, fps, bitrate, size,
  monitor, window title, output folder) and reloaded at startup.
- **CLI and GUI** — the same recorder: `bloodcam record` from a terminal, or the window with
  Record/Stop, Pause/Resume, source and fps and bitrate selectors, a live timer and frame
  counter, the output path and *Open folder*.
- **Graceful stops** — Ctrl+C flushes the AVI index; switching source resets the counters; a
  closed or minimised window ends the recording with a message.

### How capture works

| Stage | Implementation |
|---|---|
| Frame source (screen) | `IDXGIOutputDuplication::AcquireNextFrame` → staging texture → straight RGBA8 copy |
| Frame source (window) | Same duplication, cropped to the window's visible frame (`DWMWA_EXTENDED_FRAME_BOUNDS`) |
| Blank-frame fallback | `BitBlt` of the same rectangle through a DIB section when the duplication yields an all-zero RGB plane |
| Encoder | Pure Blood: `image.jpeg_encode_420(img, quality)` from `pkg/image` |
| Container | Pure Blood: `src/avi.blood` writes RIFF/AVI with `movi` chunks and an `idx1` index |
| Library | One C file, `src/capture_win.c`, compiled into the executable through the package FFI block |
| UI | Blood `ui.app` window (DirectWrite + D3D12 through `pkg/ui`) |
| Audio | None (WASAPI loopback BLOCKED — see GAP_ANALYSIS §1) |

## Performance

Measured with [`scripts/benchmark.ps1`](scripts/benchmark.ps1) on this machine:
**12th Gen Intel Core i5-12450H** (8 cores / 12 threads), 15.7 GB RAM,
**Windows 11 Pro for Workstations 10.0.26200**, Blood 0.0.25, `bloodcam.exe` SHA-256
`0093f7f0…bcc2d85`. Each run records a 10-second clip through the CLI and samples the
`bloodcam.exe` process every 200 ms.

| Size | Target fps | Duration | Frames | Effective fps | Output | Bitrate | Avg CPU | Peak RAM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1280×720 | 30 | 10 s | 300 | 29.9 | 28.79 MB | 24.1 Mbps | 35.4 % of one core (2.9 % of the machine) | 91.3 MB |
| 1280×720 | 60 | 10 s | 600 | 34.5 | 58.38 MB | 28.1 Mbps | 40.9 % of one core (3.4 %) | 128.2 MB |
| 1920×1200 | 30 | 10 s | 300 | 19.6 | 63.02 MB | 34.5 Mbps | 55.2 % of one core (4.6 %) | 139.7 MB |
| 1920×1200 | 60 | 10 s | 600 | 20.1 | 157.53 MB | 44.4 Mbps | 52.0 % of one core (4.3 %) | 331.2 MB |

<img src="docs/bench/chart.svg" width="820" alt="BloodCam benchmark chart">

**How to read it.** 1280×720 @ 30 fps is real time (29.9 effective fps). At 1920×1200 the
pure-Blood MJPEG encoder becomes the limit: the capture keeps its frame pacing, the encoder
reaches ~20 fps, and the clip still lasts the requested 10 seconds because a lagging tick
repeats the last frame. Every number above is measured, none is estimated; the raw runs are in
[`docs/bench/`](docs/bench), one JSON per configuration.

Reproduce it:

```powershell
python scripts/windows_toolchain.py build -o bloodcam.exe
powershell -File scripts/benchmark.ps1 -Seconds 10 -Fps 30 -Size 1280x720 -Bitrate 6000k
python scripts/bench_chart.py
```

The method, the machine and the exact command are written into every result file; the table
in [docs/bench/README.md](docs/bench/README.md) explains the sampling. On a session where
Desktop Duplication returns blank frames (as on this laptop) the GDI fallback does the
capture, so these numbers include a CPU copy of each frame; the duplication path is faster.

## Known limitations and BLOCKED items

Everything here is documented with a design in [GAP_ANALYSIS.md](GAP_ANALYSIS.md).

- **No audio (BLOCKED).** WASAPI loopback needs COM interfaces the Blood 0.0.25 bindings do
  not expose; the shim design for v0.2 is written up, nothing is faked.
- **AVI, not MP4 (BLOCKED).** H.264 + AAC in MP4 needs FFmpeg FFI (dev libraries, dozens of
  symbols, DLLs to ship). The fallback — pure-Blood MJPEG in AVI — is what ships and is what
  `ffprobe` verifies.
- **Windows Graphics Capture (BLOCKED).** No WinRT activation in the toolchain and no vtable
  FFI, so window capture is a monitor crop of the window's visible frame. Whatever covers that
  rectangle is recorded with it, and a window that moves or resizes keeps the crop chosen at
  the start (the recording stops with a message if the window closes or minimises).
- **No live preview in the GUI (BLOCKED).** `ui.Window.upload_image` is unreachable from
  `ui.app.run` in Blood 0.0.25, so the window shows a timer and frame count instead of a
  thumbnail.
- **No GPU scaling.** Capture size is a crop, not a resize.
- **No scenes, sources, filters, transitions, hotkeys, tray icon, streaming or plugins** —
  BloodCam is a recorder, not an OBS replacement.

## Roadmap

- **v0.2** — WASAPI loopback through the C shim, PCM audio stream (`01wb`) in the AVI writer.
- **v0.3** — Windows Graphics Capture for true window capture, GPU scaling of the desktop
  texture.
- **v0.4** — FFmpeg FFI behind a feature switch: H.264 + AAC in MP4, AVI kept as fallback.
- Later — hotkeys, tray icon, region selection, preview thumbnail once the UI bindings allow it.

## Build from source

```bash
export BLOOD_TOOLCHAIN=0.0.25
blood check
blood lint src/
blood test --engine vm --all-reaching     # 21 VM tests
python scripts/windows_toolchain.py build -o bloodcam.exe
./bloodcam.exe --version
```

`scripts/windows_toolchain.py` drives the native build: it points clang at the repo's
`build-support/win` CRT/import libraries, compiles `src/capture_win.c` through the package FFI
block, and verifies TLS bounds on the linked executable.

### Project layout

| Path | What it is |
|---|---|
| `src/main.blood` | Entry point: CLI dispatch and the GUI launch |
| `src/config.blood` | Pure logic: CLI parsing, settings JSON, naming, bitrate math, exit codes |
| `src/avi.blood` | Pure-Blood RIFF AVI writer (MJPEG stream + `idx1`) |
| `src/capture.blood` | `extern service CaptureHost` over the C shim, monitor/window enumeration |
| `src/capture_win.c` | DXGI Desktop Duplication + GDI fallback, window enumeration, title probe |
| `src/recorder.blood` | Recording loop: pacing, frame encode, file write |
| `src/gui.blood` | `ui.app` window, window picker, settings persistence |
| `src/*_tests.blood` | VM tests for every pure module |
| `docs/demo/` | Demo clips and the OBS comparison |
| `docs/bench/` | Benchmark method, raw result JSON and the chart |
| `scripts/` | Toolchain driver, benchmark, demo recorder, badge and chart generators |

## Contributing

Issues and pull requests are welcome. Keep the rules the project is built on: pure Blood plus
Win32/D3D11/DXGI, no Electron/Chromium, no AI features, no OBS code or branding, MIT licence,
and `blood check` / `blood lint src/` / `blood test --engine vm --all-reaching` green before
you open a pull request.

## License

[MIT](LICENSE).

## Credits

- [Blood](https://github.com/anomalyco/blood) — the language and its `ui`, `image` and `std`
  packages; BloodCam pins `0.0.25`.
- [OBS Studio](https://github.com/obsproject/obs-studio) is the reference point for what a
  screen recorder does; no OBS code, assets or branding are used here.
- Built by [saboorsarem](https://github.com/saboorsarem), the author of
  [Blood Office](https://github.com/saboorsarem/Blood-Office).
