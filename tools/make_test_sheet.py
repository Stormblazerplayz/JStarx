#!/usr/bin/env python3
"""Put the pictures of a test in the emulated Jetson on one sheet: python3 tools/make_test_sheet.py test-out/run3"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "layer", "assets", "fonts")
SHOTS = [("boot-screen.png", "Starting"), ("welcome.png", "The first start"), ("desktop.png", "The desk"),
         ("every-tool.png", "Every tool"), ("start.png", "Start"), ("firefox.png", "Firefox"),
         ("after-repair.png", "Repaired: the desk had stopped three times"), ("after-fallback.png", "Repaired: a new system did not start")]
MAT, LINE, PAPER, INK = "#1d5850", "#2c6a61", "#fbfbf7", "#14181a"


def main(folder):
    shots = [(os.path.join(folder, f), t) for f, t in SHOTS if os.path.exists(os.path.join(folder, f))]
    if not shots:
        sys.exit("no pictures found in " + folder)
    w, h, pad, label, top = 640, 360, 36, 38, 92
    cols = 2
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, rows * (h + label + pad) + top), MAT)
    d = ImageDraw.Draw(sheet)
    for x in range(0, sheet.width, 24):
        d.line((x, 0, x, sheet.height), fill=LINE)
    for y in range(0, sheet.height, 24):
        d.line((0, y, sheet.width, y), fill=LINE)
    font = ImageFont.truetype(os.path.join(FONTS, "BarlowSemiCondensed-SemiBold.ttf"), 24)
    big = ImageFont.truetype(os.path.join(FONTS, "BarlowSemiCondensed-Bold.ttf"), 34)
    title = "JStarx in an emulated Jetson"
    d.rectangle((pad, 22, pad + d.textlength(title, font=big) + 36, 22 + 50), fill=INK)
    d.text((pad + 18, 25), title, fill=PAPER, font=big)
    for i, (path, name) in enumerate(shots):
        x = pad + (i % cols) * (w + pad)
        y = top + (i // cols) * (h + label + pad)
        d.rectangle((x - 2, y, x + w + 1, y + label + h + 1), fill=PAPER, outline=INK, width=2)
        d.text((x + 12, y + 4), name, fill=INK, font=font)
        sheet.paste(Image.open(path).convert("RGB").resize((w, h), Image.LANCZOS), (x, y + label))
    out = os.path.join(folder, "jstarx-screens.png")
    sheet.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test-out/run3")
