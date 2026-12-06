#!/usr/bin/env python3
"""Render the add-on artwork with Pillow (no external design files).

    python3 tools/render_assets.py

Writes icon.png (512x512 RGB, no transparency) and fanart.jpg (1920x1080) for the add-on
and for the repository add-on. Motif: a grey step wedge under a row of colour bars, the
two basic tools of picture calibration. Output is deterministic.
"""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FONT = os.path.join(ROOT, "tools", "patterngen", "kolibration_patterngen", "fonts", "DejaVuSans.ttf")
BG = (12, 12, 14)
# 75% bars: white, yellow, cyan, green, magenta, red, blue
BARS = [(191, 191, 191), (191, 191, 0), (0, 191, 191), (0, 191, 0), (191, 0, 191), (191, 0, 0), (0, 0, 191)]


def motif(draw, x0, y0, w, h):
    """Colour bars on the top 60 %, an 11-step grey wedge below."""
    bars_h = int(h * 0.6)
    bw = w / len(BARS)
    for i, c in enumerate(BARS):
        draw.rectangle([round(x0 + i * bw), y0, round(x0 + (i + 1) * bw) - 1, y0 + bars_h - 1], fill=c)
    steps = 11
    sw = w / steps
    for i in range(steps):
        v = round(255 * i / (steps - 1))
        draw.rectangle([round(x0 + i * sw), y0 + bars_h, round(x0 + (i + 1) * sw) - 1, y0 + h - 1], fill=(v, v, v))


def icon(path):
    img = Image.new("RGB", (512, 512), BG)
    d = ImageDraw.Draw(img)
    motif(d, 48, 96, 416, 248)
    font = ImageFont.truetype(FONT, 68)
    d.text((256, 420), "Kolibration", font=font, fill=(235, 235, 235), anchor="mm")
    img.save(path, optimize=True)


def fanart(path):
    img = Image.new("RGB", (1920, 1080), BG)
    d = ImageDraw.Draw(img)
    motif(d, 360, 220, 1200, 520)
    d.text((960, 860), "Kolibration", font=ImageFont.truetype(FONT, 110), fill=(235, 235, 235), anchor="mm")
    d.text((960, 960), "TV calibration with verified test patterns", font=ImageFont.truetype(FONT, 40),
           fill=(150, 150, 150), anchor="mm")
    img.save(path, quality=90, optimize=True)


def main():
    for folder in (os.path.join(ROOT, "plugin.video.kolibration", "resources"),
                   os.path.join(ROOT, "repository.kolibration")):
        icon(os.path.join(folder, "icon.png"))
        fanart(os.path.join(folder, "fanart.jpg"))
        print("artwork written to", os.path.relpath(folder, ROOT))


if __name__ == "__main__":
    main()
