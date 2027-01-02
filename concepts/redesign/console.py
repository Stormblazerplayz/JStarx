"""Concept 2, Console: your computer as a piece of hi-fi hardware, with a deck of real keys,
dials, needles and switches."""
import math

from art import APPS, art, at, icon, page

INK, PANEL, ORANGE, OLIVE, BLUE, GREY = "#22221f", "#eeece6", "#e8590c", "#6b7a5a", "#2f4a63", "#cfccc4"

CSS = """
body{background:#cfccc4;font-family:Archivo;color:#22221f}
.win{background:#eeece6;border-radius:6px;box-shadow:0 2px 0 #fff inset,0 18px 30px -14px rgba(40,36,28,.5),0 0 0 1px #a9a59b;overflow:hidden}
.bar{height:50px;display:flex;align-items:center;justify-content:space-between;padding:0 18px;border-bottom:1px solid #c6c3ba;font-weight:700;font-size:18px}
.dots{display:flex;gap:10px}.dots i{width:17px;height:17px;border-radius:50%;background:#bdb9af;box-shadow:inset 0 -2px 0 rgba(0,0,0,.18)}
.dots i:last-child{background:#e8590c}
.key{position:relative;width:104px;height:100px;border-radius:8px;background:#f4f3ee;box-shadow:0 6px 0 #9d998f,0 0 0 1px #8f8b81;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;font-size:14px;font-weight:600}
.key.on{transform:translateY(4px);box-shadow:0 2px 0 #9d998f,0 0 0 1px #8f8b81}
.key.on b{position:absolute;right:9px;top:9px;width:9px;height:9px;border-radius:50%;background:#e8590c}
"""


def icn(name, size):
    main = {"web": BLUE, "games": OLIVE, "paint": BLUE, "camera": OLIVE, "photo": OLIVE, "chat": BLUE, "code": BLUE}.get(name, ORANGE)
    return art(name, size, main, INK, "#f4f3ee", "#f2c14e" if main != ORANGE else "#8f8b81")


def win(x, y, w, h, title, inner):
    return at(x, y, w, h, f'<div class="bar"><span>{title}</span><div class="dots"><i></i><i></i><i></i></div></div>{inner}', "win")


def knob(size, turn, label):
    c, r = size / 2, size / 2 - 14
    s = f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
    for i in range(11):
        a = math.radians(135 + i * 27)
        s += f'<path d="M{c + (r + 4) * math.cos(a):.1f} {c + (r + 4) * math.sin(a):.1f}L{c + (r + 12) * math.cos(a):.1f} {c + (r + 12) * math.sin(a):.1f}" stroke="#55524a" stroke-width="2"/>'
    a = math.radians(135 + turn * 270)
    s += f'<circle cx="{c}" cy="{c + 5}" r="{r - 2}" fill="#8f8b81"/><circle cx="{c}" cy="{c}" r="{r - 2}" fill="#eeece6" stroke="#77736a"/>'
    s += "".join(f'<path d="M{c + (r - 8) * math.cos(math.radians(k * 15)):.1f} {c + (r - 8) * math.sin(math.radians(k * 15)):.1f}L{c + (r - 3) * math.cos(math.radians(k * 15)):.1f} {c + (r - 3) * math.sin(math.radians(k * 15)):.1f}" stroke="#bdb9af" stroke-width="2"/>' for k in range(24))
    s += f'<path d="M{c + (r - 30) * math.cos(a):.1f} {c + (r - 30) * math.sin(a):.1f}L{c + (r - 9) * math.cos(a):.1f} {c + (r - 9) * math.sin(a):.1f}" stroke="#e8590c" stroke-width="6" stroke-linecap="round"/></svg>'
    return f'<div class="col" style="align-items:center;gap:4px">{s}<span style="font-size:15px;font-weight:600">{label}</span></div>'


def gauge(value, label, shown):
    s = '<svg width="200" height="138" viewBox="0 0 200 138" font-family="Archivo"><rect x="1" y="1" width="198" height="136" rx="6" fill="#fbfaf6" stroke="#8f8b81"/>'
    for i in range(21):
        a = math.radians(210 + i * 6)
        r1, col = (66 if i % 5 == 0 else 72), (ORANGE if i >= 16 else INK)
        s += f'<path d="M{100 + r1 * math.cos(a):.1f} {108 + r1 * math.sin(a):.1f}L{100 + 80 * math.cos(a):.1f} {108 + 80 * math.sin(a):.1f}" stroke="{col}" stroke-width="{2.4 if i % 5 == 0 else 1.2}"/>'
    a = math.radians(210 + 120 * value / 100)
    s += f'<path d="M100 108L{100 + 70 * math.cos(a):.1f} {108 + 70 * math.sin(a):.1f}" stroke="{ORANGE}" stroke-width="3"/><circle cx="100" cy="108" r="8" fill="{INK}"/>'
    return s + f'<text x="14" y="128" font-size="14" font-weight="600">{label}</text><text x="186" y="128" font-size="14" font-weight="800" text-anchor="end">{shown}</text></svg>'


def grille(w, h, step=14, r=3.2):
    return f'<svg width="{w}" height="{h}">' + "".join(
        f'<circle cx="{x + r}" cy="{y + r}" r="{r}" fill="#3a3832"/>' for y in range(0, h - 6, step) for x in range(0, w - 6, step)) + "</svg>"


def disc(x, y, r):
    """The wallpaper's big record."""
    s = f'<svg class="a" style="left:{x - r}px;top:{y - r}px" width="{2 * r}" height="{2 * r}"><circle cx="{r}" cy="{r}" r="{r}" fill="{ORANGE}"/>'
    for k in range(r - 30, int(r * .5), -22):
        s += f'<circle cx="{r}" cy="{r}" r="{k}" fill="none" stroke="#c94a06" stroke-width="2"/>'
    return s + f'<circle cx="{r}" cy="{r}" r="{r * .4}" fill="{GREY}"/><circle cx="{r}" cy="{r}" r="{r * .06}" fill="{INK}"/></svg>'


def lcd(x, y, w, h, big, small, size=66):
    return at(x, y, w, h, f'<div style="font-size:{size}px;font-weight:700;line-height:1">{big}</div><div style="font-size:{max(16, size // 4)}px;font-weight:600">{small}</div>', "col",
              "justify-content:center;align-items:center;background:#23251f;color:#ffb65c;border-radius:6px;box-shadow:0 0 0 6px #bdb9af,inset 0 3px 8px #000")


def lights(items):
    return "".join(f'<div class="row" style="gap:10px;font-size:15px;font-weight:600"><i style="width:14px;height:14px;border-radius:50%;background:{c};box-shadow:0 0 0 3px #bdb9af"></i>{t}</div>' for c, t in items)


def deck(on):
    body = at(0, 850, 1920, 230, "", "", "background:#e3e1da;border-top:2px solid #fff;box-shadow:0 -2px 0 #8f8b81")
    body += lcd(40, 890, 260, 120, "4:36", "Thursday 31 December")
    keys = (("files", "Files"), ("web", "Web"), ("spark", "Spark"), ("music", "Music"), ("games", "Games"), ("terminal", "Terminal"), ("store", "Store"), ("settings", "Settings"))
    inner = "".join(f'<div class="key {"on" if i in on else ""}">{"<b></b>" if i in on else ""}{icn(i, 56)}<span>{n}</span></div>' for i, n in keys)
    body += at(352, 896, 1000, 110, inner, "row", "gap:20px")
    body += at(1390, 902, 150, 100, lights((("#4d8f4a", "Wi-Fi on"), ("#4d8f4a", "Up to date"), ("#bdb9af", "Casting"))), "col", "gap:16px;justify-content:center")
    body += at(1570, 872, 320, 170, knob(132, .6, "Volume") + knob(132, .8, "Brightness"), "row", "justify-content:space-between")
    return body + at(40, 1036, 1500, 34, grille(1500, 34, 12, 2.2))


def calendar():
    days = "".join(f'<span style="text-align:center;font-weight:700;color:#6c685f">{d}</span>' for d in ("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"))
    cells = '<span></span>'  # 1 December 2026 is a Tuesday
    for d in range(1, 32):
        style = f"background:{ORANGE};color:#fff;font-weight:800;border-radius:50%" if d == 31 else ""
        mark = f'<i style="display:block;width:6px;height:6px;border-radius:50%;background:{BLUE};margin:-3px auto 0"></i>' if d in (12, 18, 25) else ""
        cells += f'<span style="text-align:center;height:30px;line-height:30px;width:30px;margin:auto;{style}">{d}{mark}</span>'
    return f'<div style="display:grid;grid-template-columns:repeat(7,1fr);gap:6px 0;padding:14px 18px;font-size:16px">{days}{cells}</div>'


def desktop_body():
    pic = ('<svg width="736" height="270" viewBox="0 0 736 270"><rect width="736" height="270" fill="#2f4a63"/><circle cx="590" cy="72" r="38" fill="#f2c14e"/>'
           '<path d="M0 270V180l126-68 110 78 144-112 160 118 76-42 120 60v56z" fill="#6b7a5a"/><path d="M0 270v-50l178-42 162 56 194-62 202 62v36z" fill="#3f4a36"/>'
           '<g fill="#eeece6"><rect x="330" y="186" width="66" height="46" rx="8"/><path d="M362 188l40-58 46-10" stroke="#eeece6" stroke-width="12" fill="none" stroke-linecap="round"/></g>'
           '<circle cx="344" cy="238" r="14" fill="#22221f"/><circle cx="384" cy="238" r="14" fill="#22221f"/></svg>')
    web = (f'<div class="row" style="gap:14px;padding:10px 18px">{icon("back", 22)}{icon("next", 22, "#a9a59b")}'
           '<div class="row" style="flex:1;height:36px;border-radius:18px;background:#fbfaf6;border:1px solid #bdb9af;padding:0 18px;font-size:16px">my-robot-diary.local</div></div>'
           f'<div style="padding:0 22px">{pic}<h1 style="font-size:34px;font-weight:800;margin:14px 0 4px">Day 12: the arm can wave</h1>'
           '<p style="font-size:17px;line-height:1.5">Servo two was plugged in backwards. After swapping the plug the whole arm moves, and it only hit the lamp once.</p>'
           '<div class="row" style="gap:10px;margin-top:12px">' + "".join(f'<span style="border:1px solid #8f8b81;border-radius:14px;padding:3px 14px;font-size:14px;font-weight:600">{t}</span>' for t in ("servos", "wiring", "camera next")) + "</div></div>")
    files = "".join(f'<div class="row" style="gap:14px;height:56px;padding:0 18px;border-bottom:1px solid #d6d3ca;font-size:17px;background:{"#f7d9c4" if sel else "none"}">{icn(i, 36)}<span style="font-weight:600">{n}</span><span style="margin-left:auto;color:#6c685f">{s}</span></div>'
                    for i, n, s, sel in (("files", "Robot arm", "12 items", 0), ("code", "arm_wave.py", "2 KB", 1), ("photo", "wiring.jpg", "840 KB", 0),
                                         ("music", "Rocket Garden", "6.1 MB", 0), ("notes", "parts list", "1 KB", 0), ("paint", "robot sticker", "120 KB", 0)))
    meters = f'<div style="display:grid;grid-template-columns:200px 200px;gap:14px;padding:16px">{gauge(18, "Processor", "18%")}{gauge(30, "Memory", "1.2 GB")}{gauge(50, "Heat", "50 °C")}{gauge(64, "Disk", "9 GB")}</div>'
    spectrum = "".join(f'<span style="width:10px;height:{h}px;background:{ORANGE if h > 40 else OLIVE}"></span>' for h in (18, 30, 46, 38, 52, 60, 44, 26, 34, 50, 56, 40, 22, 30, 48, 36, 20, 28, 42, 24, 16, 26, 32, 18))
    player = (f'<div class="row" style="gap:24px;padding:20px">{grille(188, 188)}<div class="col" style="flex:1;gap:4px"><span style="font-size:28px;font-weight:800">Rocket Garden</span><span style="font-size:17px;color:#6c685f">The Night Shift</span>'
              f'<div class="row" style="align-items:flex-end;gap:4px;height:62px;margin-top:6px">{spectrum}</div>'
              '<div style="height:7px;background:#c6c3ba;border-radius:4px;margin:10px 0 2px"><div style="width:42%;height:7px;background:#e8590c;border-radius:4px"></div></div>'
              '<div class="row" style="justify-content:space-between;font-size:14px"><span>1:24</span><span>3:18</span></div>'
              f'<div class="row" style="gap:16px;margin-top:6px"><div class="key" style="width:64px;height:44px">{icon("back", 22)}</div><div class="key" style="width:84px;height:44px;background:#e8590c">{icon("pause", 22, "#fff", 2.6)}</div><div class="key" style="width:64px;height:44px">{icon("next", 22)}</div></div></div></div>')
    body = disc(1760, 120, 520)
    body += win(40, 36, 780, 780, "Web", web)
    body += win(850, 36, 432, 364, "Meters", meters)
    body += win(1312, 36, 300, 364, "December", calendar())
    body += win(850, 428, 380, 388, "Files", files)
    body += win(1260, 428, 620, 300, "Music", player)
    msg = f'<div class="row" style="gap:16px;padding:0 18px;height:100%">{icn("spark", 50)}<div class="col"><span style="font-size:17px;font-weight:800">Spark finished</span><span style="font-size:15px;color:#6c685f">Your robot diary now has a spelling check.</span></div></div>'
    return body + at(1260, 746, 620, 70, msg, "win")


def desktop():
    return page(CSS, desktop_body() + deck({"web", "music", "files"}))


def lock():
    body = disc(960, 1150, 900) + disc(1780, 80, 260)
    body += lcd(610, 110, 700, 290, "4:36", "Thursday 31 December", 190)
    face = ('<svg width="150" height="150" viewBox="0 0 150 150"><circle cx="75" cy="75" r="75" fill="#2f4a63"/><rect x="36" y="46" width="78" height="70" rx="16" fill="#eeece6"/>'
            '<circle cx="58" cy="78" r="10" fill="#e8590c"/><circle cx="92" cy="78" r="10" fill="#e8590c"/><path d="M54 100h42" stroke="#22221f" stroke-width="7" stroke-linecap="round"/><path d="M75 46V26" stroke="#eeece6" stroke-width="7"/><circle cx="75" cy="24" r="9" fill="#f2c14e"/></svg>')
    card = (f'<div class="col" style="align-items:center;gap:20px;padding-top:36px">{face}<span style="font-size:40px;font-weight:800">Storm</span>'
            '<div class="row" style="width:420px;height:62px;justify-content:center;border-radius:8px;background:#fbfaf6;border:1px solid #8f8b81;font-size:30px;letter-spacing:12px">••••••</div>'
            '<div class="row" style="gap:20px;margin-top:6px"><div class="key on" style="width:200px;height:70px;background:#e8590c;color:#fff;font-size:20px">Start</div><div class="key" style="width:200px;height:70px;font-size:20px">Shut down</div></div></div>')
    body += at(690, 460, 540, 500, card, "win")
    body += at(70, 500, 300, 360, knob(240, .6, "Volume"), "col", "justify-content:center;align-items:center")
    body += at(1500, 500, 330, 200, lights((("#4d8f4a", "Power"), ("#4d8f4a", "Wi-Fi on"), ("#4d8f4a", "Battery 11.4 V"), ("#e8590c", "1 update waiting"))), "col", "gap:22px;justify-content:center;padding-left:60px;background:#e3e1da;border-radius:8px")
    return page(CSS, body + at(70, 990, 560, 60, grille(560, 60, 12, 2.6)) + at(1290, 990, 560, 60, grille(560, 60, 12, 2.6)))


def menu():
    body = desktop_body() + at(0, 0, 1920, 850, "", "", "background:rgba(60,56,46,.55)")
    grid = "".join(f'<div class="key" style="width:170px;height:156px;font-size:18px;gap:10px">{icn(i, 88)}<span>{n}</span></div>' for i, n in APPS)
    groups = "".join(f'<div class="key {"on" if on else ""}" style="width:200px;height:46px;font-size:16px">{t}</div>' for t, on in (("All", 1), ("Make", 0), ("Play", 0), ("System", 0)))
    head = ('<div class="row" style="justify-content:space-between;margin-bottom:26px"><span style="font-size:34px;font-weight:800">All apps</span>'
            f'<div class="row" style="width:520px;height:52px;gap:12px;padding:0 18px;border-radius:6px;background:#fbfaf6;border:1px solid #8f8b81;font-size:18px;color:#6c685f">{icon("search", 22)}Type to find an app</div></div>')
    body += at(160, 70, 1600, 730, head + f'<div class="row" style="gap:20px;margin-bottom:34px">{groups}</div><div style="display:grid;grid-template-columns:repeat(8,170px);gap:34px 20px">{grid}</div>'
               f'<div style="margin-top:44px">{grille(1500, 80, 15, 3)}</div>', "win", "padding:36px 50px")
    return page(CSS, body + deck(set()))


def settings():
    def switch(on):
        return (f'<div style="width:96px;height:48px;border-radius:24px;background:{"#4d8f4a" if on else "#bdb9af"};box-shadow:inset 0 3px 6px rgba(0,0,0,.3);padding:4px;display:flex;justify-content:{"flex-end" if on else "flex-start"}">'
                '<i style="width:40px;height:40px;border-radius:50%;background:#f4f3ee;box-shadow:0 3px 0 #8f8b81"></i></div>')

    def fader(label, v):
        ticks = "".join(f'<path d="M14 {20 + i * 26}h14M62 {20 + i * 26}h14" stroke="#8f8b81" stroke-width="2"/>' for i in range(11))
        y = 20 + (1 - v) * 260
        return (f'<div class="col" style="align-items:center;gap:8px"><svg width="90" height="300">{ticks}<rect x="41" y="14" width="8" height="274" rx="4" fill="#23251f"/>'
                f'<rect x="20" y="{y - 14}" width="50" height="32" rx="5" fill="#8f8b81"/><rect x="20" y="{y - 18}" width="50" height="32" rx="5" fill="#f4f3ee" stroke="#77736a"/><path d="M24 {y - 2}h42" stroke="#e8590c" stroke-width="4"/></svg>'
                f'<span style="font-size:15px;font-weight:700">{label}</span></div>')

    rows = "".join(f'<div class="row" style="height:84px;border-bottom:1px solid #d6d3ca;gap:18px">{icon(i, 30)}<div class="col"><span style="font-size:21px;font-weight:700">{t}</span><span style="font-size:15px;color:#6c685f">{d}</span></div><span style="margin-left:auto">{switch(on)}</span></div>'
                   for i, t, d, on in (("wifi", "Wi-Fi", "Connected to Home", 1), ("screen", "Cast to TV", "Looking is off", 0), ("sun", "Night colours", "Starts at 8 pm", 1),
                                       ("volume", "Key clicks", "A soft click for each key", 1), ("battery", "Battery saver", "Slower, lasts longer", 0), ("lock", "Ask for password", "After 10 minutes away", 1)))
    mixer = f'<div class="row" style="justify-content:space-around;padding-top:26px">{"".join(fader(l, v) for l, v in (("Main", .62), ("Music", .8), ("Games", .45), ("Robot", .3), ("Voice", .7)))}</div>'
    nets = "".join(f'<div class="key {"on" if on else ""}" style="width:100%;height:58px;flex-direction:row;justify-content:space-between;padding:0 22px;font-size:18px"><span>{n}</span><span style="color:#6c685f;font-size:15px">{d}</span></div>'
                   for n, d, on in (("Home", "Strong", 1), ("Home-2G", "Good", 0), ("Neighbour 41", "Weak", 0), ("School Guest", "Weak", 0)))
    dials = "".join(knob(150, t, l) for t, l in ((.8, "Brightness"), (.5, "Warmth"), (.35, "Fan speed")))
    body = disc(1800, 60, 420)
    body += win(40, 36, 660, 780, "Switches", f'<div style="padding:10px 30px">{rows}</div>')
    body += win(730, 36, 640, 440, "Sound mixer", mixer)
    body += win(730, 500, 640, 316, "Screen and fan", f'<div class="row" style="justify-content:space-around;padding-top:36px">{dials}</div>')
    body += win(1400, 36, 480, 440, "Wi-Fi networks", f'<div class="col" style="gap:24px;padding:24px">{nets}</div>')
    info = f'<div class="row" style="justify-content:space-around;padding-top:20px">{gauge(50, "Heat", "50 °C")}{gauge(74, "Battery", "11.4 V")}</div><p style="font-size:16px;line-height:1.5;padding:22px 26px">The fan starts by itself above 55 °C. Turn its dial to run it sooner.</p>'
    body += win(1400, 500, 480, 316, "Health", info)
    return page(CSS, body + deck({"settings"}))


SCREENS = (("lock", lock), ("desktop", desktop), ("menu", menu), ("settings", settings))
