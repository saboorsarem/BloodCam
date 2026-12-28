#!/usr/bin/env python3
"""Render BloodCam README badges as flat SVG files under docs/assets/badges/.

Dynamic values (latest release, download count) come from the GitHub REST API when a
token is available; otherwise the script keeps the last rendered value or falls back
to the pinned constants below. Static badges (license, Blood version, platform) never
need the network.

Usage:
    python scripts/repo_badges.py
    GITHUB_TOKEN=... python scripts/repo_badges.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

REPO = "saboorsarem/BloodCam"
OUT = Path(__file__).resolve().parent.parent / "docs" / "assets" / "badges"

COLORS = {
    "gray": "#555",
    "blue": "#007ec6",
    "green": "#2ea44f",
    "blood": "#c81e2b",
    "orange": "#fe7d37",
    "slate": "#3a4a5c",
}

FALLBACK_RELEASE = "v0.1.1"
FALLBACK_DOWNLOADS = "0"


def credential_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    try:
        out = subprocess.check_output(
            ["git", "credential", "fill"],
            input=b"protocol=https\nhost=github.com\n\n",
            stderr=subprocess.DEVNULL,
        ).decode()
        for line in out.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1]
    except (OSError, subprocess.CalledProcessError):
        pass
    return ""


def api_get(url: str, token: str):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "bloodcam-badges"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def measure(text: str) -> int:
    try:
        from PIL import ImageFont

        for path in ("C:/Windows/Fonts/verdana.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if Path(path).exists():
                return int(round(ImageFont.truetype(path, 11).getlength(text)))
    except Exception:
        pass
    return int(round(len(text) * 6.2))


def compact(value: int) -> str:
    if value < 1000:
        return str(value)
    if value < 1_000_000:
        return f"{value / 1000:.1f}k".replace(".0k", "k")
    return f"{value / 1_000_000:.1f}m".replace(".0m", "m")


def badge_svg(label: str, message: str, color: str) -> str:
    label_w = measure(label) + 10
    msg_w = measure(message) + 10
    total = label_w + msg_w
    label_x = label_w * 5
    msg_x = (label_w + msg_w / 2) * 10
    label_len = measure(label) * 10
    msg_len = measure(message) * 10
    aria = escape(f"{label}: {message}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" aria-label="{aria}">'
        f"<title>{aria}</title>"
        f'<linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        f'<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{total}" height="20" rx="3"/></clipPath>'
        f'<g clip-path="url(#r)"><rect width="{label_w}" height="20" fill="#555"/>'
        f'<rect x="{label_w}" width="{msg_w}" height="20" fill="{color}"/>'
        f'<rect width="{total}" height="20" fill="url(#s)"/></g>'
        f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        f'text-rendering="geometricPrecision" font-size="110">'
        f'<text x="{label_x}" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="{label_len}">{escape(label)}</text>'
        f'<text x="{label_x}" y="140" transform="scale(.1)" textLength="{label_len}">{escape(label)}</text>'
        f'<text x="{msg_x}" y="150" fill="#010101" fill-opacity=".3" transform="scale(.1)" textLength="{msg_len}">{escape(message)}</text>'
        f'<text x="{msg_x}" y="140" transform="scale(.1)" textLength="{msg_len}">{escape(message)}</text>'
        f"</g></svg>\n"
    )


def existing_message(name: str) -> str | None:
    """Message part of a previously rendered badge, so an offline run keeps it."""
    path = OUT / name
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    marker = 'aria-label="'
    i = text.find(marker)
    if i < 0:
        return None
    aria = text[i + len(marker): text.find('"', i + len(marker))]
    return aria.split(": ", 1)[1] if ": " in aria else None


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    token = credential_token()
    release = None
    downloads = None
    try:
        latest = api_get(f"https://api.github.com/repos/{REPO}/releases/latest", token)
        release = latest.get("tag_name") or None
        releases = api_get(f"https://api.github.com/repos/{REPO}/releases?per_page=100", token)
        downloads = sum(int(a.get("download_count", 0)) for r in releases for a in r.get("assets", []))
    except Exception as exc:  # offline or rate limited: keep previous values
        print(f"warning: GitHub API unavailable ({exc}); keeping existing badge values")

    release_msg = release or existing_message("release.svg") or FALLBACK_RELEASE
    downloads_msg = compact(downloads) if downloads is not None else (existing_message("downloads.svg") or FALLBACK_DOWNLOADS)

    badges = {
        "release.svg": badge_svg("release", release_msg, COLORS["green"]),
        "downloads.svg": badge_svg("downloads", downloads_msg, COLORS["blue"]),
        "license.svg": badge_svg("license", "MIT", COLORS["blue"]),
        "blood.svg": badge_svg("blood", "0.0.25", COLORS["blood"]),
        "platform.svg": badge_svg("platform", "Windows x64", COLORS["slate"]),
    }
    for name, svg in badges.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print(f"wrote {OUT / name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
