#!/usr/bin/env python3
"""Draws the JStarx redesign concepts: three looks, each with a lock screen, desktop, app menu and settings.

    python3 make.py

Needs Node with Playwright (for Chromium) and npm (it downloads the free fonts it uses).
Everything is flat colour: no blur and no glow, so it is also cheap to draw on a Jetson Nano.
"""
import os
import pathlib
import subprocess
import tarfile
import tempfile

import bench
import console
import skyline

HERE = pathlib.Path(__file__).resolve().parent
FONTS = {"Barlow": "barlow-semi-condensed", "Archivo": "archivo", "Bricolage": "bricolage-grotesque",
         "Figtree": "figtree", "Mono": "jetbrains-mono"}

CONCEPTS = (("1-bench", bench), ("2-console", console), ("3-skyline", skyline))

# Node's Playwright (with its Chromium) takes the pictures
SHOOT = """
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const files = process.argv.slice(2);
  for (let i = 0; i < files.length; i += 2) {
    await page.goto('file://' + files[i]);
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: files[i + 1] });
    console.log('saved', files[i + 1]);
  }
  await browser.close();
})();
"""


def font_faces(folder):
    """Download the fonts from npm and write the @font-face rules for them."""
    css = ""
    for family, package in FONTS.items():
        name = subprocess.run(["npm", "pack", "--silent", f"@fontsource/{package}@5"], cwd=folder, check=True,
                              capture_output=True, text=True).stdout.strip().splitlines()[-1]
        out = folder / package
        with tarfile.open(folder / name) as tar:
            tar.extractall(out, filter="data")
        for weight in (400, 500, 600, 700, 800):
            f = out / "package" / "files" / f"{package}-latin-{weight}-normal.woff2"
            if f.exists():
                css += f"@font-face{{font-family:{family};font-weight:{weight};src:url(file://{f})}}"
    return css


def main():
    env = dict(os.environ)
    env.setdefault("NODE_PATH", subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        faces = font_faces(tmp)
        shoot = tmp / "shoot.js"
        shoot.write_text(SHOOT)
        args = []
        for name, concept in CONCEPTS:
            for screen, draw in concept.SCREENS:
                html = tmp / f"{name}-{screen}.html"
                html.write_text(draw().replace("__FONTS__", faces))
                args += [str(html), str(HERE / f"{name}-{screen}.png")]
        subprocess.run(["node", str(shoot), *args], check=True, env=env)
        # one overview picture per concept: the four screens side by side
        for name, concept in CONCEPTS:
            cells = "".join(f'<img src="file://{HERE / f"{name}-{screen}.png"}">' for screen, _ in concept.SCREENS)
            html = tmp / f"{name}-overview.html"
            html.write_text("<!doctype html><style>body{margin:0;background:#000;display:grid;grid-template-columns:954px 954px;gap:12px}"
                            f"img{{width:954px;height:534px}}</style>{cells}")
            subprocess.run(["node", str(shoot), str(html), str(HERE / f"{name}-overview.png")], check=True, env=env)


if __name__ == "__main__":
    main()
