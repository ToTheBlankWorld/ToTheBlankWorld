#!/usr/bin/env python3
"""Turn the GitHub avatar into the 1-bit stencil used in the hero card.

Dev-only utility (needs Pillow). The produced PNG is committed, so the daily
Action never touches this file.

    python scripts/prepare_avatar.py
"""

from pathlib import Path
import urllib.request

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "avatar-source.png"
OUT = ROOT / "assets" / "avatar.png"
URL = "https://avatars.githubusercontent.com/u/232236392?v=4&s=460"

GREEN = (47, 224, 140)


def main() -> None:
    SRC.parent.mkdir(parents=True, exist_ok=True)
    if not SRC.exists():
        urllib.request.urlretrieve(URL, SRC)

    im = Image.open(SRC).convert("L")
    im = ImageOps.autocontrast(im, cutoff=1)
    im = im.crop((55, 50, 360, 440))          # frame the figure, drop the margin
    im = im.resize((304, 400), Image.LANCZOS)

    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    px, dst = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            v = px[x, y]
            if v > 118:
                dst[x, y] = (*GREEN, 255)
            elif v > 74:
                dst[x, y] = (*GREEN, 64)
    out.save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
