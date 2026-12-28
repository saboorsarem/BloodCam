# Changelog

All notable changes to BloodCam are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Intro trailer** — `docs/demo/bloodcam-intro.mp4`, a 9.5 s 1920×1080 title sequence with a
  synthesized score, and `scripts/make_intro.py` to regenerate it (HTML stage captured with
  headless Chrome, soundtrack synthesized with numpy, muxed with ffmpeg). No stock footage, no
  licensed music, no new runtime dependencies for the app.

## [0.1.2] - 2026-12-28

Application icon, a version-free window title and updated README screenshots.

### Added

- **Application icon** — the BloodCam logo is rasterized from `docs/assets/icon.svg` into a
  multi-size `assets/icon/bloodcam.ico`, compiled to `assets/icon/bloodcam.res.lib`
  (`scripts/build_icon_res.py`, needs `llvm-rc`) and linked into `bloodcam.exe` as
  `RT_GROUP_ICON` 1. `src/window_icon.c` (`bloodcam_install_window_icon`) installs the big and
  small icon on the app window at launch, so Explorer, the taskbar and the title bar show the
  logo instead of the default Windows application icon.

### Changed

- **Window title** — the title bar and the in-app heading read `BloodCam`; the version is no
  longer appended (`bloodcam --version` still prints `BloodCam 0.1.2`).

### Docs

- **Screenshots** — full-window captures of screen mode and window mode replace the old demo
  poster, and the demo table links the clips directly. The two poster frames were removed.
- **README rewrite** — hero with icon and badges (CI, release, downloads, MIT, Blood 0.0.25,
  platform), *Why BloodCam*, screenshots, demo clips, an OBS comparison table, quick start
  with checksum verification, features, a *How capture works* table, a measured performance
  section, known limitations and BLOCKED items, roadmap, build instructions and credits.
- **Demo clips** in `docs/demo/` — `screen-mode.mp4` and `window-mode.mp4`, recorded by
  `bloodcam.exe` while its own window was driven, plus `comparison.md` (factual BloodCam vs
  OBS Studio table; no OBS assets, no OBS numbers).
- **`scripts/make-demo.ps1`** — reproduces both clips: starts a full-monitor capture through
  the CLI, drives the GUI with synthetic clicks, crops the capture to the app window and
  transcodes it to H.264 MP4 with ffmpeg when available.
- **`scripts/benchmark.ps1`** — records a 10-second clip through the CLI, samples the process
  (CPU time, peak working set) every 200 ms and writes
  `docs/bench/result-<date>-<size>-<fps>fps.json` plus a row in `docs/bench/results.md`.
- **`scripts/bench_chart.py`** and `docs/bench/chart.svg` — renders the benchmark chart from
  the result files.
- **`docs/bench/README.md`** — machine, toolchain, method and the four measured runs
  (1280×720 and 1920×1200 at 30 and 60 fps).
- **`scripts/repo_badges.py`** — renders the static and dynamic README badges to
  `docs/assets/badges/*.svg` so the README does not depend on third-party badge services.
- **Screenshots** in `docs/screenshots/` — screen mode, window mode and the saved settings
  file.

### Notes

- The benchmark machine's session hands back blank frames from Desktop Duplication, so the
  GDI `BitBlt` fallback did the capture during the measured runs; this is recorded in every
  result file's notes and in `docs/bench/README.md`.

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
