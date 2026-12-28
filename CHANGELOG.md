# Changelog

All notable changes to BloodCam are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.1] - 2026-12-28

Window mode works end to end.

### Fixed

- **Window mode could not record.** An empty window-title field made the recorder search for
  the empty string and report "no visible window matches" — most titles were also lost when
  the C title buffer was cut mid-UTF-8. Window titles now decode lossily from a 512-byte
  buffer, an empty selection is refused with "select a window or type a title", and the
  selected title is shown in the controls and in the status line.
- **Window list and picker.** The GUI now enumerates every visible top-level window (hidden,
  owned and minimized windows skipped) into a scrollable list; click one to select it, or type
  a substring to match the first window whose title contains it (case-insensitive). A
  *Refresh list* button re-enumerates on demand.
- **Captured window geometry.** Windows are reported by their visible frame
  (`DwmGetWindowAttribute` / `DWMWA_EXTENDED_FRAME_BOUNDS`, falling back to `GetWindowRect`),
  so the resize shadow is no longer part of the crop, and the crop is clamped to the monitor
  that holds the window.
- **Closed or minimized windows** now stop the recording with a clear message ("the window
  was closed" / "the window was minimized"), saving the frames captured so far instead of
  writing a black tail.
- **State carry-over.** Switching the source (or starting a new recording) resets the frame
  counter, timer and output path, so an idle window no longer shows the previous session's
  frame count.

### Added

- VM tests for window-list filtering, title substring matching, window-rect crop and monitor
  selection, picker labels, and the source-switch reset (21 tests total).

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
