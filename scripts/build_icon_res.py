#!/usr/bin/env python3
"""Build the BloodCam Windows application icon and its resource file.

Steps:
  1. Rasterize docs/assets/icon.svg to assets/icon/bloodcam.png (512 px, alpha)
     with headless Chrome when the PNG is missing or --render is passed.
  2. Write assets/icon/bloodcam.ico (32-bit BMP entries for 16-128 px,
     PNG-compressed 256 px entry).
  3. Compile assets/icon/bloodcam.rc into assets/icon/bloodcam.res.lib with
     llvm-rc. Blood passes it to lld-link as a resource file, embedding the icon
     in bloodcam.exe (Blood itself adds the VERSIONINFO resource from
     package.blood).

Usage:
    python scripts/build_icon_res.py            # ICO + resource file
    python scripts/build_icon_res.py --render   # re-rasterize the SVG first
"""

from __future__ import annotations

import io
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ICON_DIR = ROOT / "assets" / "icon"
SOURCE_SVG = ROOT / "docs" / "assets" / "icon.svg"
SOURCE_PNG = ICON_DIR / "bloodcam.png"
ICO_PATH = ICON_DIR / "bloodcam.ico"
RC_PATH = ICON_DIR / "bloodcam.rc"
RES_PATH = ICON_DIR / "bloodcam.res.lib"

ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
RENDER_SIZE = 512


def find_tool(name: str, extra_dirs: list[Path] | None = None) -> Path:
    candidates: list[Path] = []
    env_dir = os.environ.get("BLOOD_LLVM_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    which = shutil.which(name)
    if which:
        candidates.append(Path(which).resolve().parent)
    candidates.extend(extra_dirs or [])
    candidates.extend([
        Path(r"C:\Program Files\LLVM\bin"),
        Path(r"C:\Program Files (x86)\LLVM\bin"),
        Path(os.environ.get("USERPROFILE", "")) / "scoop" / "apps" / "llvm" / "current" / "bin",
        Path(r"C:\Program Files\Google\Chrome\Application"),
        Path(r"C:\Program Files (x86)\Google\Chrome\Application"),
    ])
    for directory in candidates:
        exe = directory / name
        if exe.is_file():
            return exe
    raise SystemExit(f"{name} not found. Set BLOOD_LLVM_DIR or add it to PATH.")


def render_svg() -> None:
    chrome = find_tool("chrome.exe")
    ICON_DIR.mkdir(parents=True, exist_ok=True)
    svg = SOURCE_SVG.read_text(encoding="utf-8")
    html = (
        "<!doctype html><html><head><meta charset=\"utf-8\"><style>"
        "html,body{margin:0;padding:0;background:transparent}"
        f"svg{{display:block;width:{RENDER_SIZE}px;height:{RENDER_SIZE}px}}"
        f"</style></head><body>{svg}</body></html>"
    )
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "icon.html"
        page.write_text(html, encoding="utf-8")
        shot = Path(tmp) / "icon.png"
        result = subprocess.run(
            [
                str(chrome),
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=1",
                "--default-background-color=00000000",
                f"--window-size={RENDER_SIZE},{RENDER_SIZE}",
                f"--screenshot={shot}",
                page.as_uri(),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0 or not shot.is_file():
            sys.stderr.write(result.stdout + "\n" + result.stderr + "\n")
            raise SystemExit("Chrome failed to rasterize docs/assets/icon.svg")
        shutil.copyfile(shot, SOURCE_PNG)
    print(f"wrote {SOURCE_PNG.relative_to(ROOT)}")


def png_bytes(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def bmp_icon_entry(image: Image.Image, size: int) -> bytes:
    """32-bit BGRA DIB (XOR bitmap + 1-bit AND mask) in ICO layout."""
    rgba = image.convert("RGBA")
    header = struct.pack(
        "<IIIHHIIIIII",
        40,  # biSize
        size,  # biWidth
        size * 2,  # biHeight (XOR + AND)
        1,  # biPlanes
        32,  # biBitCount
        0,  # BI_RGB
        size * size * 4,  # biSizeImage
        0,
        0,
        0,
        0,
    )
    pixels = rgba.load()
    xor_rows = bytearray()
    for y in range(size - 1, -1, -1):
        row = bytearray()
        for x in range(size):
            r, g, b, a = pixels[x, y]
            row += bytes((b, g, r, a))
        xor_rows += row
    and_stride = ((size + 31) // 32) * 4
    and_mask = bytearray()
    for y in range(size - 1, -1, -1):
        row = bytearray(and_stride)
        for x in range(size):
            if pixels[x, y][3] == 0:
                row[x // 8] |= 1 << (7 - (x % 8))
        and_mask += row
    return header + bytes(xor_rows) + bytes(and_mask)


def build_ico(source: Image.Image) -> None:
    entries: list[tuple[int, int, bytes]] = []
    for size in ICO_SIZES:
        resized = source.resize((size, size), Image.LANCZOS)
        data = png_bytes(resized) if size >= 256 else bmp_icon_entry(resized, size)
        entries.append((size, 32, data))
    header = struct.pack("<HHH", 0, 1, len(entries))
    offset = 6 + 16 * len(entries)
    directory = bytearray()
    blob = bytearray()
    for size, bpp, data in entries:
        directory += struct.pack(
            "<BBBBHHII",
            0 if size >= 256 else size,
            0 if size >= 256 else size,
            0,
            0,
            1,
            bpp,
            len(data),
            offset,
        )
        blob += data
        offset += len(data)
    ICO_PATH.write_bytes(header + bytes(directory) + bytes(blob))
    print(f"wrote {ICO_PATH.relative_to(ROOT)} ({ICO_PATH.stat().st_size} bytes)")


def build_res() -> None:
    """Compile the .rc into a COFF resource file.

    Blood appends ".lib" to every `libs` entry, so the resource is written as
    bloodcam.res.lib; lld-link detects resource files by content and merges
    the icon into the executable's resource directory.
    """
    rc = find_tool("llvm-rc.exe")
    result = subprocess.run(
        [str(rc), "/fo", RES_PATH.name, RC_PATH.name],
        cwd=str(ICON_DIR),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout + "\n" + result.stderr + "\n")
        raise SystemExit(result.returncode)
    print(f"wrote {RES_PATH.relative_to(ROOT)} ({RES_PATH.stat().st_size} bytes)")


def main() -> int:
    render = "--render" in sys.argv[1:]
    if render or not SOURCE_PNG.is_file():
        render_svg()
    build_ico(Image.open(SOURCE_PNG))
    build_res()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
