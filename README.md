# BloodCam

A minimal, native Windows screen recorder written in **pure Blood** — Win32 + Direct3D 11/DXGI
capture, a pure-Blood JPEG encoder, and a RIFF AVI writer that ffprobe and every standard
player understand. No Electron, no web view, no bundled services: one `bloodcam.exe`.

BloodCam is the screen-recording core that a desktop recorder needs, built the way
[Blood Office](https://github.com/saboorsarem/Blood-Office) is built: everything that can be
written in Blood is written in Blood, and the little that cannot (DXGI/D3D11 COM calls) lives
in a small C shim compiled into the same executable.

MIT licensed. Not affiliated with OBS Studio; no OBS code, assets or branding are used.

## Requirements

- Windows 10 or 11, x64.
- A display adapter that supports DXGI Desktop Duplication (any modern GPU). When the
  duplication path hands back a blank frame (RDP sessions, some virtual displays), BloodCam
  switches to a GDI `BitBlt` capture path automatically for that session.
- Building from source: [Blood](https://github.com/anomalyco/blood) 0.0.25 and Python 3.

## Quick start (CLI)

```console
> bloodcam list-sources
Monitors (1):
  [0] 1920x1200 at 0,0
Windows (7):
  [0] 1920x1199 at 0,1  BloodBarInput
  ...

> bloodcam record --out clip.avi --fps 30 --bitrate 6000k --duration 10
wrote clip.avi (300 frames, 41200000 bytes, 10041 ms)

> bloodcam record --source window --window-title "Notepad" --out notepad.avi --duration 5
wrote notepad.avi (150 frames, 12800000 bytes, 5012 ms)

> bloodcam --version
BloodCam 0.1.1
> bloodcam --help
```

`record` options:

| Option | Meaning |
|---|---|
| `--out <file>` | Output file. v0.1 writes `.avi`; other extensions are refused with a clear error. |
| `--source screen\|window` | Capture source (default `screen`). |
| `--window-title <text>` | Window title or part of it, for `--source window`. |
| `--fps <n>` | Frames per second, 1–120 (default `30`). |
| `--bitrate <n>k` | Target bitrate, 500k–50000k (default `6000k`); maps to MJPEG quality. |
| `--duration <seconds>` | Stop after this long. Omit to record until Ctrl+C. |
| `--size <w>x<h>` | Capture size, a centred crop of the monitor (default `1280x720`). |
| `--monitor <n>` | Monitor index from `list-sources` (default `0`). |
| `--quiet` | No per-second progress lines. |

Exit codes: `0` success, `1` capture/encode/IO failure, `2` usage error. Ctrl+C flushes the
AVI index before exiting, so an interrupted recording stays playable.

## Quick start (GUI)

Run `bloodcam` with no arguments (or `bloodcam gui`):

- **Record / Stop**, **Pause / Resume**
- Source: **Screen** or **Window**
- Frame rate: **30** or **60**
- Bitrate: **4000 / 6000 / 8000 kbps**
- Live timer and frame counter, the output path, and **Open folder**
- Settings persist to `%APPDATA%\BloodCam\settings.json`; recordings land in
  `%USERPROFILE%\Videos\bloodcam-<UTC stamp>.avi`

### Window mode

Pick **Window** in the source selector. BloodCam lists every visible top-level window that
has a title (hidden, owned and minimized windows are skipped) in a scrollable list; click one
to select it, or type part of a title into the field to match the first window whose title
contains it (case-insensitive). The selected title is shown above the controls and in the
status line. Record refuses to start with an empty selection ("select a window or type a
title"), and the recording stops with a clear message — saving the frames captured so far —
if the window is closed or minimized while recording. Switching the source resets the frame
counter, timer and file path so a new session never inherits the previous one.

## How capture works

| Source | Mechanism |
|---|---|
| Screen | DXGI Desktop Duplication of the chosen monitor, cropped to `--size` around its centre |
| Window | The window's visible frame (`DwmGetWindowAttribute` `DWMWA_EXTENDED_FRAME_BOUNDS`, falling back to `GetWindowRect`) turned into a rectangle crop of the monitor that holds it |

When the duplication path returns a blank frame (RDP sessions, some virtual displays),
BloodCam switches to a GDI `BitBlt` capture of the same rectangle for the rest of the session.
Windows Graphics Capture is not reachable from the Blood 0.0.25 bindings; see
[GAP_ANALYSIS.md](GAP_ANALYSIS.md) for the design note and the plan.

## Output format

v0.1 records **MJPEG in AVI**:

- Baseline JPEG, 4:2:0 chroma (`image.jpeg_encode_420`), quality derived from the bitrate.
- RIFF AVI with `avih`/`strh`/`strf`, an `idx1` index, and odd-length chunk padding.
- Constant frame rate: a still desktop repeats the last frame instead of dropping it.

```console
$ ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,r_frame_rate \
    -show_entries format=duration,size -of default=noprint_wrappers=1 sample/bloodcam-5s.avi
codec_name=mjpeg
width=1280
height=720
r_frame_rate=30/1
nb_frames=150
duration=5.000000
size=...
```

## Build from source

```bash
export BLOOD_TOOLCHAIN=0.0.25
blood check
blood lint src/
blood test --engine vm --all-reaching
python scripts/windows_toolchain.py build      # -> .blood-win/bloodcam.exe
./.blood-win/bloodcam.exe --version
```

`scripts/windows_toolchain.py` drives the native build: it points clang at the repo's
`build-support/win` CRT/import libraries, compiles `src/capture_win.c` through the package FFI
link block, and verifies TLS bounds on the linked executable.

## Project layout

| Path | What it is |
|---|---|
| `src/main.blood` | Entry point: CLI dispatch and the GUI launch |
| `src/config.blood` | Pure logic: CLI parsing, settings JSON, naming, bitrate math, exit codes |
| `src/avi.blood` | Pure-Blood RIFF AVI writer (MJPEG stream + idx1) |
| `src/capture.blood` | `extern service CaptureHost` over the C shim, monitor/window enumeration |
| `src/capture_win.c` | DXGI Desktop Duplication + GDI fallback, window enumeration, title probe |
| `src/recorder.blood` | Recording loop: pacing, frame encode, file write |
| `src/gui.blood` | `ui.app` window, settings persistence, folder opener |
| `src/*_tests.blood` | VM tests for every pure module |

## Known limitations

- **No audio.** WASAPI loopback is blocked in Blood 0.0.25 (no COM bindings); the design note
  for v0.2 is in [GAP_ANALYSIS.md](GAP_ANALYSIS.md).
- **MJPEG/AVI, not H.264/MP4.** FFmpeg FFI needs libav dev libraries and a large symbol
  table; the fallback (pure-Blood MJPEG in AVI) is what ships.
- **Window capture is a crop.** Windows Graphics Capture is unreachable from the current
  bindings, so a window is recorded as the crop of its screen rectangle; whatever covers
  that rectangle is recorded with it, and a window that moves or resizes keeps the crop
  chosen at the start of the recording (it stops with a message if the window is closed or
  minimized).
- **Fixed crop size, no scaling.** Capture size is a centred crop of the monitor.
- **No scenes, plugins, streaming, hotkeys or transitions** — this is a recorder, not an OBS
  replacement. See [GAP_ANALYSIS.md](GAP_ANALYSIS.md) for the full list.
