"""Concept 1, Bench: a maker's desk. A cutting mat for wallpaper, label-tape window titles,
and your robot board at the centre of the computer."""
from art import APPS, art, at, icon, page

INK, PAPER, YELLOW, RED, GREEN, TEAL = "#14181a", "#fbfbf7", "#ffc52e", "#d6402b", "#41c26b", "#2f6fd6"
SHADOW = "rgba(8,28,25,.55)"

CSS = """
body{background:#1d5850;font-family:Barlow;color:#14181a}
.win{background:#fbfbf7;border:2px solid #14181a;box-shadow:10px 10px 0 rgba(8,28,25,.55)}
.card{background:#fbfbf7;border:2px solid #14181a;box-shadow:8px 8px 0 rgba(8,28,25,.55)}
.tape{position:absolute;left:18px;top:-19px;height:38px;padding:0 18px;background:#14181a;color:#fff;font-size:21px;font-weight:600;
  display:flex;align-items:center;gap:10px;transform:rotate(-.6deg)}
.x{position:absolute;right:14px;top:10px;font-size:28px;line-height:22px}
.mono{font-family:Mono;font-size:16px;line-height:27px;white-space:pre}
.k{color:#ff8a70}.s{color:#9fd67a}.f{color:#7cc4ff}.n{color:#ffc52e}.c{color:#7f8b90}
.tool{width:76px;height:76px;border:2px solid #14181a;background:#fbfbf7;display:flex;align-items:center;justify-content:center;position:relative}
.tool.on{background:#ffc52e}
.tool.on:after{content:"";position:absolute;right:-14px;top:26px;width:8px;height:20px;background:#14181a}
"""


def icn(name, size):
    return art(name, size, "#2f6fd6", INK, "#e9ece6", YELLOW if name != "files" else RED)


def mat():
    s = '<svg class="a" style="left:0;top:0" width="1920" height="1080">'
    for step, x in enumerate(range(40, 1921, 40)):
        s += f'<path d="M{x} 40V1080" stroke="{"#5a9a8e" if step % 5 == 0 else "#2d6b62"}" stroke-width="{1.6 if step % 5 == 0 else 1}"/>'
    for step, y in enumerate(range(40, 1081, 40)):
        s += f'<path d="M40 {y}H1920" stroke="{"#5a9a8e" if step % 5 == 0 else "#2d6b62"}" stroke-width="{1.6 if step % 5 == 0 else 1}"/>'
    for x in range(40, 1920, 8):
        s += f'<path d="M{x} 40v{-14 if (x - 40) % 40 == 0 else -7}" stroke="#bfe0d8"/>'
    for y in range(40, 1080, 8):
        s += f'<path d="M40 {y}h{-14 if (y - 40) % 40 == 0 else -7}" stroke="#bfe0d8"/>'
    for n, x in enumerate(range(240, 1920, 200), start=1):
        s += f'<text x="{x + 4}" y="22" fill="#bfe0d8" font-family="Barlow" font-size="14">{n * 5}</text>'
    s += '<g stroke="#4f8f83" fill="none"><path d="M40 1080L520 600M40 1080L880 600M1920 1080L1500 660"/><path d="M40 860A220 220 0 0 1 260 1080"/><circle cx="1720" cy="880" r="120"/><circle cx="1720" cy="880" r="80"/></g>'
    return s + "</svg>"


def win(x, y, w, h, title, glyph, inner, style=""):
    return at(x, y, w, h, f'<div class="tape">{icn(glyph, 24)}{title}</div><div class="x" style="{"color:#fff" if "161c1e" in style else ""}">×</div>{inner}', "win", style)


def board(w=600):
    s = f'<svg width="{w}" height="{w * 410 // 700}" viewBox="0 0 700 410" font-family="Barlow" font-size="19">'
    s += '<rect x="90" y="40" width="520" height="320" rx="14" fill="#1c2428" stroke="#14181a" stroke-width="3"/>'
    for y in (100, 130, 160, 250, 280):
        s += f'<path d="M140 {y}h60l20 20h60M430 {y}h50l18-18h60" stroke="#2f4a47" stroke-width="3" fill="none"/>'
    for cx, cy in ((112, 62), (588, 62), (112, 338), (588, 338)):
        s += f'<circle cx="{cx}" cy="{cy}" r="9" fill="#fbfbf7" stroke="#c9a227" stroke-width="5"/>'
    for i in range(4):
        x = 135 + i * 112
        s += f'<rect x="{x}" y="318" width="86" height="30" rx="3" fill="#eceee8"/>' + "".join(
            f'<rect x="{x + 10 + k * 14}" y="326" width="6" height="14" fill="#8b9092"/>' for k in range(5))
        s += f'<text x="{x + 43}" y="308" fill="#fff" text-anchor="middle">Motor {i + 1}</text>'
    s += '<rect x="300" y="130" width="130" height="120" rx="4" fill="#3a444a" stroke="#8b9092" stroke-width="6" stroke-dasharray="3 5"/>'
    s += '<text x="365" y="196" fill="#fff" text-anchor="middle">Controller</text>'
    s += '<circle cx="190" cy="220" r="34" fill="#0c0f10"/><circle cx="190" cy="220" r="7" fill="#8b9092"/>'
    s += '<rect x="72" y="88" width="62" height="62" fill="#2f6fd6"/><circle cx="103" cy="106" r="10" fill="#dfe3e4"/><circle cx="103" cy="134" r="10" fill="#dfe3e4"/>'
    for x in (200, 292):
        s += f'<rect x="{x}" y="28" width="62" height="56" rx="4" fill="#cfd3d5" stroke="#14181a" stroke-width="2"/>'
    s += '<rect x="470" y="28" width="96" height="44" rx="3" fill="#cfd3d5" stroke="#14181a" stroke-width="2"/>'
    for x in (380, 410, 440):
        s += f'<circle cx="{x}" cy="286" r="13" fill="#e9ebe6"/><path d="M{x} 273a13 13 0 0 1 13 13h-13z" fill="#d6402b"/>'
    for i in range(12):
        for k in range(2):
            s += f'<circle cx="{540 + k * 20}" cy="{112 + i * 15}" r="4.5" fill="#c9a227"/>'
    s += '<circle cx="480" cy="270" r="8" fill="#41c26b"/><circle cx="506" cy="270" r="8" fill="#d6402b"/>'
    for x1, y1, x2, y2, tx, ty, label, anchor in (
            (103, 88, 46, 32, 6, 22, "Battery", "start"), (231, 28, 231, 12, 240, 16, "USB", "start"),
            (566, 50, 640, 24, 694, 18, "HDMI", "end"), (190, 254, 70, 382, 6, 402, "Buzzer", "start"),
            (602, 190, 646, 190, 694, 172, "Pins", "end")):
        s += f'<path d="M{x1} {y1}L{x2} {y2}" stroke="#14181a" stroke-width="2" fill="none"/><circle cx="{x1}" cy="{y1}" r="4" fill="#14181a"/>'
        s += f'<text x="{tx}" y="{ty}" fill="#14181a" text-anchor="{anchor}" font-weight="600">{label}</text>'
    return s + "</svg>"


def scene():
    """What the robot's camera sees."""
    return ('<svg width="100%" height="100%" viewBox="0 0 640 300" preserveAspectRatio="xMidYMid slice" font-family="Barlow">'
            '<rect width="640" height="300" fill="#5b6a72"/><rect y="180" width="640" height="120" fill="#b98a56"/>'
            '<path d="M0 204h640M0 240h640M0 276h640M120 180v24M330 204v36M520 240v36" stroke="#9d7244" stroke-width="3"/>'
            '<rect x="40" y="50" width="120" height="132" fill="#e9e4d6"/><rect x="52" y="62" width="96" height="70" fill="#2f6fd6"/><circle cx="124" cy="84" r="14" fill="#ffc52e"/>'
            '<path d="M560 70l40 0 16 56h-72z" fill="#ffc52e"/><path d="M580 126v66" stroke="#22282a" stroke-width="8"/><rect x="548" y="190" width="64" height="12" rx="5" fill="#22282a"/>'
            '<rect x="250" y="168" width="74" height="64" fill="#d6402b"/><path d="M250 168l18-20h74l-18 20z" fill="#e9604c"/><path d="M324 168l18-20v64l-18 20z" fill="#a92f1f"/>'
            '<circle cx="440" cy="222" r="30" fill="#41c26b"/><path d="M440 300V150" stroke="#cfd3d5" stroke-width="0"/>'
            '<g stroke="#e8ece9" stroke-width="18" stroke-linecap="round" fill="none"><path d="M170 300l42-72 62-36"/></g>'
            '<path d="M268 184l26-2M270 196l24 14" stroke="#22282a" stroke-width="8" stroke-linecap="round"/>'
            '<rect x="236" y="136" width="118" height="108" fill="none" stroke="#ffc52e" stroke-width="4"/>'
            '<rect x="236" y="110" width="150" height="26" fill="#ffc52e"/><text x="244" y="129" font-size="19" font-weight="700" fill="#14181a">red block, 14 cm</text>'
            '<path d="M320 128v44M298 150h44" stroke="#fff" stroke-opacity="0"/></svg>')


def slider(name, value, color):
    ticks = "".join(f'<span style="width:2px;height:{10 if i % 5 == 0 else 6}px;background:#8b9092"></span>' for i in range(11))
    return (f'<div class="col" style="gap:2px;margin-bottom:10px"><div class="row" style="justify-content:space-between;font-size:18px;font-weight:600"><span>{name}</span><span>{int(value * 180)}°</span></div>'
            f'<div style="position:relative;height:22px"><div style="position:absolute;top:8px;left:0;right:0;height:6px;background:#d8d9d2"></div>'
            f'<div style="position:absolute;top:8px;left:0;width:{value * 100}%;height:6px;background:{color}"></div>'
            f'<div style="position:absolute;left:calc({value * 100}% - 8px);top:0;width:16px;height:22px;background:#14181a"></div></div>'
            f'<div class="row" style="justify-content:space-between;align-items:flex-start">{ticks}</div></div>')


def rail(active=("files", "code", "terminal", "camera", "settings")):
    tools = ["files", "web", "code", "terminal", "camera", "spark", "games", "store", "music", "settings"]
    inner = "".join(f'<div class="tool {"on" if n in active else ""}">{icn(n, 54)}</div>' for n in tools)
    return at(60, 66, 100, 940, inner, "col", "align-items:center;gap:15px;padding:14px 0;background:#c99b62;border:2px solid #14181a;box-shadow:10px 10px 0 " + SHADOW)


def footer():
    tray = "".join(f'<div class="row" style="gap:8px">{icon(i, 26)}<span>{t}</span></div>' for i, t in (("wifi", "Home"), ("volume", "60%"), ("battery", "11.4 V"), ("power", "")))
    search = at(190, 1006, 470, 52, f'{icon("search", 24)}<span style="color:#5f6668">Find a file, app or command</span>', "row card", "gap:12px;padding:0 18px;font-size:21px")
    done = [("Camera", True), ("Arm", True), ("Motors", True), ("Wi-Fi", True), ("Buzzer", False)]
    checks = "".join(f'<div class="row" style="gap:8px"><span style="width:14px;height:14px;border-radius:50%;background:{GREEN if ok else "#b9bdb6"};border:2px solid #14181a"></span>{n}</div>' for n, ok in done)
    parts = at(700, 1006, 560, 52, checks, "row card", "justify-content:space-around;font-size:19px;font-weight:600")
    return search + parts + at(1420, 1006, 440, 52, tray, "row card", "justify-content:space-around;font-size:21px;font-weight:600")


def desktop_body():
    code_lines = [
        '<span class="c"># wave hello when the camera sees a face</span>',
        '<span class="k">import</span> time',
        '<span class="k">from</span> robot <span class="k">import</span> arm, camera, say',
        '',
        '<span class="k">def</span> <span class="f">wave</span>(times=<span class="n">3</span>):',
        '    <span class="k">for</span> i <span class="k">in</span> <span class="f">range</span>(times):',
        '        arm.wrist.<span class="f">to</span>(<span class="n">60</span>)',
        '        time.<span class="f">sleep</span>(<span class="n">0.3</span>)',
        '        arm.wrist.<span class="f">to</span>(<span class="n">120</span>)',
        '        time.<span class="f">sleep</span>(<span class="n">0.3</span>)',
        '',
        '<span class="k">while True</span>:',
        '    <span class="k">if</span> camera.<span class="f">sees</span>(<span class="s">"face"</span>):',
        '        <span class="f">say</span>(<span class="s">"Hi Storm!"</span>)',
        '        <span class="f">wave</span>()',
    ]
    nums = "".join(f"<div>{i + 1}</div>" for i in range(len(code_lines)))
    tabs = "".join(f'<div class="row" style="height:40px;padding:0 18px;gap:8px;font-size:19px;font-weight:600;border-right:2px solid #14181a;background:{bg}">{t}</div>'
                   for t, bg in (("arm_wave.py", PAPER), ("drive_motors.py", "#d8d9d2"), ("camera_follow.py", "#d8d9d2")))
    editor = (f'<div class="row" style="margin-top:30px;border-top:2px solid #14181a;border-bottom:2px solid #14181a;background:#d8d9d2">{tabs}'
              f'<div class="row" style="margin-left:auto;margin-right:12px;gap:8px;height:30px;padding:0 16px;background:{GREEN};border:2px solid #14181a;font-size:18px;font-weight:700">Run</div></div>'
              f'<div class="row" style="align-items:flex-start;background:#161c1e;color:#e8ece9;height:424px"><div class="mono c" style="padding:8px 12px;text-align:right;background:#101516">{nums}</div>'
              f'<div class="mono" style="padding:8px 16px">{"<br>".join(code_lines)}</div></div>')
    term = ('<div class="mono" style="padding:34px 20px 0;color:#e8ece9"><span class="n">storm</span> ~/robot $ python3 arm_wave.py\n'
            'camera  ready (640x480)\narm     ready, 3 servos\nsaw a face, waving... <span style="color:#41c26b">done</span>\n'
            '<span class="n">storm</span> ~/robot $ <span style="background:#e8ece9;color:#14181a"> </span></div>')
    stats = "".join(f'<div class="col"><span style="font-size:17px;color:#5f6668">{k}</span><span style="font-size:32px;font-weight:700;line-height:1.1">{v}</span></div>'
                    for k, v in (("Processor", "18%"), ("Memory", "1.2 GB"), ("Heat", "50 °C"), ("Battery", "11.4 V")))
    files = "".join(f'<div class="col" style="align-items:center;gap:4px;width:86px">{icn(i, 52)}<span style="font-size:16px;text-align:center">{n}</span></div>'
                    for i, n in (("files", "sounds"), ("photo", "wiring.jpg"), ("notes", "parts list")))
    note = ('<div style="font-size:24px;font-weight:700;margin-bottom:6px">To do</div>'
            + "".join(f'<div class="row" style="gap:10px;font-size:19px;height:32px"><span class="row" style="width:18px;height:18px;border:2px solid #14181a;background:{INK if d else "none"}">{icon("check", 14, "#fff", 3) if d else ""}</span>'
                      f'<span style="{"text-decoration:line-through" if d else ""}">{t}</span></div>'
                      for t, d in (("Make the arm wave", 1), ("Follow a red block", 0), ("Teach Spark my name", 0))))
    buttons = "".join(f'<div class="row" style="justify-content:center;height:44px;flex:1;border:2px solid #14181a;background:{bg};color:{fg};font-size:19px;font-weight:700">{t}</div>'
                      for t, bg, fg in (("Home", PAPER, INK), ("Stop", RED, "#fff")))
    body = mat() + rail()
    body += win(190, 90, 680, 570, "Code", "code", editor)
    body += win(190, 708, 680, 262, "Terminal", "terminal", term, "background:#161c1e")
    body += win(902, 90, 660, 505, "My Jetson", "settings",
                f'<div style="padding:36px 26px 0">{board(600)}</div><div class="row" style="justify-content:space-between;margin:14px 28px 0;border-top:2px solid #14181a;padding-top:8px">{stats}</div>')
    body += win(902, 643, 660, 327, "What the robot sees", "camera", f'<div style="position:absolute;left:0;right:0;top:32px;bottom:0;border-top:2px solid #14181a">{scene()}</div>')
    body += win(1594, 90, 270, 340, "Arm controls", "settings",
                f'<div style="padding:40px 18px 0">{slider("Base", .5, TEAL)}{slider("Elbow", .68, TEAL)}{slider("Wrist", .34, YELLOW)}{slider("Grip", .2, RED)}<div class="row" style="gap:10px;margin-top:8px">{buttons}</div></div>')
    body += at(1598, 466, 262, 180, note, "", "background:#ffc52e;padding:18px;transform:rotate(1.6deg);box-shadow:8px 8px 0 " + SHADOW)
    body += win(1594, 690, 270, 280, "Robot arm", "files",
                f'<div class="row" style="flex-wrap:wrap;gap:8px 0;justify-content:space-around;padding:34px 12px 0">{files}</div>'
                f'<div class="col" style="align-items:center;margin-top:16px"><span style="font-size:44px;font-weight:700;line-height:1">4:36</span><span style="font-size:17px">Thursday, December 31</span></div>')
    return body + footer()


def desktop():
    return page(CSS, desktop_body())


def lock():
    body = mat()
    badge = ('<svg width="170" height="170" viewBox="0 0 170 170"><rect width="170" height="170" fill="#ffc52e"/>'
             '<rect x="40" y="48" width="90" height="82" rx="16" fill="#14181a"/><circle cx="66" cy="84" r="12" fill="#8fe0c4"/><circle cx="104" cy="84" r="12" fill="#8fe0c4"/>'
             '<path d="M62 112h46" stroke="#fbfbf7" stroke-width="8" stroke-linecap="round"/><path d="M85 48V24" stroke="#14181a" stroke-width="7"/><circle cx="85" cy="22" r="10" fill="#d6402b"/></svg>')
    body += at(690, 210, 540, 640, f'<div class="tape" style="left:170px">Workbench 1</div><div class="col" style="align-items:center;padding-top:62px;gap:20px">{badge}'
               '<span style="font-size:54px;font-weight:700">Storm</span>'
               f'<div class="row" style="width:400px;height:64px;border:2px solid #14181a;background:#fff;padding:0 18px;gap:12px;font-size:30px">{icon("lock", 28)}<span style="letter-spacing:8px">••••••</span></div>'
               '<div class="row" style="justify-content:center;width:400px;height:64px;background:#14181a;color:#fff;font-size:26px;font-weight:700">Open my bench</div>'
               '<span style="font-size:19px;color:#5f6668">Forgot it? Ask a grown-up to reset it.</span></div>', "win")
    body += at(110, 100, 420, 220, '<div style="font-size:150px;font-weight:700;line-height:1">4:36</div><div style="font-size:30px;font-weight:600">Thursday, December 31</div>', "", "color:#fff")
    checks = "".join(f'<div class="row" style="gap:14px;height:46px;font-size:22px"><span class="row" style="justify-content:center;width:26px;height:26px;border:2px solid #14181a;background:{GREEN if ok else YELLOW}">{icon("check", 18, INK, 3) if ok else "!"}</span>{t}</div>'
                     for t, ok in (("Battery charged, 11.4 V", 1), ("Temperature fine, 50 °C", 1), ("Arm servos found", 1), ("Camera found", 1), ("Wi-Fi adapter not plugged in", 0)))
    body += at(1370, 290, 440, 350, f'<div class="tape">Board check</div><div style="padding:40px 26px">{checks}</div>', "win")
    body += at(90, 700, 500, 300, board(500), "card", "padding:6px 0;transform:rotate(-2.5deg)")
    return page(CSS, body)


def menu():
    holes = "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="#7d5a2e"/>' for x in range(30, 1600, 46) for y in range(30, 880, 46))
    grid = "".join(f'<div class="col" style="align-items:center;width:132px;gap:12px"><div style="width:14px;height:14px;border-radius:50%;background:#14181a;margin-bottom:-24px;z-index:2"></div>'
                   f'<div class="tool" style="width:116px;height:116px;box-shadow:6px 8px 0 rgba(60,38,12,.45)">{icn(i, 86)}</div>'
                   f'<span style="background:#14181a;color:#fff;font-size:20px;font-weight:600;padding:3px 14px">{n}</span></div>' for i, n in APPS)
    body = desktop_body() + at(0, 0, 1920, 1080, "", "", "background:rgba(10,34,30,.7)")
    body += at(160, 110, 1600, 880, f'<svg class="a" style="left:0;top:0" width="1600" height="880">{holes}</svg>', "", "background:#c99b62;border:3px solid #14181a;box-shadow:16px 16px 0 " + SHADOW)
    body += at(220, 180, 1010, 760, grid, "", "display:grid;grid-template-columns:repeat(4,132px);gap:36px 126px;justify-content:center;align-content:start")
    recent = "".join(f'<div class="row" style="gap:14px;height:74px;border-bottom:1px solid #d8d9d2">{icn(i, 48)}<div class="col"><span style="font-size:21px;font-weight:600">{n}</span><span style="font-size:17px;color:#5f6668">{d}</span></div></div>'
                     for i, n, d in (("code", "arm_wave.py", "Robot arm, 10 minutes ago"), ("photo", "wiring.jpg", "Robot arm, Monday"),
                                     ("notes", "parts list", "Robot arm, last week"), ("paint", "robot sticker", "Pictures, last week"),
                                     ("games", "Snake", "Best score 210"), ("chat", "Claude", "How do servos work?")))
    body += at(1300, 200, 400, 640, f'<div class="tape">Pick up where you left off</div><div style="padding:36px 22px">{recent}'
               f'<div class="row" style="gap:12px;margin-top:20px;height:54px;border:2px solid #14181a;padding:0 16px;font-size:20px;color:#5f6668">{icon("search", 24)}Type to find anything</div></div>', "win")
    body += at(200, 90, 200, 44, "Every app", "row", "justify-content:center;background:#14181a;color:#fff;font-size:24px;font-weight:600;transform:rotate(-1deg)")
    return page(CSS, body)


def settings():
    body = mat() + rail(("settings",))
    side = "".join(f'<div class="row" style="gap:14px;height:62px;padding:0 22px;font-size:23px;font-weight:600;background:{YELLOW if on else "none"};border-bottom:1px solid #d8d9d2">{icon(i, 28)}{t}</div>'
                   for i, t, on in (("wifi", "Wi-Fi", 1), ("screen", "Screen", 0), ("volume", "Sound", 0), ("battery", "Power", 0), ("chip", "Robot board", 0), ("lock", "Password", 0), ("info", "About", 0)))

    def bars(n):
        return "".join(f'<span style="width:9px;height:{8 + i * 7}px;background:{INK if i < n else "#d8d9d2"}"></span>' for i in range(4))

    nets = "".join(f'<div class="row" style="height:74px;gap:18px;border:2px solid {INK if on else "#d8d9d2"};padding:0 20px;background:{"#e9f4ec" if on else "none"}">'
                   f'<div class="row" style="align-items:flex-end;gap:4px;width:52px;height:32px">{bars(n)}</div><div class="col"><span style="font-size:24px;font-weight:600">{name}</span><span style="font-size:17px;color:#5f6668">{d}</span></div>'
                   f'<span style="margin-left:auto">{icon("lock", 24) if not on else icon("check", 30, GREEN, 3)}</span></div>'
                   for name, d, n, on in (("Home", "Connected, 5 GHz", 4, 1), ("Home-2G", "Saved", 3, 0), ("Neighbour 41", "Needs a password", 2, 0), ("School Guest", "Needs a password", 1, 0)))
    main = (f'<div class="a" style="left:0;top:32px;bottom:0;width:290px;border-right:2px solid #14181a;border-top:2px solid #14181a">{side}</div>'
            f'<div class="a col" style="left:320px;right:30px;top:58px;gap:14px"><div class="row" style="justify-content:space-between"><span style="font-size:40px;font-weight:700">Wi-Fi</span>'
            f'<div class="row" style="width:92px;height:44px;border:2px solid #14181a;background:{GREEN};justify-content:flex-end;padding:3px"><span style="width:40px;height:34px;background:#14181a"></span></div></div>{nets}'
            f'<div class="row" style="justify-content:space-between;border-top:2px solid #14181a;padding-top:18px;margin-top:10px"><span style="font-size:19px;color:#5f6668">Using the USB adapter. Speed 72 Mb/s, address 192.168.1.42</span>'
            f'<span style="border:2px solid #14181a;padding:6px 18px;font-size:19px;font-weight:700">Forget this network</span></div></div>')
    body += win(220, 90, 1120, 870, "Settings", "settings", main)
    usage = "".join(f'<div class="col" style="margin-bottom:20px"><div class="row" style="justify-content:space-between;font-size:20px;font-weight:600"><span>{n}</span><span>{v}</span></div><div style="height:16px;border:2px solid #14181a;margin-top:6px"><div style="width:{p}%;height:12px;background:{c}"></div></div></div>'
                    for n, v, p, c in (("Signal", "Strong", 88, GREEN), ("Data today", "214 MB", 30, TEAL), ("Battery", "11.4 V", 74, YELLOW)))
    body += win(1390, 90, 470, 330, "This network", "web", f'<div style="padding:48px 28px 0">{usage}</div>')
    body += win(1390, 470, 470, 490, "Where the adapter goes", "settings", f'<div style="padding:54px 20px 0">{board(430)}</div><p style="font-size:21px;line-height:1.4;padding:20px 28px">Plug the adapter into either USB port. A green light on the board means it was found.</p>')
    return page(CSS, body + footer())


SCREENS = (("lock", lock), ("desktop", desktop), ("menu", menu), ("settings", settings))
