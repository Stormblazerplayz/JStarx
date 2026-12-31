"""Concept 3, Skyline: a travel-poster world in flat colour, with friendly windows and a dock."""
from art import APPS, art, at, icon, page

NIGHT, CREAM, SUN, CORAL, MINT, LILAC, VIOLET = "#20224a", "#fff9f0", "#ffcb52", "#e8455f", "#8fe0c4", "#c9b6f5", "#7b4fd6"
TILE = {"files": "#f29e1f", "web": "#2f7de1", "spark": "#7b4fd6", "chat": "#d9632f", "games": "#e8455f", "store": "#149e83",
        "settings": "#5a5f7d", "terminal": "#20224a", "paint": "#d6409f", "music": "#ef6a3a", "code": "#3b5bdb", "camera": "#0f7c9a",
        "clock": "#8a5a44", "calc": "#2f9e44", "photo": "#c2860a", "notes": "#4c6ef5"}
# wallpaper colour sets: five sky bands, sun, far hills, near hills, front
SCENES = {
    "Dusk": ("#232a6b", "#39378a", "#6a449b", "#b4568f", "#ee7570", "#f99b5c", "#ffcb52", "#4a3f8c", "#1d6f7a", "#0f3f52"),
    "Morning": ("#5aa9e6", "#7fc0ee", "#a8d5f2", "#cfe8f3", "#fbe3c6", "#ffd1a1", "#fff1a8", "#6d8fc7", "#3f9b7a", "#22705a"),
    "Desert": ("#3b2a5a", "#7a3b69", "#b84e62", "#e0704f", "#f29a4a", "#f9c15c", "#fff0c2", "#9a4a3c", "#6e3230", "#471f26"),
    "Deep sea": ("#06263f", "#093957", "#0d4f6d", "#136a82", "#1f8793", "#35a7a0", "#c9f2df", "#0e5c66", "#0a434e", "#062b35"),
}

CSS = """
body{font-family:Figtree;color:#20224a;background:#232a6b}
h1,h2,h3,.disp{font-family:Bricolage}
.win{background:#fff9f0;border-radius:22px;overflow:hidden;box-shadow:0 26px 40px -22px rgba(10,8,40,.75)}
.bar{height:56px;display:flex;align-items:center;gap:12px;padding:0 20px;font-family:Bricolage;font-weight:700;font-size:20px}
.bar .b{margin-left:auto;display:flex;gap:8px}.bar .b i{width:26px;height:26px;border-radius:9px;background:rgba(32,34,74,.16);display:block}
.card{background:#fff9f0;border-radius:22px;box-shadow:0 22px 34px -18px rgba(5,10,30,.8)}
"""


def tile(name, size):
    return (f'<div class="row" style="justify-content:center;flex:none;width:{size}px;height:{size}px;border-radius:{size * .28:.0f}px;background:{TILE[name]}">'
            f'{art(name, int(size * .72), "#ffd36b" if name != "games" else "#fff", NIGHT, CREAM, MINT)}</div>')


def landscape(scene="Dusk", w=1920, h=1080):
    c = SCENES[scene]
    s = f'<svg width="{w}" height="{h}" viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice">'
    for y, col in zip((0, 210, 360, 480, 580, 660), c[:6]):
        s += f'<rect y="{y}" width="1920" height="{1080 - y}" fill="{col}"/>'
    for x, y, r in ((140, 90, 9), (420, 180, 6), (760, 66, 7), (1120, 150, 5), (1500, 78, 8), (1810, 210, 6), (990, 260, 5), (260, 300, 5), (620, 130, 4), (1330, 250, 4)):
        s += f'<path d="M{x} {y - r}Q{x} {y} {x + r} {y}Q{x} {y} {x} {y + r}Q{x} {y} {x - r} {y}Q{x} {y} {x} {y - r}z" fill="#fff6d8"/>'
    s += f'<circle cx="1420" cy="560" r="200" fill="{c[6]}"/>'
    for y, hh in ((604, 8), (640, 12), (684, 16)):
        s += f'<rect x="1200" y="{y}" width="440" height="{hh}" fill="{c[5]}"/>'
    s += "".join(f'<path d="M{x} {y}h90a18 18 0 0 0-22-20 30 30 0 0 0-54 4 18 18 0 0 0-14 16z" fill="{c[3]}"/>' for x, y in ((180, 430), (600, 300), (1650, 420)))
    s += f'<path d="M0 760L260 520 470 700 700 470 980 760 1180 640 1360 760 1600 560 1920 800V1080H0z" fill="{c[7]}"/>'
    s += f'<path d="M260 520l-44 40 26-6 22 18 18-18 24 8zM700 470l-50 52 30-8 24 22 20-22 30 12zM1600 560l-44 34 28-4 20 16 18-14 26 8z" fill="{CREAM}"/>'
    s += f'<path d="M0 860L220 700 480 850 780 660 1080 870 1420 720 1680 860 1920 740V1080H0z" fill="{c[8]}"/>'
    s += f'<path d="M0 950C300 870 520 1000 860 940S1500 860 1920 940V1080H0z" fill="{c[9]}"/>'
    for x, y in ((90, 980), (150, 992), (196, 972), (1700, 978), (1760, 990), (1830, 966), (1872, 996)):
        s += f'<path d="M{x} {y}l26-74 26 74z" fill="#0a2b3a"/><rect x="{x + 22}" y="{y}" width="8" height="14" fill="#0a2b3a"/>'
    s += f'<path d="M1010 938h120l-20 26h-80z" fill="{CREAM}"/><path d="M1064 868v66h-44zM1074 878l36 56h-36z" fill="{CORAL}"/>'
    return s + "</svg>"


def win(x, y, w, h, title, color, glyph, inner):
    return at(x, y, w, h, f'<div class="bar" style="background:{color}">{art(glyph, 30, NIGHT, NIGHT, CREAM, CORAL)}{title}<span class="b"><i></i><i></i><i></i></span></div>{inner}', "win")


def topbar():
    top = (f'<div class="row disp" style="gap:10px;font-size:19px;font-weight:800">{art("spark", 30, VIOLET, NIGHT, CREAM, SUN)}JStarx</div>'
           '<div class="row disp" style="font-size:19px;font-weight:700">Thursday 31 December, 4:36</div>'
           f'<div class="row" style="gap:18px;font-size:17px;font-weight:600">{icon("wifi", 24)}Home{icon("volume", 24)}{icon("battery", 26)}{icon("power", 22)}</div>')
    return at(24, 18, 1872, 56, top, "row card", "justify-content:space-between;padding:0 24px")


def dock(running):
    names = ["files", "web", "spark", "chat", "games", "paint", "music", "code", "store", "settings"]
    items = "".join(f'<div class="col" style="align-items:center;gap:7px">{tile(n, 78)}<i style="width:{22 if n in running else 0}px;height:6px;border-radius:3px;background:#20224a"></i></div>' for n in names)
    return at(470, 950, 980, 114, items, "row card", "justify-content:center;gap:16px;border-radius:32px;padding-top:6px")


def snake():
    s = '<svg width="100%" viewBox="0 0 560 320">'
    for x in range(14):
        for y in range(8):
            s += f'<rect x="{x * 40}" y="{y * 40}" width="40" height="40" fill="{"#1f6b52" if (x + y) % 2 else "#23765b"}"/>'
    body = [(2, 6), (3, 6), (4, 6), (5, 6), (5, 5), (5, 4), (6, 4), (7, 4), (8, 4)]
    for i, (x, y) in enumerate(body):
        s += f'<rect x="{x * 40 + 3}" y="{y * 40 + 3}" width="34" height="34" rx="10" fill="{SUN if i == len(body) - 1 else "#f99b5c"}"/>'
    s += f'<circle cx="348" cy="174" r="4" fill="{NIGHT}"/><circle cx="348" cy="186" r="4" fill="{NIGHT}"/>'
    for x, y in ((420, 180), (140, 60), (500, 260)):
        s += f'<circle cx="{x}" cy="{y}" r="15" fill="{CORAL}"/><path d="M{x} {y - 15}q2-12 14-12" stroke="#9fe070" stroke-width="5" fill="none"/>'
    return s + "</svg>"


def painting():
    return ('<svg width="100%" viewBox="0 0 520 330"><rect width="520" height="330" fill="#fff"/><path d="M0 260q130-60 260-10t260-20v100H0z" fill="#9fd67a"/>'
            f'<circle cx="430" cy="70" r="40" fill="{SUN}"/><rect x="170" y="120" width="130" height="110" rx="22" fill="#2f7de1"/><circle cx="210" cy="166" r="17" fill="#fff"/><circle cx="262" cy="166" r="17" fill="#fff"/>'
            f'<circle cx="214" cy="168" r="7" fill="{NIGHT}"/><circle cx="266" cy="168" r="7" fill="{NIGHT}"/><path d="M206 202q28 22 58 0" stroke="#fff" stroke-width="9" fill="none" stroke-linecap="round"/>'
            f'<path d="M235 120V84" stroke="{NIGHT}" stroke-width="8"/><circle cx="235" cy="76" r="13" fill="{CORAL}"/><path d="M170 160l-50 30-10-34M300 160l52-24 6-34" stroke="{NIGHT}" stroke-width="12" fill="none" stroke-linecap="round"/>'
            f'<rect x="190" y="230" width="26" height="40" fill="{NIGHT}"/><rect x="254" y="230" width="26" height="40" fill="{NIGHT}"/>'
            f'<path d="M60 90q20-30 40 0t40 0" stroke="{VIOLET}" stroke-width="7" fill="none" stroke-linecap="round"/></svg>')


def desktop_body():
    bubbles = "".join(f'<div style="align-self:{a};max-width:380px;padding:12px 16px;border-radius:18px;background:{bg};color:{fg};font-size:17px;line-height:1.45">{t}</div>'
                      for a, bg, fg, t in (("flex-end", NIGHT, "#fff", "What should my robot do next?"),
                                           ("flex-start", "#ece7f8", NIGHT, "It can wave now, so try teaching it to pick up a block. Move one servo at a time and write down the angles."),
                                           ("flex-end", NIGHT, "#fff", "ok give me the code")))
    codebox = ('<div style="align-self:flex-start;width:400px;border-radius:14px;background:#20224a;color:#eef;padding:14px 18px;font-family:Mono;font-size:15px;line-height:24px;white-space:pre">'
               '<span style="color:#ffcb52">arm.base</span>.to(90)\n<span style="color:#ffcb52">arm.elbow</span>.to(40)\n<span style="color:#ffcb52">arm.grip</span>.close()\n<span style="color:#ffcb52">arm.elbow</span>.to(110)</div>'
               f'<div class="row" style="gap:10px"><span style="background:{MINT};border-radius:14px;padding:7px 18px;font-weight:700;font-size:15px">Run it</span><span style="background:#ece7f8;border-radius:14px;padding:7px 18px;font-weight:700;font-size:15px">Explain it</span></div>')
    chat = (f'<div class="col" style="gap:12px;padding:20px">{bubbles}{codebox}</div>'
            f'<div class="row" style="position:absolute;left:18px;right:18px;bottom:18px;height:54px;border-radius:27px;background:#fff;border:2px solid #20224a;padding:0 7px 0 22px;font-size:17px;color:#6b6d8c;justify-content:space-between">Ask Spark anything<span class="row" style="justify-content:center;width:40px;height:40px;border-radius:20px;background:#7b4fd6">{icon("next", 22, "#fff", 3)}</span></div>')
    swatches = "".join(f'<span style="width:34px;height:34px;border-radius:50%;background:{c};border:{"4px solid #20224a" if i == 2 else "3px solid #fff"};box-shadow:0 0 0 1px #c9c6da"></span>'
                       for i, c in enumerate((NIGHT, CORAL, "#2f7de1", "#9fd67a", SUN, VIOLET, "#f99b5c", "#149e83")))
    paint = (f'<div class="row" style="align-items:flex-start;gap:14px;padding:14px"><div class="col" style="gap:9px">{swatches}</div>'
             f'<div style="flex:1;border-radius:14px;overflow:hidden;border:2px solid #e7e2f0">{painting()}</div></div>')
    game = ('<div class="row disp" style="justify-content:space-between;padding:12px 24px;font-weight:800;font-size:22px"><span>Score 80</span><span style="color:#149e83">Best 210</span></div>'
            f'<div style="margin:0 22px;border-radius:14px;overflow:hidden">{snake()}</div>')
    files = "".join(f'<div class="col" style="align-items:center;gap:6px;width:108px">{tile(i, 70)}<span style="font-size:15px;font-weight:600;text-align:center">{n}</span></div>'
                    for i, n in (("files", "Robot arm"), ("files", "School"), ("photo", "wiring.jpg"), ("code", "arm_wave.py"), ("music", "Rocket song"), ("notes", "Ideas")))
    side = "".join(f'<div style="padding:8px 14px;border-radius:12px;font-weight:700;font-size:15px;background:{"#ffe9b8" if i == 0 else "none"}">{t}</div>' for i, t in enumerate(("Home", "Pictures", "Music", "Games", "Trash")))
    body = at(0, 0, 1920, 1080, landscape()) + topbar()
    body += win(48, 108, 470, 800, "Spark", LILAC, "spark", chat)
    body += win(548, 108, 620, 430, "Paint", "#f7b6d9", "paint", paint)
    body += win(548, 566, 620, 342, "Files", "#ffd98a", "files", f'<div class="row" style="align-items:flex-start;gap:10px;padding:14px"><div class="col" style="gap:4px;width:130px">{side}</div>'
                f'<div style="flex:1;display:grid;grid-template-columns:repeat(4,1fr);gap:18px 0;padding-top:6px">{files}</div></div>')
    body += win(1198, 108, 674, 520, "Snake", MINT, "games", game)
    player = (f'<div class="row" style="gap:20px;height:100%;padding:0 22px">{tile("music", 92)}<div class="col" style="flex:1;gap:4px"><span class="disp" style="font-size:24px;font-weight:800">Rocket Garden</span>'
              '<span style="font-size:16px;color:#6b6d8c">The Night Shift</span><div style="height:8px;border-radius:4px;background:#e7e2f0;margin-top:8px"><div style="width:42%;height:8px;border-radius:4px;background:#ef6a3a"></div></div></div>'
              f'<span class="row" style="justify-content:center;width:56px;height:56px;border-radius:28px;background:{NIGHT}">{icon("pause", 24, "#fff", 3)}</span></div>')
    body += at(1198, 656, 674, 130, player, "card")
    toast = (f'<div class="row" style="gap:16px;height:100%;padding:0 22px">{tile("store", 64)}<div class="col" style="flex:1"><span class="disp" style="font-size:20px;font-weight:800">Dodge got an update</span>'
             '<span style="font-size:16px;color:#6b6d8c">Two new levels are ready to play.</span></div>'
             f'<span style="background:{MINT};border-radius:16px;padding:9px 20px;font-weight:800">Play</span></div>')
    return body + at(1198, 808, 674, 100, toast, "card")


def desktop():
    return page(CSS, desktop_body() + dock({"spark", "games", "paint", "files", "music"}))


def face(size):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 150 150"><circle cx="75" cy="75" r="75" fill="{LILAC}"/><rect x="36" y="46" width="78" height="70" rx="20" fill="{NIGHT}"/>'
            f'<circle cx="58" cy="78" r="11" fill="{MINT}"/><circle cx="92" cy="78" r="11" fill="{MINT}"/><path d="M56 99q19 14 38 0" stroke="{CREAM}" stroke-width="7" fill="none" stroke-linecap="round"/>'
            f'<path d="M75 46V26" stroke="{NIGHT}" stroke-width="7"/><circle cx="75" cy="24" r="10" fill="{CORAL}"/></svg>')


def lock():
    body = at(0, 0, 1920, 1080, landscape())
    body += at(0, 70, 1920, 330, '<div class="disp" style="font-size:220px;font-weight:800;line-height:1">4:36</div><div class="disp" style="font-size:36px;font-weight:700">Thursday 31 December</div>', "col", "align-items:center;color:#fff9f0")
    card = (f'{face(120)}<span class="disp" style="font-size:36px;font-weight:800">Storm</span>'
            f'<div class="row" style="width:400px;height:62px;border-radius:31px;border:2px solid {NIGHT};background:#fff;padding:0 8px 0 26px;justify-content:space-between;font-size:28px"><span style="letter-spacing:10px">••••••</span>'
            f'<span class="row" style="justify-content:center;width:46px;height:46px;border-radius:23px;background:{VIOLET}">{icon("next", 24, "#fff", 3)}</span></div>')
    body += at(710, 500, 500, 340, card, "col card", "align-items:center;justify-content:center;gap:18px;border-radius:40px")
    notes = "".join(f'<div class="row card" style="gap:16px;height:84px;padding:0 20px">{tile(i, 54)}<div class="col"><span style="font-weight:800;font-size:18px">{t}</span><span style="font-size:15px;color:#6b6d8c">{d}</span></div></div>'
                    for i, t, d in (("store", "2 updates", "Ready when you are"), ("chat", "Claude replied", "About your servo question"), ("games", "New best", "Snake, 210 points")))
    body += at(60, 700, 440, 290, notes, "col", "gap:14px")
    body += at(1700, 990, 180, 56, f'{icon("wifi", 24)}{icon("battery", 26)}{icon("power", 24)}', "row card", "justify-content:space-around;border-radius:28px")
    return page(CSS, body)


def menu():
    grid = "".join(f'<div class="col" style="align-items:center;gap:12px">{tile(i, 124)}<span class="disp" style="font-size:20px;font-weight:700">{n}</span></div>' for i, n in APPS)
    body = desktop_body() + at(0, 0, 1920, 1080, "", "", "background:rgba(20,22,60,.72)")
    body += at(130, 70, 1260, 940, f'<div class="row" style="gap:14px;height:64px;padding:0 26px;background:#fff;border:2px solid {NIGHT};border-radius:32px;font-size:20px;color:#6b6d8c">{icon("search", 26)}Find an app or a file</div>'
               f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:28px 0;margin-top:36px">{grid}</div>', "card", "padding:36px 46px;border-radius:40px")
    shelves = ""
    for title, color, names in (("Make things", "#f7b6d9", ("code", "paint", "camera", "terminal")), ("Play", MINT, ("games", "music", "photo", "store")), ("Learn", LILAC, ("spark", "chat", "web", "notes"))):
        shelves += (f'<div class="col card" style="overflow:hidden"><div class="disp" style="background:{color};padding:12px 24px;font-size:22px;font-weight:800">{title}</div>'
                    f'<div class="row" style="justify-content:space-around;padding:22px 10px">{"".join(tile(n, 76) for n in names)}</div></div>')
    resume = (f'<div class="row card" style="gap:18px;padding:22px 24px">{face(80)}<div class="col" style="flex:1"><span class="disp" style="font-size:24px;font-weight:800">Storm</span><span style="font-size:16px;color:#6b6d8c">Battery 11.4 V, Wi-Fi Home</span></div>'
              f'<span class="row" style="justify-content:center;width:54px;height:54px;border-radius:27px;background:{CORAL}">{icon("power", 28, "#fff", 2.6)}</span></div>')
    body += at(1430, 70, 390, 940, shelves + resume, "col", "gap:26px;justify-content:space-between")
    return page(CSS, body)


def settings():
    body = at(0, 0, 1920, 1080, landscape()) + topbar()
    side = "".join(f'<div class="row" style="gap:14px;height:60px;padding:0 18px;border-radius:18px;font-size:19px;font-weight:700;background:{LILAC if on else "none"}">{icon(i, 26)}{t}</div>'
                   for i, t, on in (("brush", "Look", 1), ("wifi", "Wi-Fi", 0), ("screen", "Screen", 0), ("volume", "Sound", 0), ("battery", "Power", 0), ("lock", "Password", 0), ("info", "About", 0)))
    walls = "".join(f'<div class="col" style="gap:8px;align-items:center"><div style="width:236px;height:133px;border-radius:16px;overflow:hidden;border:{"5px solid " + VIOLET if i == 0 else "5px solid transparent"}">{landscape(n, 226, 123)}</div><span style="font-weight:700;font-size:16px">{n}</span></div>' for i, n in enumerate(SCENES))
    colors = "".join(f'<span style="width:54px;height:54px;border-radius:50%;background:{c};border:{"5px solid " + NIGHT if i == 0 else "5px solid #fff"};box-shadow:0 0 0 1px #c9c6da"></span>' for i, c in enumerate((VIOLET, CORAL, "#2f7de1", "#149e83", "#f29e1f", "#d6409f")))

    def seg(options, on):
        return ('<div class="row" style="gap:6px;background:#ece7f8;border-radius:22px;padding:5px">' + "".join(
            f'<span style="padding:8px 22px;border-radius:18px;font-weight:700;background:{NIGHT if i == on else "none"};color:{"#fff" if i == on else NIGHT}">{o}</span>' for i, o in enumerate(options)) + "</div>")

    def line(t, control):
        return f'<div class="row" style="justify-content:space-between;height:62px;border-top:2px solid #efe9f7;font-size:18px;font-weight:700">{t}{control}</div>'

    main = (f'<div class="row" style="align-items:flex-start;gap:26px;padding:24px"><div class="col" style="width:220px;gap:6px">{side}</div><div class="col" style="flex:1;gap:16px">'
            f'<span class="disp" style="font-size:30px;font-weight:800">Wallpaper</span><div class="row" style="justify-content:space-between">{walls}</div>'
            f'<span class="disp" style="font-size:30px;font-weight:800;margin-top:12px">Colour</span><div class="row" style="gap:22px">{colors}</div>'
            f'<div class="col" style="margin-top:14px">{line("Window titles", seg(("Colourful", "Plain"), 0))}{line("Dock position", seg(("Left", "Bottom", "Right"), 1))}'
            f'{line("Icon size", seg(("Small", "Medium", "Big"), 1))}{line("Movement", seg(("Lots", "A little", "None"), 1))}</div></div></div>')
    body += win(250, 108, 1420, 800, "Settings", "#d9dcef", "settings", main)
    return page(CSS, body + dock({"settings"}))


SCREENS = (("lock", lock), ("desktop", desktop), ("menu", menu), ("settings", settings))
