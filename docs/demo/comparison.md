# BloodCam and OBS Studio

A factual comparison of scope, footprint and capabilities. BloodCam is not affiliated with
OBS Studio, and no OBS code, assets, names or logos are used in this repository. OBS Studio
figures are only listed where they can be checked; no OBS number below was measured here
because OBS Studio is not installed on the benchmark machine.

| | BloodCam 0.1.1 | OBS Studio |
|---|---|---|
| What it is | Screen and window recorder with a CLI and a small GUI | Live production and streaming suite |
| Licence | MIT | GPL-2.0 (per the OBS Studio repository `COPYING`) |
| Platforms | Windows 10/11 x64 | Windows, macOS, Linux |
| Language and runtime | Blood (with one C shim for Win32/DXGI/DWM), no runtime to install | C/C++ (Qt, libobs, FFmpeg) |
| Distribution | Single `bloodcam.exe`, 1.9 MB | Installer or package per platform |
| Output format | MJPEG (4:2:0) in RIFF AVI with `idx1` | H.264/HEVC/AV1 with AAC/Opus in MP4/MKV/FLV/MOV, audio-only formats |
| Streaming | None | RTMP, SRT, WHIP and service integrations |
| Hardware encoding | None | NVENC, QSV, AMF, Apple VT and software encoders through FFmpeg |
| Scenes, sources, filters, transitions | None — one source per recording | Full scene/source/filter/transition model |
| Audio | None in v0.1.1 (WASAPI loopback is blocked in Blood 0.0.25) | WASAPI loopback, microphones, per-source filters, mixer |
| Window capture | Monitor crop of the window's visible frame (DWM bounds) | Window capture (Windows Graphics Capture / BitBlt), game capture |
| Plugins and scripting | None | Plugin API, Lua/Python scripting, WebSocket API |
| Hotkeys, tray, preview | Not in v0.1.1 | Yes |
| Measured footprint (this repo's benchmark machine) | 91.3 MB peak RAM at 1280×720 @ 30 fps; 35.4 % of one logical core | Not measured here |

## What BloodCam is good for

- A small, auditable, MIT-licensed recorder that produces a file a player understands.
- Scripted capture: `bloodcam record --out clip.avi --duration 10` in a batch job or CI step.
- Showing what a native Blood application looks like on Windows: Win32 + D3D11/DXGI capture,
  DirectWrite UI, all application logic in `.blood` sources.

## What OBS Studio does that BloodCam does not

- Scenes, multiple sources, filters, transitions, mixer, studio mode.
- Streaming to services, hardware encoders, recording to MP4/MKV with audio.
- Cross-platform builds, a plugin ecosystem, hotkeys, a tray icon and a live preview.

If you need any of those, use OBS Studio. BloodCam deliberately does not try to replace it.

## Reproducing the measured row

```powershell
python scripts/windows_toolchain.py build -o bloodcam.exe
powershell -File scripts/benchmark.ps1 -Seconds 10 -Fps 30 -Size 1280x720 -Bitrate 6000k
```

Results are in [`docs/bench/`](../bench) with the hardware, command and sampling method in
[`docs/bench/README.md`](../bench/README.md).
