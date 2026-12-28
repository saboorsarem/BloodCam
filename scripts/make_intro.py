#!/usr/bin/env python3
"""Render the BloodCam cinematic intro to MP4.

The title sequence is an HTML/CSS/Canvas stage (scripts/intro/intro.html) where every
property is a pure function of the timestamp `t`, so each frame can be captured
deterministically with headless Chrome. The soundtrack is synthesized from scratch with
numpy (no samples, nothing licensed).

Output: docs/demo/bloodcam-intro.mp4 — 1920x1080, 30 fps, 9.5 s, H.264 + AAC stereo.

Usage:
    python scripts/make_intro.py                # full render + mux
    python scripts/make_intro.py --frames 6     # also write 6 preview stills to out/intro
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
STAGE = ROOT / "scripts" / "intro" / "intro.html"
OUT_DIR = ROOT / "out" / "intro"
FRAMES_DIR = OUT_DIR / "frames"
AUDIO_PATH = OUT_DIR / "soundtrack.wav"
OUT_MP4 = ROOT / "docs" / "demo" / "bloodcam-intro.mp4"

DURATION = 9.5
FPS = 30
WIDTH, HEIGHT = 1920, 1080
IMPACT = 3.25
SR = 48000


def find_chrome() -> Path:
    for candidate in [
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
        Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "Application" / "chrome.exe",
    ]:
        if candidate.is_file():
            return candidate
    found = shutil.which("chrome") or shutil.which("chrome.exe")
    if found:
        return Path(found)
    raise SystemExit("Chrome not found; install Chrome or pass it on PATH.")


def find_ffmpeg() -> Path:
    for name in ("ffmpeg", "ffmpeg.exe"):
        found = shutil.which(name)
        if found:
            return Path(found)
    raise SystemExit("ffmpeg not found on PATH.")


# --------------------------------------------------------------------------- frames


def render_frame(index: int, t: float, chrome: Path, frames_dir: Path) -> None:
    out = frames_dir / f"f{index:05d}.png"
    profile = Path.home() / "AppData" / "Local" / "Temp" / f"bc_intro_profile_{index % 8}"
    url = STAGE.as_uri() + f"?t={t:.4f}"
    result = subprocess.run(
        [
            str(chrome),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            "--window-size=1920,1080",
            f"--user-data-dir={profile}",
            f"--screenshot={out}",
            url,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not out.is_file():
        raise SystemExit(f"frame {index} failed:\n{result.stdout}\n{result.stderr}")


def render_frames(workers: int = 6) -> None:
    chrome = find_chrome()
    if FRAMES_DIR.exists():
        shutil.rmtree(FRAMES_DIR)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    count = int(round(DURATION * FPS))
    times = [(i, i / FPS) for i in range(count)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda it: render_frame(it[0], it[1], chrome, FRAMES_DIR), times))
    print(f"rendered {count} frames at {WIDTH}x{HEIGHT} ({FPS} fps)")


# --------------------------------------------------------------------------- audio


def t_axis(n: int) -> np.ndarray:
    return np.arange(n, dtype=np.float64) / SR


def env_adsr(n: int, attack: float, decay: float, sustain: float, release: float) -> np.ndarray:
    t = t_axis(n)
    attack = max(attack, 1e-4)
    decay = max(decay, 1e-4)
    release = max(release, 1e-4)
    total = n / SR
    e = np.zeros(n)
    a = t < attack
    e[a] = t[a] / attack
    d = (t >= attack) & (t < attack + decay)
    e[d] = 1 - (1 - sustain) * (t[d] - attack) / decay
    s = (t >= attack + decay) & (t < total - release)
    e[s] = sustain
    r = t >= total - release
    e[r] = sustain * np.clip(1 - (t[r] - (total - release)) / release, 0, 1)
    return e


def smooth(sig: np.ndarray, sr: int, low: float | None = None, high: float | None = None) -> np.ndarray:
    """Frequency-domain band shaping with smooth (Butterworth-magnitude) slopes."""
    n = len(sig)
    spectrum = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    gain = np.ones_like(freqs)
    if low is not None and low > 0:
        gain *= 1.0 / np.sqrt(1.0 + (low / np.maximum(freqs, 1e-6)) ** 4)
    if high is not None and high > 0:
        gain *= 1.0 / np.sqrt(1.0 + (freqs / high) ** 4)
    return np.fft.irfft(spectrum * gain, n)


def fft_convolve(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    n = len(a) + len(b) - 1
    size = 1 << (n - 1).bit_length()
    fa = np.fft.rfft(a, size)
    fb = np.fft.rfft(b, size)
    return np.fft.irfft(fa * fb, size)[: len(a)]


def reverb(sig: np.ndarray, sr: int, decay: float, wet: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(decay * 3.0 * sr)
    ir = rng.standard_normal(n) * np.exp(-t_axis(n) / (decay * 0.45))
    ir[: int(0.012 * sr)] *= np.linspace(0, 1, int(0.012 * sr))
    ir = smooth(ir, sr, low=120.0, high=6500.0)
    ir /= np.max(np.abs(ir)) + 1e-9
    tail = fft_convolve(sig, ir)
    power = np.sqrt(np.mean(sig ** 2)) + 1e-12
    tail *= power / (np.sqrt(np.mean(tail ** 2)) + 1e-12)
    tail *= np.exp(-np.arange(len(tail)) / (SR * decay * 1.9))
    return sig * (1 - wet) + tail * wet


def note(freq: float, n: int, sr: int, detune: float = 0.0, harmonics: int = 6, odd: bool = False) -> np.ndarray:
    t = t_axis(n)
    out = np.zeros(n)
    for k in range(1, harmonics + 1):
        if odd and k % 2 == 0:
            continue
        amp = 1.0 / (k ** 1.35)
        f = freq * k
        out += amp * np.sin(2 * math.pi * f * t + 0.7 * k)
        if detune:
            out += 0.55 * amp * np.sin(2 * math.pi * f * (1 + detune) * t + 1.3 * k)
    return out / (np.max(np.abs(out)) + 1e-9)


def place(mix: np.ndarray, sig: np.ndarray, at: float, gain: float = 1.0, pan: float = 0.0) -> None:
    start = int(at * SR)
    if start >= len(mix):
        return
    end = min(len(mix), start + len(sig))
    seg = sig[: end - start] * gain
    left = math.cos((pan + 1) * math.pi / 4)
    right = math.sin((pan + 1) * math.pi / 4)
    mix[start:end, 0] += seg * left
    mix[start:end, 1] += seg * right


def synth_audio(path: Path) -> None:
    n = int(DURATION * SR)
    mix = np.zeros((n, 2))
    t = t_axis(n)
    rng = np.random.default_rng(7)

    # 1. Drone bed: D minor stack, slow swells, wide detune.
    drone = np.zeros((n, 2))
    for freq, gain, det, pan in [
        (36.71, 0.95, 0.0021, 0.0),
        (73.42, 0.80, 0.0016, -0.18),
        (110.00, 0.42, 0.0026, 0.22),
        (146.83, 0.34, 0.0031, -0.12),
        (174.61, 0.20, 0.0038, 0.26),
        (220.00, 0.16, 0.0044, -0.24),
    ]:
        voice = note(freq, n, SR, detune=det, harmonics=7)
        swell = 0.62 + 0.38 * np.sin(2 * math.pi * (0.055 + 0.02 * abs(pan)) * t + 1.7 * abs(pan) * 6)
        gate = np.clip(t / 1.6, 0, 1) ** 1.6 * np.clip((DURATION - t) / 2.2, 0, 1) ** 1.4
        seg = voice * swell * gate * gain
        left = math.cos((pan + 1) * math.pi / 4)
        right = math.sin((pan + 1) * math.pi / 4)
        drone[:, 0] += seg * left
        drone[:, 1] += seg * right
    drone = np.stack([smooth(drone[:, 0], SR, low=28.0, high=900.0), smooth(drone[:, 1], SR, low=28.0, high=900.0)], axis=1)
    mix += drone * 0.62

    # 2. Air: faint filtered noise breathing.
    air = rng.standard_normal(n)
    air = smooth(air, SR, low=250.0, high=2400.0)
    air *= (0.35 + 0.25 * np.sin(2 * math.pi * 0.09 * t)) * np.clip(t / 1.2, 0, 1) * np.clip((DURATION - t) / 1.5, 0, 1)
    mix[:, 0] += air * 0.055
    mix[:, 1] += np.roll(air, 340) * 0.055

    # 3. Riser into the impact: noise sweep + rising tone.
    rise_n = int((IMPACT + 0.02) * SR)
    rise = np.zeros(rise_n)
    p = np.linspace(0, 1, rise_n)
    noise = rng.standard_normal(rise_n)
    swept = np.zeros(rise_n)
    bands = [(180, 420), (380, 900), (800, 1900), (1700, 4000), (3600, 9000)]
    for i, (lo, hi) in enumerate(bands):
        w = np.clip(1 - np.abs(p * (len(bands) - 1) - i), 0, 1) ** 1.5
        swept += smooth(noise, SR, low=lo, high=hi)[:rise_n] * w
    rise += swept * (p ** 2.6) * 0.9
    tone = np.sin(2 * math.pi * (146.83 * (p ** 1.8) * 2.0 + 20) * (t_axis(rise_n))) * (p ** 3.2)
    tone += 0.5 * np.sin(2 * math.pi * (293.66 * (p ** 1.8) + 40) * t_axis(rise_n)) * (p ** 3.4)
    rise += tone * 0.22
    # start the riser in the mix 0.2 s before the audible ramp so the level builds from zero
    idx = np.clip(p * len(p) - 0, 0, len(p) - 1)
    place(mix, rise, max(0.0, IMPACT - rise_n / SR), gain=0.5, pan=-0.05)

    # 4. The impact: sub drop, body, transient, orchestral hit, reverb tail.
    hit_n = int(3.2 * SR)
    th = t_axis(hit_n)
    sub = np.sin(2 * math.pi * (34.0 * th + (72.0 - 34.0) * 0.22 * (1 - np.exp(-th / 0.22)))) * np.exp(-th / 0.75)
    body = smooth(rng.standard_normal(hit_n), SR, low=40.0, high=420.0) * np.exp(-th / 0.16)
    crack = smooth(rng.standard_normal(hit_n), SR, low=1800.0, high=12000.0) * np.exp(-th / 0.022)
    hit = sub * 0.95 + body * 0.85 + crack * 0.30
    chords = (note(73.42, hit_n, SR, detune=0.004, harmonics=9) * 0.55
              + note(146.83, hit_n, SR, detune=0.005, harmonics=8) * 0.34
              + note(220.00, hit_n, SR, detune=0.006, harmonics=7) * 0.22
              + note(293.66, hit_n, SR, detune=0.007, harmonics=6) * 0.16)
    hit += chords * np.exp(-th / 1.15) * 0.55
    hit = reverb(hit, SR, 2.2, 0.42, seed=11)
    hit *= np.clip(th / 0.004, 0, 1)
    place(mix, hit, IMPACT, gain=0.42, pan=0.0)

    # 5. Shimmer after the hit: bell-like chimes.
    for start, freq, gain, pan in [
        (IMPACT + 0.34, 587.33, 0.10, -0.3),
        (IMPACT + 0.62, 440.00, 0.09, 0.32),
        (IMPACT + 0.92, 698.46, 0.075, -0.22),
        (IMPACT + 1.22, 880.00, 0.06, 0.26),
        (IMPACT + 1.62, 1174.66, 0.045, -0.16),
    ]:
        bell_n = int(2.4 * SR)
        tb = t_axis(bell_n)
        bell = (np.sin(2 * math.pi * freq * tb) + 0.35 * np.sin(2 * math.pi * freq * 2.01 * tb)
                + 0.15 * np.sin(2 * math.pi * freq * 3.02 * tb)) * np.exp(-tb / 0.85)
        bell = reverb(bell, SR, 1.6, 0.5, seed=int(freq))
        bell[: int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
        place(mix, bell, start, gain=gain, pan=pan)

    # 6. Whoosh for the light sweep across the title.
    wh_n = int(1.1 * SR)
    pw = np.linspace(0, 1, wh_n)
    wh = smooth(rng.standard_normal(wh_n), SR, low=700.0, high=7000.0) * (np.sin(pw * math.pi) ** 2.2)
    wh_l = wh * (1 - pw) ** 1.2
    wh_r = wh * pw ** 1.2
    start = int(5.35 * SR)
    end = min(n, start + wh_n)
    mix[start:end, 0] += wh_l[: end - start] * 0.42
    mix[start:end, 1] += wh_r[: end - start] * 0.42

    # 7. Second accent at 6.6 s (glow pulse): soft wash + low thump.
    acc_n = int(2.4 * SR)
    ta = t_axis(acc_n)
    wash = smooth(rng.standard_normal(acc_n), SR, low=2500.0, high=11000.0) * np.exp(-ta / 0.55)
    thump = np.sin(2 * math.pi * (46.0 * ta + 14.0 * 0.18 * (1 - np.exp(-ta / 0.2)))) * np.exp(-ta / 0.5)
    acc = reverb(wash * 0.5 + thump * 0.8, SR, 1.8, 0.5, seed=23)
    place(mix, acc, 6.55, gain=0.22, pan=0.05)

    # 8. Resolve: warm low D tail for the fade out.
    tail_n = int(3.0 * SR)
    tt = t_axis(tail_n)
    tail = (note(73.42, tail_n, SR, detune=0.003, harmonics=6) * 0.6 + note(110.0, tail_n, SR, detune=0.004, harmonics=5) * 0.4)
    tail *= np.exp(-tt / 1.1) * np.clip(tt / 0.5, 0, 1)
    tail = reverb(tail, SR, 2.0, 0.45, seed=31)
    place(mix, tail, 7.4, gain=0.2, pan=0.0)

    # ---- master ----
    mix *= np.clip(t / 0.25, 0, 1)[:, None]
    fade = np.clip((DURATION - t) / 1.15, 0, 1) ** 1.6
    mix *= fade[:, None]
    mix = np.tanh(mix * 0.9) / 0.9
    peak = np.max(np.abs(mix)) + 1e-9
    mix = mix / peak * 0.94
    # gentle stereo width: slightly swap a touch of each channel
    l, r = mix[:, 0].copy(), mix[:, 1].copy()
    mix[:, 0] = l * 0.94 + r * 0.06
    mix[:, 1] = r * 0.94 + l * 0.06
    pcm = np.int16(np.clip(mix, -1, 1) * 32767)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes, {DURATION} s, 48 kHz stereo)")


# --------------------------------------------------------------------------- mux


def mux(path: Path) -> None:
    ffmpeg = find_ffmpeg()
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(ffmpeg), "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(FPS), "-i", str(FRAMES_DIR / "f%05d.png"),
        "-i", str(AUDIO_PATH),
        "-vf", "noise=alls=5:allf=t+u,format=yuv420p",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-level", "4.2",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart", "-shortest",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        sys.stderr.write(result.stdout + "\n" + result.stderr + "\n")
        raise SystemExit("ffmpeg failed")
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


def preview(count: int) -> None:
    from PIL import Image

    picks = np.linspace(0, DURATION - 0.05, count)
    thumbs = []
    for tm in picks:
        idx = int(round(tm * FPS))
        src = FRAMES_DIR / f"f{idx:05d}.png"
        thumbs.append(Image.open(src).convert("RGB").resize((480, 270), Image.LANCZOS))
    cols = 4 if count > 4 else count
    rows = (count + cols - 1) // cols
    sheet = Image.new("RGB", (480 * cols, 270 * rows))
    for i, im in enumerate(thumbs):
        sheet.paste(im, ((i % cols) * 480, (i // cols) * 270))
    out = OUT_DIR / "contact-sheet.png"
    sheet.save(out)
    print(f"wrote {out.relative_to(ROOT)}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--frames", type=int, default=0, help="write a contact sheet with N stills")
    ap.add_argument("--skip-frames", action="store_true")
    ap.add_argument("--skip-audio", action="store_true")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not args.skip_frames:
        render_frames(args.workers)
    if not args.skip_audio:
        synth_audio(AUDIO_PATH)
    mux(OUT_MP4)
    if args.frames:
        preview(args.frames)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
