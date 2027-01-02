"""The web pages of JStarx (the desk, the apps, the games, the store apps), checked without a browser.

They find what a click would only show later: a button that calls something Python does not have, a picture or a page
of Settings that does not exist, and things the Jetson cannot draw quickly.
"""
import glob
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = os.path.join(ROOT, "layer")
WEB = os.path.join(LAYER, "web")
SCRIPTS = sorted(glob.glob(WEB + "/**/*.js", recursive=True) + glob.glob(LAYER + "/store/apps/*/*.js"))
PAGES = sorted(glob.glob(WEB + "/**/*.html", recursive=True) + glob.glob(LAYER + "/store/apps/*/*.html"))
STYLES = sorted(glob.glob(WEB + "/**/*.css", recursive=True) + glob.glob(LAYER + "/store/apps/*/*.css"))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def name(path):
    return os.path.relpath(path, LAYER)


def line_icons():
    """The line drawings of starx.js: {name: svg}."""
    body = re.search(r"const P = \{(.*?)\n  \};", read(os.path.join(WEB, "common", "starx.js")), re.S).group(1)
    return set(re.findall(r"^\s*(\w+):\s*[`'\"]", body, re.M)) | set(re.findall(r"[,{]\s*(\w+):\s*'<", body))


def settings_pages():
    return re.findall(r"\{ id: '(\w+)'", read(os.path.join(WEB, "common", "pages.js")))


def test_there_is_something_to_check():
    assert len(SCRIPTS) > 15 and len(PAGES) > 10 and STYLES and len(line_icons()) > 40


def test_every_call_reaches_a_method_in_python(starx):
    api, shell, app = starx("api").Api, starx("shell").ShellApi, starx("app").AppApi
    found = 0
    for path in SCRIPTS + PAGES:
        # the shell's pages talk to the shell, the others to their own window; common/ is used by both
        who = [shell] if "/web/shell/" in path else [app]
        for call in re.findall(r"\b(?:S|StarX)\.(?:call|send)\('([^']+)'", read(path)) + re.findall(r"\bask\('([a-z_]+\.[a-z0-9_]+)'", read(path)):
            found += 1
            for cls in who:
                assert hasattr(cls, "m_" + call.replace(".", "_")), f"{name(path)} calls {call}"
        for call in re.findall(r"\bthis\.(?:call|send)\('([^']+)'", read(path)):
            assert hasattr(api, "m_" + call.replace(".", "_")) or hasattr(app, "m_" + call.replace(".", "_")), f"{name(path)} calls {call}"
    assert found > 120


def test_every_setting_a_page_reads_or_changes_exists(starx):
    defaults = starx("settings").DEFAULTS

    def known(path):
        node = defaults
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        return True
    found = set()
    for path in SCRIPTS:
        text = read(path)
        for setting in re.findall(r"'settings\.set', \{ path: '([^']+)'", text) + re.findall(r"\bget\('([a-z_]+\.[a-z0-9_]+)'\)", text) \
                + re.findall(r"\bsetting\('([^']+)'", text) + re.findall(r"data-set=\"([a-z_.]+)\"", text):
            found.add(setting)
            assert known(setting), f"{name(path)} uses the setting {setting}"
    assert len(found) > 15


def test_every_line_icon_exists():
    icons, used = line_icons(), set()
    for path in SCRIPTS + PAGES:
        text = read(path)
        names = re.findall(r"\.icon\('(\w+)'[,)]", text)
        names += [n for pair in re.findall(r"\.icon\([^()']*\? '(\w+)' : '(\w+)'\)", text) for n in pair]
        names += re.findall(r"\b(?:button|sure)\('[^']*', '(\w+)'", text) + re.findall(r"\bdata-ico(?:n)?=\"(\w+)\"", text)
        if path.endswith("pages.js"):
            names += re.findall(r"icon: '(\w+)'", text)
        for n in names:
            used.add(n)
            assert n in icons, f"{name(path)} draws the icon {n}"
    assert len(used) > 35


def test_the_pictures_of_messages_exist():
    icons = line_icons()
    for part in re.findall(r"self\.notify\(.*?\n(?=\s{0,12}\S)", read(os.path.join(LAYER, "starx", "shell.py")), re.S):
        for n in re.findall(r"icon=\"(\w+)\"", part):
            assert n in icons, n


def test_settings_has_every_page_that_search_knows():
    ids, js = settings_pages(), read(os.path.join(WEB, "apps", "settings", "settings.js"))
    assert len(ids) == 13 and len(set(ids)) == 13
    for page in ids:
        assert re.search(r"^    %s: \{" % page, js, re.M), page
    linked = set()
    for path in SCRIPTS + [os.path.join(LAYER, "starx", "shell.py")]:
        linked |= set(re.findall(r"'settings', page: '(\w+)'", read(path))) | set(re.findall(r"settings/(\w+)\"", read(path)))
        linked |= set(re.findall(r"data-page=\"(\w+)\"", read(path)))
    assert linked and linked <= set(ids), linked - set(ids)


def test_what_the_pages_load_is_there():
    for path in PAGES:
        for link in re.findall(r"(?:src|href)=\"([^\"$#{][^\"]*)\"", read(path)):
            if not link.startswith(("http:", "https:", "data:")):
                assert os.path.exists(os.path.normpath(os.path.join(os.path.dirname(path), link))), f"{name(path)} loads {link}"
    for path in STYLES + PAGES:
        for link in re.findall(r"url\(\"?'?([^\"')$#{]+)", read(path)):
            if not link.startswith("data:"):
                assert os.path.exists(os.path.normpath(os.path.join(os.path.dirname(path), link))), f"{name(path)} uses {link}"


def test_nothing_is_drawn_that_makes_the_board_slow():
    """The board has no graphics card that JStarx can use: every blur and every see-through layer is work for the processor."""
    for path in SCRIPTS + PAGES + STYLES:
        text = read(path)
        for slow in ("shadowBlur", "backdrop-filter", "filter: blur", "filter:blur", "mix-blend-mode", "will-change"):
            assert slow not in text, f"{name(path)} uses {slow}"
        for shadow in re.findall(r"box-shadow:\s*([^;}]+)", text):
            # x, y, then the blur: it has to be 0 (or not there)
            for one in re.split(r",(?![^(]*\))", shadow):
                sizes = re.findall(r"(?<![\w#.(-])(-?[\d.]+)(?:px|rem|em)?(?![\w%.)])", re.sub(r"(?:rgba?|var|calc)\([^)]*\)|#[0-9a-fA-F]+", "", one))
                assert len(sizes) < 3 or float(sizes[2]) == 0, f"{name(path)} has a blurred shadow: {one.strip()}"


def test_the_pages_work_in_the_old_browser_of_jetpack():
    """JetPack 4.6.1 has WebKitGTK 2.32, which does not know these yet."""
    for path in SCRIPTS + PAGES + STYLES:
        text = read(path)
        for new in (r"aspect-ratio:", r"(?<![\w-])inset:", r"\.at\(", r"\.replaceAll\(", r"structuredClone\(", r"\?\?=", r"\|\|=", r":has\("):
            assert not re.search(new, text), f"{name(path)} uses {new}"


def test_no_page_waits_for_the_mouse_to_leave_the_document():
    """WebKitGTK never sends these to the document. The shell tells it instead (mouse-came, mouse-left)."""
    for path in SCRIPTS:
        assert not re.search(r"document(?:\.documentElement|\.body)?\.addEventListener\('mouse(?:enter|leave)'", read(path)), name(path)


def test_the_old_look_is_gone():
    old = re.compile(r"liquid glass|launchpad-|\bglass\b|Inter Variable|#a855f7|#ff9f43|#0d0620|nebula", re.I)
    for path in SCRIPTS + PAGES + STYLES:
        assert not old.search(read(path)), f"{name(path)}: {old.search(read(path)).group(0)}"
        emoji = re.search("[\U0001F300-\U0001FAFF\u2600-\u26FF\u2B50\u2728]", read(path))
        assert not emoji, f"{name(path)} has {emoji.group(0)}"


def test_every_script_can_be_read():
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        pytest.skip("needs node")
    for path in SCRIPTS:
        r = subprocess.run([node, "--check", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        assert r.returncode == 0, f"{name(path)}: {r.stderr[:500]}"


def test_cards_wait_until_their_picture_has_arrived():
    """A card that grows before it was painted flashes in full first (seen on the board's kind of screen)."""
    common, overlay = read(os.path.join(WEB, "shell", "common.js")), read(os.path.join(WEB, "shell", "overlay.js"))
    assert re.search(r"painted\b.*shell\.ping", common, re.S) and "Shell.painted()" in overlay


def test_clocks_follow_a_jump_of_the_time_and_another_zone():
    """A Jetson has no battery for its clock: the time is wrong until the internet is there, and then it jumps."""
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        pytest.skip("needs node")
    text = read(os.path.join(WEB, "common", "starx.js"))
    start = text.index("StarX.everyMinute = function")
    code = """
      let now = 999999960000 + 7000, zone = 0, due = null, shown = [];   // 7 seconds past a minute
      class Clock extends Date { constructor() { super(now + zone); } static now() { return now; } }
      const StarX = {};
      (function (Date, setTimeout) { %s })(Clock, (fn, ms) => { due = [now + ms, fn]; });
      const until = t => { while (due[0] <= t) { const [at, fn] = due; now = at; fn(); } now = t; };
      StarX.everyMinute(() => shown.push(now));
      const steps = [shown.length];
      until(now + 52000); steps.push(shown.length);                 // still the same minute
      until(now + 1500); steps.push(shown.length);                  // the next one
      now += 86400000 * 400; due[0] += 86400000 * 400;              // the internet sets the clock: 400 days later
      until(now + 5000); steps.push(shown.length);
      zone = 3600000 * 9; until(now + 5000); steps.push(shown.length);  // Tokyo
      until(now + 3000); steps.push(shown.length);
      console.log(JSON.stringify(steps));
    """ % text[start:text.index("\n  };\n", start) + 5]
    r = subprocess.run([node, "-e", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=30)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [1, 1, 2, 3, 4, 4]


def test_store_apps_say_who_they_are():
    for manifest in glob.glob(LAYER + "/store/apps/*/app.json"):
        info = json.loads(read(manifest))
        folder = os.path.dirname(manifest)
        assert info["id"] == os.path.basename(folder) and info["version"].count(".") == 2
        assert os.path.exists(os.path.join(folder, info.get("entry", "index.html"))) and os.path.exists(os.path.join(folder, info.get("icon", "icon.svg")))
