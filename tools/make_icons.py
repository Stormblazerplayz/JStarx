#!/usr/bin/env python3
"""Draw the JStarx app icons: flat objects from a workshop, with an ink outline and no background tile.

Each icon is a real thing you could pick up (a toolbox, a cassette, a desk globe), drawn on a 128x128 grid
in the colours of the Bench look (layer/web/common/theme.css).
Usage: python3 tools/make_icons.py   ->  layer/web/icons/*.svg and layer/store/apps/*/icon.svg
"""
import math
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "layer", "web", "icons")
STORE = os.path.join(ROOT, "layer", "store", "apps")

INK, PAPER, YELLOW, RED, GREEN, BLUE = "#14181a", "#fbfbf7", "#ffc52e", "#d6402b", "#41c26b", "#2f6fd6"
STEEL, STEEL2, DARK, KRAFT, KRAFT2, FOLDER = "#cfd3d5", "#9aa3a6", "#242c2f", "#dcb37c", "#c08d4f", "#ecd3a0"
CLAY, GOLD, SKY = "#d97757", "#dd9a12", "#bfd6f4"


def shape(d, fill="none", width=5, stroke=INK, extra=""):
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" '
            f'stroke-linecap="round" {extra}/>')


def flat(d, fill):
    return f'<path d="{d}" fill="{fill}"/>'


def line(d, color=INK, width=5, extra=""):
    return shape(d, "none", width, color, extra)


def circle(x, y, r, fill, width=5, stroke=INK):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{width}"/>' if width else "/>")


def box(x, y, w, h, fill, width=5, r=0, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"'
            + (f' stroke="{INK}" stroke-width="{width}" stroke-linejoin="round"' if width else "") + f" {extra}/>")


def turned(body, angle, x=64, y=64):
    return f'<g transform="rotate({angle} {x} {y})">{body}</g>'


def gear(cx, cy, outer, inner, teeth, fill, hole):
    pts, step = [], 2 * math.pi / teeth
    for i in range(teeth):
        a = i * step
        for part, r in ((-.34, inner), (-.2, outer), (.2, outer), (.34, inner)):
            pts.append(f"{cx + r * math.cos(a + part * step):.1f} {cy + r * math.sin(a + part * step):.1f}")
    return shape("M" + "L".join(pts) + "z", fill) + circle(cx, cy, hole, PAPER)


def folded_star(cx, cy, r, light=YELLOW, dark=GOLD, width=5, outline=INK):
    """The JStarx star, folded out of paper: every point has a light and a dark side."""
    k = r * .13
    points = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    out = ""
    for i, (px, py) in enumerate(points):
        nx, ny = points[(i + 1) % 4]
        ax, ay, bx, by = cx + px * r, cy + py * r, cx + nx * r, cy + ny * r
        mx, my = cx + (px + nx) * k, cy + (py + ny) * k          # where the curve turns
        hx, hy = (ax + 2 * mx + bx) / 4, (ay + 2 * my + by) / 4  # halfway along the curve
        # the curve is split in two at its middle, so each half gets its own side of the fold
        c1x, c1y, c2x, c2y = (ax + mx) / 2, (ay + my) / 2, (mx + bx) / 2, (my + by) / 2
        out += flat(f"M{cx:.1f} {cy:.1f}L{ax:.1f} {ay:.1f}Q{c1x:.1f} {c1y:.1f} {hx:.1f} {hy:.1f}z", dark)
        out += flat(f"M{cx:.1f} {cy:.1f}L{hx:.1f} {hy:.1f}Q{c2x:.1f} {c2y:.1f} {bx:.1f} {by:.1f}z", light)
    return out + (shape(star_path(cx, cy, r), "none", width, outline) if width else "")


def star_path(cx, cy, r):
    k = r * .13
    return (f"M{cx:.1f} {cy - r:.1f}Q{cx + k:.1f} {cy - k:.1f} {cx + r:.1f} {cy:.1f}Q{cx + k:.1f} {cy + k:.1f} {cx:.1f} {cy + r:.1f}"
            f"Q{cx - k:.1f} {cy + k:.1f} {cx - r:.1f} {cy:.1f}Q{cx - k:.1f} {cy - k:.1f} {cx:.1f} {cy - r:.1f}z")


def burst(cx, cy, outer, inner, points, turn=0.0):
    pts = []
    for i in range(points * 2):
        a = turn + i * math.pi / points
        r = (outer if i % 4 == 0 else outer * .86) if i % 2 == 0 else inner
        pts.append(f"{cx + r * math.sin(a):.1f} {cy - r * math.cos(a):.1f}")
    return "M" + "L".join(pts) + "z"


def lines(rows, color=INK, width=5):
    return "".join(line(f"M{x} {y}h{w}", color, width) for x, y, w in rows)


def nut(cx, cy, r, turn=0):
    pts = [f"{cx + r * math.cos(turn + i * math.pi / 3):.1f} {cy + r * math.sin(turn + i * math.pi / 3):.1f}" for i in range(6)]
    return shape("M" + "L".join(pts) + "z", STEEL) + circle(cx, cy, r * .42, DARK, 4)


def bolt(x, y, angle):
    return turned(shape(f"M{x - 12} {y - 20}h24v13h-7v23l-5 6-5-6v-23h-7z", STEEL, 4.5)
                  + line(f"M{x - 5} {y}l10 4M{x - 5} {y + 8}l10 4", STEEL2, 3), angle, x, y)


ICONS = {
    "settings": gear(52, 54, 44, 33, 9, STEEL, 13) + gear(96, 96, 26, 18, 8, YELLOW, 6.5),
    "store": (shape("M44 46v-12a20 20 0 0 1 40 0v12", "none", 6) + shape("M22 42h84l-7 74H29z", KRAFT)
              + flat("M24.6 44.500h79l-1 11h-77z", KRAFT2) + line("M22 42h84l-7 74H29z") + folded_star(64, 84, 25, "#f0604a", "#b32f1d", 4)),
    "ai": (line("M64 36V20", INK, 6) + circle(64, 16, 9, RED) + box(8, 58, 14, 26, BLUE, 5) + box(106, 58, 14, 26, BLUE, 5)
           + box(20, 36, 88, 76, STEEL, 5, 10) + box(32, 48, 64, 34, DARK, 5, 5) + circle(50, 65, 8, YELLOW, 0) + circle(78, 65, 8, YELLOW, 0)
           + line("M46 97h36", INK, 5) + line("M55 92v10M64 92v10M73 92v10", INK, 4)),
    "spark": (shape(burst(64, 65, 59, 38, 9, .12), YELLOW) + f'<ellipse cx="51" cy="60" rx="6" ry="8.500" fill="{INK}"/>'
              f'<ellipse cx="77" cy="60" rx="6" ry="8.500" fill="{INK}"/>' + circle(53, 57, 2.2, PAPER, 0) + circle(79, 57, 2.2, PAPER, 0)
              + shape("M50 76q14 14 28 0z", RED, 4.5)),
    "claude": (shape("M20 18h88a8 8 0 0 1 8 8v56a8 8 0 0 1-8 8H66L40 113V90H20a8 8 0 0 1-8-8V26a8 8 0 0 1 8-8z", CLAY)
               + lines([(32, 42, 64), (32, 62, 42)], PAPER, 8)),
    "terminal": (shape("M52 94h24v14H52z", STEEL) + shape("M34 108h60v8H34z", STEEL) + box(10, 14, 108, 82, STEEL, 5, 7)
                 + box(20, 24, 88, 62, DARK, 5, 3) + line("M33 42l15 12-15 12", YELLOW, 8) + line("M57 70h26", PAPER, 8)),
    "files": (shape("M14 30h34l10 12h56v66H14z", KRAFT2) + turned(box(24, 24, 74, 60, PAPER), -5) + lines([(36, 40, 44), (35, 52, 50)], STEEL2, 4)
              + shape("M8 58h112l-9 52H17z", FOLDER) + box(46, 76, 36, 14, INK, 0)),
    "notes": (box(18, 20, 76, 94, YELLOW) + box(18, 20, 76, 16, INK, 0) + line("M32 14v14M48 14v14M64 14v14M80 14v14", STEEL, 5)
              + lines([(32, 54, 48), (32, 70, 48), (32, 86, 30)]) + turned(shape("M62 79h44v16H62z", GREEN) + shape("M106 79l16 8-16 8z", FOLDER)
                                                                           + flat("M115 83.500l7 3.500-7 3.500z", INK) + shape("M50 79h12v16H50z", RED), 128, 88, 87)),
    "paint": (shape("M62 20c30 0 52 18 52 42 0 16-14 19-25 17-12-2-13 9-8 16 5 8-1 17-17 17C34 112 12 92 12 66S34 20 62 20z", KRAFT)
              + circle(40, 50, 9, RED, 4) + circle(64, 40, 9, BLUE, 4) + circle(89, 52, 9, GREEN, 4) + circle(36, 77, 9, YELLOW, 4)
              + turned(shape("M58 68h54v9H58z", RED, 4.5) + shape("M44 66h14v13H44z", STEEL, 4.5) + shape("M44 66c-10 0-16 4-22 6.500 6 2.500 12 6.500 22 6.500z", INK, 3), -48, 74, 72)),
    "calc": (box(24, 10, 80, 108, DARK, 5, 7) + box(34, 20, 60, 24, "#cfe0c4", 4.5) + line("M58 26v12M67 26h11v6H67v6h11", INK, 4)
             + "".join(box(34 + c * 22, 54 + r * 19, 16, 13, YELLOW if c == 2 else PAPER, 3.5) for r in range(3) for c in range(3))),
    "clock": (line("M38 104l-8 12M90 104l8 12", INK, 8) + shape("M22 46A22 22 0 0 1 54 20z", YELLOW) + shape("M106 46A22 22 0 0 0 74 20z", YELLOW)
              + circle(64, 70, 42, RED) + circle(64, 70, 30, PAPER, 4) + line("M64 50v20l14 9", INK, 6)
              + line("M64 44v3M64 93v3M38 70h3M87 70h3", INK, 4)),
    "music": (box(8, 24, 112, 80, BLUE, 5, 6) + box(20, 34, 88, 42, PAPER, 4.5) + flat("M22 36h84v8H22z", RED) + box(34, 50, 60, 20, DARK, 4, 10)
              + circle(47, 60, 6, PAPER, 0) + circle(81, 60, 6, PAPER, 0) + shape("M34 104l6-16h48l6 16z", STEEL)),
    "code": (box(12, 14, 104, 100, DARK, 5, 7) + "".join(box(x, y, w, 9, c, 0, 4.5) for x, y, w, c in (
        (26, 30, 30, RED), (62, 30, 34, PAPER), (38, 47, 52, YELLOW), (38, 64, 24, PAPER), (68, 64, 30, GREEN), (38, 81, 40, SKY), (26, 96, 22, RED)))),
    "torch": (shape("M66 8c4 20 34 32 34 64a36 36 0 0 1-72 0c0-18 10-26 14-38 6 4 10 10 11 16 9-10 14-24 13-42z", RED)
              + shape("M65 54c3 12 17 18 17 35a18 18 0 0 1-36 0c0-13 12-19 19-35z", YELLOW, 4.5) + shape("M40 110h48v10H40z", STEEL)),
    "image": turned(box(16, 12, 96, 104, PAPER) + box(26, 22, 76, 66, SKY, 4.5) + circle(82, 40, 9, YELLOW, 4)
                    + shape("M26 88l24-34 18 24 11-13 23 23z", GREEN, 4.5), -5),
    "video": (box(12, 52, 104, 62, DARK, 5, 3) + turned(box(12, 32, 104, 20, PAPER, 5, 2) + "".join(flat(f"M{20 + i * 26} 34h13l-12 16h-13z", INK) for i in range(4))
                                                        + line("M12 32h104v20H12z"), -9, 14, 50) + shape("M54 66l28 17-28 17z", YELLOW, 4.5)),
    "globe": ('<clipPath id="g"><circle cx="60" cy="54" r="40"/></clipPath>' + line("M88 12A51 51 0 0 1 74 103", INK, 13) + line("M88 12A51 51 0 0 1 74 103", STEEL, 5)
              + circle(60, 54, 40, BLUE) + '<g clip-path="url(#g)">' + shape("M30 26c14-10 28-6 27 6s-16 9-15 21-13 15-22 4c-5-14 0-24 10-31z", GREEN, 4)
              + shape("M70 52c12-6 27 0 26 12s-13 24-22 23-4-12-8-20-5-11 4-15z", GREEN, 4) + "</g>" + line("M60 14a40 40 0 1 0 .1 0z")
              + shape("M62 100h16v10H62z", STEEL) + shape("M42 110h58v9H42z", STEEL)),
    "repair": (turned(shape("M88 2a17 17 0 0 0-14 24L50 62l14 9 24-36a17 17 0 0 0 16-24l-9 12-11-7z", STEEL), 8, 74, 40)
               + shape("M42 56V42a6 6 0 0 1 6-6h20a6 6 0 0 1 6 6v14", "none", 7) + box(8, 56, 112, 56, RED, 5, 4) + line("M8 76h112")
               + box(26, 68, 14, 18, YELLOW, 4.5) + box(88, 68, 14, 18, YELLOW, 4.5)),
    "box": (shape("M14 46h100v68H14z", KRAFT) + shape("M14 46l14-24h72l14 24z", FOLDER) + shape("M54 22h20l4 24v24H50V46z", PAPER, 4.5)
            + line("M50 46h28", INK, 4) + line("M26 98h22M26 88h14", INK, 4)),
    "snake": (line("M16 92c0-22 30-26 34-6s30 20 34-4-6-32-20-36", INK, 23) + line("M16 92c0-22 30-26 34-6s30 20 34-4-6-32-20-36", GREEN, 13)
              + shape("M10 92h12v16H10z", STEEL, 4.5) + shape("M36 30a20 20 0 0 1 20-16h20a14 14 0 0 1 14 14v8a18 18 0 0 1-18 18H56a22 22 0 0 1-20-24z", GREEN)
              + circle(62, 27, 6.500, PAPER, 4) + circle(63, 27, 2.4, INK, 0) + line("M36 38l-14 4M22 42l-8-4M22 42l-6 7", RED, 4.5)
              + circle(106, 30, 9, RED, 4.5) + line("M106 39v12", STEEL2, 4)),
    "dodge": (bolt(30, 34, 20) + bolt(98, 30, -24) + box(34, 66, 12, 20, DARK, 4, 3) + box(82, 66, 12, 20, DARK, 4, 3) + box(34, 96, 12, 20, DARK, 4, 3)
              + box(82, 96, 12, 20, DARK, 4, 3) + shape("M52 54h24l8 12v50H44V66z", BLUE) + box(52, 72, 24, 15, SKY, 4.5) + circle(55, 61, 4, YELLOW, 3)
              + circle(73, 61, 4, YELLOW, 3) + line("M54 100h20", PAPER, 5)),
    "breaker": ("".join(box(x, y, w, 17, c, 5) for x, y, w, c in ((8, 14, 34, RED), (46, 14, 34, YELLOW), (84, 14, 36, BLUE), (26, 36, 34, GREEN), (64, 36, 34, RED)))
                + circle(74, 76, 10, STEEL) + box(24, 100, 76, 15, FOLDER, 5) + line("M36 101v6M48 101v8M60 101v6M72 101v8M84 101v6", INK, 3.5)),
}


def logo():
    """The app badge: the folded star on a square of black label tape, with a small one beside it."""
    return box(6, 6, 116, 116, INK, 0) + folded_star(58, 70, 46, width=0) + folded_star(98, 29, 15, PAPER, STEEL2, 0)


def svg(body, size=128):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="{size}" height="{size}">{body}</svg>\n'


def main():
    os.makedirs(OUT, exist_ok=True)
    drawings = dict(ICONS, jstarx=logo(), **{"jstarx-mark": folded_star(64, 64, 58, width=6)})
    for name, body in drawings.items():
        with open(os.path.join(OUT, f"{name}.svg"), "w") as f:
            f.write(svg(body))
    for app in sorted(os.listdir(STORE)):                       # Notes, Paint, Calculator and Clock carry their own copy
        if app in ICONS and os.path.isdir(os.path.join(STORE, app)):
            with open(os.path.join(STORE, app, "icon.svg"), "w") as f:
                f.write(svg(ICONS[app]))
    logos = os.path.join(ROOT, "logos")
    with open(os.path.join(logos, "jstarx-logo.svg"), "w") as f:
        f.write(svg(logo(), 512))
    with open(os.path.join(logos, "jstarx-mark.svg"), "w") as f:
        f.write(svg(folded_star(64, 64, 58, width=6), 512))
    print("wrote", len(drawings), "icons to", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
