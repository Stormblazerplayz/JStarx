"""Shared drawing helpers for the redesign concepts: line glyphs, illustrated app icons and layout."""
import math

# ------------------------------------------------------------------------------- small line glyphs
GLYPHS = {
    "wifi": '<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.5a9.5 9.5 0 0 1 13 0M8.7 16a5 5 0 0 1 6.6 0"/><circle cx="12" cy="19.5" r="1"/>',
    "volume": '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4zM15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    "power": '<path d="M12 3v8M6.2 6.8a8 8 0 1 0 11.6 0"/>',
    "battery": '<rect x="3" y="7" width="16" height="10" rx="2"/><path d="M21 10v4M6 10v4M9 10v4M12 10v4"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
    "back": '<path d="M15 5l-7 7 7 7"/>', "next": '<path d="M9 5l7 7-7 7"/>',
    "pause": '<path d="M8 5v14M16 5v14"/>', "check": '<path d="M4 12l5 5L20 6"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    "screen": '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M9 21h6M12 17v4"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9.5 2.5v3.5M14.5 2.5v3.5M9.5 18v3.5M14.5 18v3.5M2.5 9.5H6M2.5 14.5H6M18 9.5h3.5M18 14.5h3.5"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    "brush": '<path d="M14 4l6 6-8 8-6-6z"/><path d="M6 12c-3 2-1 5-3 8 4 0 6-1 7-4"/>',
}


def icon(name, size=24, color="currentColor", width=1.8):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round" style="flex:none">{GLYPHS[name]}</svg>')


# ------------------------------------------------------------------------------- illustrated app icons
APPS = (("files", "Files"), ("web", "Web"), ("terminal", "Terminal"), ("code", "Code"), ("spark", "Spark"), ("chat", "Claude"),
        ("games", "Games"), ("store", "Store"), ("music", "Music"), ("paint", "Paint"), ("camera", "Camera"), ("clock", "Clock"),
        ("calc", "Calculator"), ("photo", "Photos"), ("notes", "Notes"), ("settings", "Settings"))


def _star(cx, cy, r, fill):
    return f'<path d="M{cx} {cy - r}Q{cx} {cy} {cx + r} {cy}Q{cx} {cy} {cx} {cy + r}Q{cx} {cy} {cx - r} {cy}Q{cx} {cy} {cx} {cy - r}z" fill="{fill}"/>'


def art(name, size, main, dark, light, accent):
    """An app icon drawn from flat shapes, in four colours so every concept can restyle it."""
    s = ""
    if name == "files":
        s = (f'<path d="M6 14h19l6 7h27v33H6z" fill="{dark}"/><rect x="13" y="17" width="36" height="26" rx="2" fill="{light}" transform="rotate(-5 31 30)"/>'
             f'<rect x="16" y="22" width="36" height="26" rx="2" fill="#fff"/><path d="M22 29h22M22 34h16" stroke="{dark}" stroke-width="2"/>'
             f'<path d="M4 29h56l-4 27H8z" fill="{main}"/><rect x="24" y="40" width="16" height="6" rx="2" fill="{accent}"/>')
    elif name == "web":
        s = (f'<circle cx="32" cy="32" r="26" fill="{main}"/><path d="M14 16c8-2 14 1 13 7s-9 5-8 12-7 7-12 1c-2-8 1-16 7-20zM38 34c8-3 16 1 15 8s-8 14-13 13-2-7-4-11-3-8 2-10z" fill="{accent}"/>'
             f'<path d="M6 32h52M32 6c11 12 11 40 0 52M32 6c-11 12-11 40 0 52" stroke="{light}" stroke-width="2" fill="none"/>')
    elif name == "terminal":
        s = (f'<rect x="5" y="9" width="54" height="46" rx="6" fill="{dark}"/><path d="M5 15a6 6 0 0 1 6-6h42a6 6 0 0 1 6 6v4H5z" fill="{light}"/>'
             f'<circle cx="11" cy="14" r="2" fill="{accent}"/><circle cx="18" cy="14" r="2" fill="{main}"/>'
             f'<path d="M14 29l9 7-9 7" stroke="{accent}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
             f'<path d="M29 44h19" stroke="{light}" stroke-width="5" stroke-linecap="round"/>')
    elif name == "code":
        s = f'<rect x="7" y="7" width="50" height="50" rx="7" fill="{dark}"/>'
        for y, x, w, c in ((17, 14, 16, accent), (17, 34, 14, light), (26, 20, 26, main), (35, 20, 12, light), (35, 36, 14, accent), (44, 14, 20, main)):
            s += f'<rect x="{x}" y="{y}" width="{w}" height="5" rx="2.5" fill="{c}"/>'
    elif name == "spark":
        s = _star(28, 34, 26, main) + _star(28, 34, 12, light) + _star(50, 14, 11, accent) + _star(52, 50, 7, dark)
    elif name == "chat":
        s = (f'<path d="M5 11h38a5 5 0 0 1 5 5v20a5 5 0 0 1-5 5H22l-11 9v-9H10a5 5 0 0 1-5-5V16a5 5 0 0 1 5-5z" fill="{main}"/>'
             f'<path d="M27 27h28a4 4 0 0 1 4 4v15a4 4 0 0 1-4 4h-3v7l-9-7H27a4 4 0 0 1-4-4V31a4 4 0 0 1 4-4z" fill="{light}" stroke="{dark}" stroke-width="2"/>'
             + "".join(f'<circle cx="{x}" cy="39" r="3" fill="{dark}"/>' for x in (32, 41, 50)))
    elif name == "games":
        s = (f'<path d="M18 16h28c10 0 16 12 16 26 0 9-8 12-13 5l-5-7H20l-5 7C10 54 2 51 2 42c0-14 6-26 16-26z" fill="{main}"/>'
             f'<path d="M16 22h6v6h6v6h-6v6h-6v-6h-6v-6h6z" fill="{dark}"/><circle cx="45" cy="25" r="4.5" fill="{accent}"/>'
             f'<circle cx="52" cy="33" r="4.5" fill="{light}"/>')
    elif name == "store":
        s = (f'<path d="M22 22v-6a10 10 0 0 1 20 0v6" stroke="{dark}" stroke-width="5" fill="none"/><path d="M9 20h46l-4 38H13z" fill="{main}"/>'
             f'<path d="M9 20h46l-1 8H10z" fill="{accent}"/>' + _star(32, 43, 12, light))
    elif name == "music":
        s = (f'<circle cx="28" cy="34" r="25" fill="{dark}"/>' + "".join(f'<circle cx="28" cy="34" r="{r}" fill="none" stroke="{light}" stroke-opacity=".35"/>' for r in (21, 17, 13))
             + f'<circle cx="28" cy="34" r="9" fill="{accent}"/><circle cx="28" cy="34" r="2" fill="{dark}"/>'
             f'<path d="M45 8v27" stroke="{main}" stroke-width="5"/><path d="M45 6l15 5v9l-15-5z" fill="{main}"/><ellipse cx="40" cy="37" rx="8" ry="6" fill="{main}"/>')
    elif name == "paint":
        s = (f'<path d="M31 8c17 0 29 10 29 23 0 9-8 10-14 9-7-1-7 5-4 9 3 5-1 9-9 9C17 58 4 47 4 33S15 8 31 8z" fill="{light}" stroke="{dark}" stroke-width="2"/>'
             + "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="{c}"/>' for x, y, c in ((18, 24, accent), (31, 18, main), (45, 23, dark), (15, 39, main), (26, 47, accent)))
             + f'<path d="M36 40L56 6l5 3-20 34z" fill="{dark}"/><path d="M36 40l5 3-3 8-6 2z" fill="{accent}"/>')
    elif name == "camera":
        s = (f'<path d="M20 12h20l5 8h14v35H5V20h10z" fill="{main}"/><rect x="5" y="26" width="54" height="7" fill="{dark}"/>'
             f'<circle cx="32" cy="38" r="15" fill="{light}"/><circle cx="32" cy="38" r="10" fill="{dark}"/><circle cx="28" cy="34" r="3" fill="#fff"/>'
             f'<rect x="47" y="23" width="8" height="5" rx="1" fill="{accent}"/>')
    elif name == "clock":
        s = f'<circle cx="32" cy="32" r="28" fill="{main}"/><circle cx="32" cy="32" r="22" fill="{light}"/>'
        for i in range(12):
            a = math.radians(i * 30)
            s += f'<path d="M{32 + 18 * math.cos(a):.1f} {32 + 18 * math.sin(a):.1f}L{32 + 21 * math.cos(a):.1f} {32 + 21 * math.sin(a):.1f}" stroke="{dark}" stroke-width="2"/>'
        s += f'<path d="M32 17v15l11 7" stroke="{dark}" stroke-width="4" fill="none" stroke-linecap="round"/><circle cx="32" cy="32" r="3.5" fill="{accent}"/>'
    elif name == "calc":
        s = f'<rect x="11" y="5" width="42" height="54" rx="6" fill="{dark}"/><rect x="16" y="11" width="32" height="13" rx="2" fill="{light}"/>'
        s += f'<path d="M36 17h8" stroke="{dark}" stroke-width="3"/>'
        for row in range(3):
            for col in range(3):
                s += f'<rect x="{16 + col * 11.5}" y="{29 + row * 9.5}" width="9" height="7" rx="1.5" fill="{accent if col == 2 else main}"/>'
    elif name == "photo":
        s = (f'<rect x="5" y="9" width="54" height="46" rx="4" fill="#fff" stroke="{dark}" stroke-width="2"/><rect x="10" y="14" width="44" height="36" fill="{light}"/>'
             f'<circle cx="43" cy="24" r="6" fill="{accent}"/><path d="M10 50l14-22 12 17 7-8 11 13z" fill="{main}"/><path d="M10 50l14-10 12 10z" fill="{dark}"/>')
    elif name == "notes":
        s = (f'<rect x="10" y="7" width="44" height="52" rx="3" fill="{light}" stroke="{dark}" stroke-width="2"/><rect x="10" y="7" width="44" height="13" fill="{main}"/>'
             + "".join(f'<circle cx="{x}" cy="8" r="3" fill="{dark}"/>' for x in (19, 32, 45))
             + "".join(f'<path d="M17 {y}h{w}" stroke="{dark}" stroke-width="2.5"/>' for y, w in ((29, 30), (37, 24), (45, 28)))
             + f'<path d="M44 54l13-18 5 4-13 17-6 3z" fill="{accent}"/>')
    elif name == "settings":
        for i in range(8):
            s += f'<rect x="27" y="3" width="10" height="14" rx="3" fill="{main}" transform="rotate({i * 45} 32 32)"/>'
        s += f'<circle cx="32" cy="32" r="21" fill="{main}"/><circle cx="32" cy="32" r="12" fill="{light}"/><circle cx="32" cy="32" r="5" fill="{accent}"/>'
    return f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" style="flex:none">{s}</svg>'


# ------------------------------------------------------------------------------- layout
def page(css, body):
    return ("<!doctype html><meta charset=utf-8><style>__FONTS__"
            "*{box-sizing:border-box;margin:0;padding:0}body{width:1920px;height:1080px;overflow:hidden;position:relative}"
            ".a{position:absolute}.row{display:flex;align-items:center}.col{display:flex;flex-direction:column}"
            f"{css}</style><body>{body}")


def at(x, y, w, h, inner="", cls="", style=""):
    return f'<div class="a {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;{style}">{inner}</div>'
