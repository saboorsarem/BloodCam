# Changelog

All notable changes to BloodCam are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-28

First public build of BloodCam: a native Windows screen recorder written in Blood.

### Added

- **Capture** — DXGI Desktop Duplication via a small C shim (`src/capture_win.c`) compiled
  into the executable with the package FFI block, plus a GDI `BitBlt` fallback for sessions
  where duplication returns blank frames. Monitors are enumerated with `bloodcam list-sources`
  and each top-level window is captured as a crop of its monitor.
- **Encoding** — pure-Blood MJPEG (baseline 4:2:0) via `pkg/image`, written into a RIFF AVI
  with a full `idx1` index so any player and `ffprobe` read the file back as
  `mjpeg / yuvj420p` at the requested frame rate.
- **Recorder** — frame-timer pacing at 30 or 60 fps, still-frame repeat so a static desktop
  keeps a constant frame rate, bitrate-to-quality mapping (4000/6000/8000 kbps), unique UTC
  file names and a clean flush on Ctrl+C.
- **CLI** — `bloodcam record`, `bloodcam list-sources`, `bloodcam --version`, `bloodcam --help`
  with usage errors printed on stderr-equivalent output and exit codes 0/1/2.
- **GUI** — a Blood `ui.app` window with a Record/Stop button, Pause/Resume, source selector
  (Screen/Window), frame-rate selector (30/60), bitrate selector (4000/6000/8000 kbps),
  live timer and frame counter, output path and *Open folder*, with JSON settings persisted to
  `%APPDATA%\BloodCam\settings.json`.
- **Tests** — 13 VM tests covering bitrate math, frame timers, file naming, JSON settings
  round-trips, CLI parsing/errors, exit codes, and the AVI container layout.
- **Docs** — README, CHANGELOG, and `GAP_ANALYSIS.md` with design notes for every feature that
  is blocked in the current toolchain (WASAPI loopback audio, Windows Graphics Capture,
  FFmpeg FFI).

### Known limitations

- No audio in v0.1 (WASAPI loopback is blocked; see `GAP_ANALYSIS.md`).
- Output is MJPEG in AVI rather than H.264 + AAC in MP4 (FFmpeg FFI is blocked).
- Screen capture is a fixed-size crop; there is no GPU scaling yet.
