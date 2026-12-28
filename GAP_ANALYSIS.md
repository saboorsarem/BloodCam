# BloodCam gap analysis

What BloodCam ships today, what the Blood 0.0.25 toolchain could not reach, and how each blocked
piece would be built. Every item lists the exact blocker, the fallback that ships instead,
and the design for the real thing.

## Blocked in the current toolchain

### 1. WASAPI loopback audio — BLOCKED (video-only in v0.1)

**Blocker.** Blood 0.0.25 has no Win32 COM bindings: there is no `extern service` that can
create an `IMMDeviceEnumerator`, activate an `IAudioClient` in loopback mode, or pump an
`IAudioCaptureClient`. `pkg/ui` links `ole32`/`oleaut32` for the shell, but no vtable-based
audio interfaces are exposed, and Blood's FFI layer addresses plain C symbols
(`extern service ... = "c_symbol"`), not `HRESULT (STDMETHODCALLTYPE *)(this, ...)` calls.

**Fallback shipped.** v0.1 records video only. There is no half-working WAV path: without
WASAPI, the only "simpler" audio capture (waveIn) records the microphone, not the speaker
mix, and mixing it silently would misrepresent the output.

**Design for v0.2.** Extend the C shim (the same mechanism that already compiles DXGI into the
executable) rather than trying to reach COM from Blood:

1. `capture_win.c` gains `bloodcam_audio_open()` / `bloodcam_audio_read(uint8_t *pcm, size_t
   cap)` / `bloodcam_audio_close()`: `CoCreateInstance(CLSID_MMDeviceEnumerator)` →
   `GetDefaultAudioEndpoint(eRender, eConsole)` → `Activate(IID_IAudioClient)` →
   `Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_LOOPBACK, ...)` with
   `WAVEFORMATEX` 48 kHz / 16-bit / stereo, then `IAudioCaptureClient::GetBuffer` in the
   recorder tick.
2. A ring buffer in the shim converts float32 WASAPI packets to S16 PCM and exposes a
   `bloodcam_audio_pending()` count so Blood can pull one frame's worth per tick.
3. `src/avi.blood` gains a second stream: `strh` with `fccType = "auds"`, handler `0x0001`
   (PCM), `nBlockAlign = 4`, plus a `strf` `WAVEFORMATEX`; chunks interleave `00dc` video
   and `01wb` audio, each with its own `idx1` entry.
4. `GAP` closes when `ffprobe` reports `pcm_s16le, 48000 Hz, stereo` beside the video stream.

Alternative that removes the shim: expose `IAudioClient`-shaped COM calls through `gpu`-style
Blood bindings upstream so `extern service` can declare the vtable slices directly.

### 2. Windows Graphics Capture (WGC) — BLOCKED (window capture is a monitor crop)

**Blocker.** WGC is WinRT (`Windows.Graphics.Capture.GraphicsCaptureItem`,
`Direct3D11CaptureFramePool`, `GraphicsCaptureSession`). The toolchain's import set covers
`d3d12`, `dxgi`, `dwrite`, `dcomp`, `dwmapi`, `imm32`, `ole32`, `oleaut32`, `dxguid`, `user32`
and `gdi32`; there is no `windowsapp.lib` and no WinRT activation (`RoGetActivationFactory` is
not wired), so neither Blood nor the C shim can create a capture item today. The WinRT
interfaces would also have to be driven through their vtable slots, which the current
`extern service` FFI cannot address.

**Fallback shipped (window mode, complete).** `bloodcam_window_count` / `bloodcam_window_info`
enumerate visible, un-owned, non-minimized top-level windows with a title; their rectangles
are the visible frame (`DwmGetWindowAttribute` `DWMWA_EXTENDED_FRAME_BOUNDS`, falling back to
`GetWindowRect`), so the DWM resize shadow is excluded. `bloodcam_window_probe(query, len)`
re-resolves a title substring (case-insensitive, length-based, no NUL assumption) and reports
found / missing / minimized, which the recorder polls each tick to stop with a clear message
when the window closes or minimizes. The window is recorded as a rectangle crop of the monitor
that holds its centre: the crop is clamped to the monitor edges (`window_crop`), opened
through the same duplication/GDI path as screen mode.

Documented limits of the crop: it records what is drawn in that rectangle (anything on top
included), and it does not follow the window afterwards — a window that moves or resizes keeps
the crop chosen when the recording started.

**Design for v0.3.** Add `windowsapp.lib` and `RoGetActivationFactory` to the FFI link set, then
implement `bloodcam_wgc_open(hwnd)` in the shim: create a `GraphicsCaptureItem` for the HWND,
a `Direct3D11CaptureFramePool` on the existing D3D11 device, `StartCapture()`, and hand each
frame to the same RGBA8 staging copy the duplication path already uses. `bloodcam_window_probe`
already resolves the HWND, and the Blood-side `resolve_source` would only swap the crop for a
WGC surface.

### 3. FFmpeg FFI (H.264 + AAC → MP4) — BLOCKED (MJPEG/AVI ships instead)

**Blocker.** Linking libavformat/libavcodec/libavutil requires the FFmpeg dev libraries on the
build machine and in CI, and a `ffi.symbols` list of several dozen entries
(`avformat_alloc_output_context2`, `avcodec_find_encoder`, `avcodec_open2`,
`avcodec_send_frame`, `avcodec_receive_packet`, `av_interleaved_write_frame`, ...). The
0.0.25 Windows build links a small CRT/import set from `build-support/win`; FFmpeg is not in
it, and BloodCam cannot ship DLLs it does not build.

**Fallback shipped.** A complete pure-Blood pipeline with no external dependency:

- `image.jpeg_encode_420(img, quality)` → baseline JPEG per frame (quality is mapped from the
  requested bitrate: 50 + kbps/200, clamped to 50–95).
- `src/avi.blood` writes `RIFF/WAVE`'s video cousin: `hdrl` (`avih`, `strl` with `strh` MJPG
  and `strf` BITMAPINFOHEADER `MJPG`), a `movi` list of `00dc` chunks with odd-length
  padding, and an `idx1` index of every frame.
- Verified with ffprobe: `codec_name=mjpeg`, `width=1280`, `height=720`,
  `r_frame_rate=30/1`, `nb_frames=150`, `duration=5.000000` for a 5 s capture.

**Design for when FFmpeg FFI is reachable.** `Dep { name: "ffmpeg", source: .Blood,
allow_ffi: true }` with `libs: ["avformat", "avcodec", "avutil", "swscale"]`:

1. Open an `AVFormatContext` with an `.mp4` muxer and add an H.264 video stream.
2. Hand `AV_PIX_FMT_BGRA` (straight from the capture) to `libx264` with `crf`/bitrate from
   `--bitrate`, then `av_interleaved_write_frame` per frame.
3. Add an AAC audio stream from the WASAPI ring buffer (item 1).
4. Replace `src/avi.blood`'s call site in `src/recorder.blood` with the FFmpeg muxer behind a
   feature switch, keeping AVI as the fallback when the library is absent.

### 4. GPU scaling of the captured frame — NOT IMPLEMENTED (documented gap)

**Blocker.** Capturing a whole 1920×1200 desktop and encoding 30 fps of 1080p MJPEG in pure
Blood would not hold the frame budget, and `pkg/image`'s Lanczos resampler is CPU work.

**Fallback shipped.** `--size WxH` selects a centred crop of the monitor (default 1280×720)
that the shim reads directly from the mapped staging texture — no scaling, no extra copy.

**Design.** Use `ID3D11VideoProcessor` / `VideoProcessorBlt` in the shim to scale the desktop
texture to the output size before the staging copy, or `image.resample` for a slow path.

### 5. Desktop Duplication returns blank frames on some sessions — MITIGATED

**Observed.** On this machine's interactive session `IDXGIOutputDuplication` delivered
all-zero RGB frames while a normal GDI screenshot showed the desktop (a known symptom with
virtual displays and some remote sessions).

**Mitigation shipped.** The shim checks the grabbed frame for a non-zero RGB plane. A blank
frame switches the session to the GDI `BitBlt` path (`gdi_grab`) for the rest of the capture,
so the recording contains the real desktop. The DXGI path stays first choice: it is only
replaced when it actually produces nothing.

**Cost.** The GDI path copies through a DIB section on the CPU; at 1280×720 / 30 fps it keeps
up (verified: 60 frames recorded in 2.0 s of wall clock).

### 6. Live preview thumbnail in the GUI — BLOCKED

**Blocker.** Showing the captured picture inside the window needs
`ui.Window.upload_image`, which is unreachable from `ui.app.run` in Blood 0.0.25 (the same
limit Blood Office documents for its picture rendering: images paint as a grid or not at all
from the app runner). A per-frame RGBA upload would also be the wrong API shape for a 30 fps
preview.

**Fallback shipped.** The GUI shows the live timer, the frame counter, the selected source and
window title, and the output path. It does not pretend to preview.

**Design.** Either a `ui.Window` frame surface exposed to `ui.app.run`, or a small native child
window in the C shim that draws the latest staging texture with Direct2D. The recorder already
has the pixels in `Capture.buf`, so the preview would read the same buffer the encoder uses.

## Measured on the benchmark machine (GDI fallback)

The benchmark runs in `docs/bench/` were captured through the GDI `BitBlt` fallback, because
Desktop Duplication in that session returned blank frames (`§5`). The numbers therefore
include a CPU copy of every frame; a session where duplication produces real frames skips that
copy. Every result file records the binary SHA-256 and the sampling method.

## Out of scope for v0.1 (not blockers, deliberate)

| Area | Status | Note |
|---|---|---|
| Scene composition / sources pipeline | Future | OBS-style scenes need a compositor; v0.1 has one source per recording. |
| Plugins / scripting | Future | No plugin ABI in v0.1. |
| Streaming (RTMP/WHIP) | Future | Needs a network stack and FFmpeg; blocked with item 3. |
| Transitions, filters, keyboard hotkeys, tray icon | Future | — |
| Webcam overlay, microphone mixing | Future | Depends on item 1. |
| Windows taskbar-less fullscreen capture of a single window | Blocked with item 2 | Crop is clamped to the monitor. |
| Multi-monitor virtual desktop single capture | Future | One monitor at a time; index from `list-sources`. |
| Audio codecs other than PCM | Blocked with item 1 and 3 | — |
| Linux/macOS | Blocked | The capture shim is Win32 only by design. |

## Fixed during v0.1 development

- `capture_win.c` needed `<stdint.h>`/`<stddef.h>` before `<windows.h>` and a device argument
  to `IDXGIOutput1_DuplicateOutput`.
- The GDI fallback freed its DIB section before reading it (use-after-free, fixed by reading
  before `DeleteObject`).
- `avi.blood` header sizes: `strh` is 56 bytes with a 16-byte `rcFrame`, `strf` carries its own
  `biSize` field, and a missing `biSize` shifted every following chunk by four bytes.
