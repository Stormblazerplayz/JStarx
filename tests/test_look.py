"""The look outside the pages: window borders, programs made with GTK, Firefox, the keys and the generated files.

Run: python3 -m pytest -q tests
"""
import filecmp
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = os.path.join(ROOT, "layer")
THEMES = os.path.join(LAYER, "assets", "themes")
OB = "{http://openbox.org/3.4/rc}"


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def files(folder):
    found = {}
    for base, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            found[os.path.relpath(os.path.join(base, name), folder)] = os.path.join(base, name)
    return found


# ---------------------------------------------------------------- files made by a script
@pytest.fixture(scope="module")
def made_again(tmp_path_factory):
    """Everything that the scripts in tools/ make, made once more in a copy. (The boot screen needs a browser: not here.)"""
    copy = tmp_path_factory.mktemp("again")
    for part in ("tools", "layer", "logos"):
        shutil.copytree(os.path.join(ROOT, part), str(copy / part), ignore=shutil.ignore_patterns("__pycache__"))
    for made in ("layer/assets/themes", "layer/web/icons"):
        shutil.rmtree(str(copy / made))
        os.makedirs(str(copy / made))
    for script in ("make_look.py", "make_icons.py", "make_logos.py", "make_store.py"):
        r = subprocess.run([sys.executable, str(copy / "tools" / script)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        assert r.returncode == 0, r.stdout
    return str(copy)


@pytest.mark.parametrize("folder, script", [("layer/assets", "make_look.py"), ("layer/web/icons", "make_icons.py"),
                                            ("layer/store", "make_store.py"), ("logos", "make_logos.py")])
def test_made_files_are_what_their_script_makes(made_again, folder, script):
    here, again = files(os.path.join(ROOT, folder)), files(os.path.join(made_again, folder))
    assert sorted(here) == sorted(again), f"run tools/{script}"
    for name in here:
        assert filecmp.cmp(here[name], again[name], shallow=False), f"{folder}/{name} was changed by hand, or tools/{script} was not run"


def test_the_two_images_carry_the_same_files():
    same = [("os/plymouth", "os-22/plymouth")]
    for one, other in same:
        a, b = files(os.path.join(ROOT, one)), files(os.path.join(ROOT, other))
        assert a and sorted(a) == sorted(b), one
        for name in a:
            assert filecmp.cmp(a[name], b[name], shallow=False), f"{one}/{name}"
    assert read("os-22", "config", "openbox", "rc.xml") == read("jetpack", "files", "openbox", "rc.xml")
    assert read("os", "pkgs", "theme.nix") == read("os-22", "pkgs", "theme.nix")
    a, b = files(os.path.join(ROOT, "os", "pkgs", "jstarx-core")), files(os.path.join(ROOT, "os-22", "pkgs", "jstarx-core"))
    assert sorted(a) == sorted(b)
    other = [name for name in a if not filecmp.cmp(a[name], b[name], shallow=False)]
    assert other == [os.path.join("jstarx_core", "sysupdate.py")]  # the board installs another kind of release


def test_all_parts_have_the_same_version():
    version = re.search(r'"version": "([\d.]+)"', read("layer", "layer.json")).group(1)
    for tree in ("os", "os-22"):
        assert f'__version__ = "{version}"' in read(tree, "pkgs", "jstarx-core", "jstarx_core", "__init__.py"), tree
        for nix in (("pkgs", "jstarx-core", "package.nix"), ("pkgs", "runtime.nix")):
            assert f'version = "{version}"' in read(tree, *nix), (tree, nix)


# ---------------------------------------------------------------- window borders
def test_both_papers_have_every_part_of_the_theme():
    white, night = files(os.path.join(THEMES, "JStarx")), files(os.path.join(THEMES, "JStarx-night"))
    assert sorted(white) == sorted(night)
    for need in ("gtk-3.0/gtk.css", "gtk-3.0/gtk-dark.css", "openbox-3/themerc", "openbox-3/close.xbm", "labwc/themerc", "labwc/close-active.svg"):
        assert need in white, need
    for name in white:
        if not name.endswith(".xbm") and name != "gtk-3.0/gtk-dark.css":
            assert not filecmp.cmp(white[name], night[name], shallow=False), name


def test_gtk_draws_the_tab_without_hard_edged_gradients():
    """GTK 3 draws a gradient with hard stops in dots at the wrong place (seen on the real desk): plain blocks instead."""
    for name, path in files(THEMES).items():
        if name.endswith(".css"):
            with open(path, encoding="utf-8") as f:
                for gradient in re.findall(r"linear-gradient\(([^;{}]*?)\)(?=[,;\s])", f.read()):
                    assert not re.search(r"\d+px", gradient), f"{name}: {gradient}"
    source = read("layer", "starx", "app.py")
    for gradient in re.findall(r"linear-gradient\((.*?)\)", source):
        assert not re.search(r"\d+px", gradient), gradient


def test_title_bars_stay_inside_the_frame_of_their_window():
    css = read("layer", "assets", "themes", "JStarx", "gtk-3.0", "gtk.css")
    rule = re.search(r"\.solid-csd headerbar:dir\(ltr\)[^{]*\{([^}]*)\}", css).group(1)
    assert "margin: 0" in rule


# ---------------------------------------------------------------- openbox (the board and JetPack)
@pytest.fixture(scope="module")
def openbox():
    return ET.parse(os.path.join(ROOT, "os-22", "config", "openbox", "rc.xml")).getroot()


def contexts(openbox):
    found = {}
    for context in openbox.iter(OB + "context"):
        for name in context.get("name").split():
            for bind in context.iter(OB + "mousebind"):
                found.setdefault(name, {}).setdefault((bind.get("button"), bind.get("action")), []).extend(
                    a.get("name") for a in bind.iter(OB + "action"))
    return found


def test_the_mouse_works_on_every_part_of_a_window(openbox):
    """Without a mouse section openbox ignores the mouse: no button on a title bar would do anything."""
    c = contexts(openbox)
    assert c["Close"]["Left", "Click"] == ["Close"] and c["Iconify"]["Left", "Click"] == ["Iconify"]
    assert c["Maximize"]["Left", "Click"] == ["ToggleMaximize"] and c["Titlebar"]["Left", "DoubleClick"] == ["ToggleMaximize"]
    for edge in ("Top", "Left", "Right", "Bottom", "TLCorner", "TRCorner", "BLCorner", "BRCorner"):
        assert c[edge]["Left", "Drag"] == ["Resize"], edge
    assert "Focus" in c["Client"]["Left", "Press"] and "Raise" in c["Client"]["Left", "Press"]
    assert c["Desktop"]["Left", "Press"] == ["Focus"]  # so that you can type on the desk


def test_a_full_window_can_be_pulled_down_by_its_bar(openbox):
    """openbox refuses to move a full window: it has to be made smaller first."""
    drag = contexts(openbox)["Titlebar"]["Left", "Drag"]
    assert drag == ["If", "Unmaximize", "MoveResizeTo", "Move"]


def test_apps_open_full_and_the_cards_of_the_shell_do_not(openbox):
    rules = {(a.get("title"), a.get("type")): a for a in openbox.iter(OB + "application")}
    assert rules[None, "normal"].find(OB + "maximized").text == "yes"
    overlay = rules["starx-overlay", None]
    assert overlay.find(OB + "maximized").text == "no" and overlay.find(OB + "decor").text == "no"


def test_the_title_bar_of_other_programs_is_as_high_as_ours():
    """openbox adds 11 dots above and below the text, which makes 48, and 2 for the line under it."""
    themerc = read("layer", "assets", "themes", "JStarx", "openbox-3", "themerc")
    assert "padding.height: 11" in themerc and "border.width: 2" in themerc and "window.handle.width: 8" in themerc
    labwc = read("layer", "assets", "themes", "JStarx", "labwc", "themerc")
    assert re.search(r"window\.titlebar\.padding\.height:\s*\d+|titlebar\.height:\s*\d+", labwc)


def test_font_names_end_where_pango_expects_it():
    """Without the comma, "Barlow Semi Condensed 12" is read as the font "Barlow" in the width "Semi Condensed"."""
    found = 0
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", "tests", "logos")]
        for name in names:
            if name.endswith((".nix", ".sh", ".ini", ".py")) or "session" in name:
                with open(os.path.join(base, name), encoding="utf-8", errors="replace") as f:
                    for line in f:
                        if re.search(r"gtk-font-name|gtk-font", line) and "Barlow Semi Condensed" in line:
                            found += 1
                            assert "Barlow Semi Condensed, 1" in line, f"{name}: {line.strip()}"
    assert found >= 2


# ---------------------------------------------------------------- keys
def super_keys_openbox(openbox):
    return {k.get("key"): " ".join([a.get("name") for a in k.iter(OB + "action")] + [c.text for c in k.iter(OB + "command")])
            for k in openbox.iter(OB + "keybind")}


def super_keys_labwc():
    root = ET.parse(os.path.join(ROOT, "os", "config", "labwc", "rc.xml")).getroot()
    return {k.get("key"): " ".join(f"{a.get('name')} {a.get('command') or ''}".strip() for a in k.iter("action")) for k in root.iter("keybind")}


def test_both_desktops_have_the_same_keys(openbox):
    x11, wayland = super_keys_openbox(openbox), super_keys_labwc()
    mine = {k for k in x11 if k.startswith("W-")} | {"Print", "XF86AudioMute"}
    assert mine <= set(wayland), mine - set(wayland)
    for key in mine:
        for command in re.findall(r"starx-ctl [a-z]+(?: [a-z]+)?", x11[key]):
            assert command in wayland[key], key


def test_every_command_behind_a_key_exists(openbox):
    shell = read("layer", "starx", "shell.py")
    panels = re.search(r"PANELS = [({](.*?)[)}]", shell, re.S).group(1)
    known = set(re.findall(r'"(\w+)"', panels)) | set(re.findall(r'cmd == "([\w-]+)"', shell))
    used = set()
    for text in list(super_keys_openbox(openbox).values()) + list(super_keys_labwc().values()) + [read("os", "config", "labwc", "menu.xml")]:
        used |= set(re.findall(r"starx-ctl ([a-z-]+)", text))
    assert {"start", "launchpad", "control", "spark", "power", "launch", "osd", "notify"} <= used
    assert used <= known, used - known


def test_the_guide_tells_the_keys_that_exist(openbox):
    names = {"space": "Space", "Return": "Enter"}
    told = set(re.findall(r"`Super \+ (\w+)`", read("README.md")))
    here = {names.get(k[2:], k[2:].title() if len(k) > 3 else k[2:].upper()) for k in super_keys_openbox(openbox) if k.startswith("W-")}
    assert told == here


# ---------------------------------------------------------------- the guide
def test_the_guide_only_names_files_that_exist():
    for page in ("README.md", "jetpack/README.md"):
        text, folder = read(page), os.path.dirname(os.path.join(ROOT, page))
        for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)#\s]+)", text) + re.findall(r"<img[^>]* src=\"(?!https?:)([^\"]+)\"", text):
            assert os.path.exists(os.path.join(folder, link)), f"{page} links to {link}"


# ---------------------------------------------------------------- fonts
def test_the_layer_brings_its_own_fonts():
    """A new desk can arrive on a card whose system is older and does not have these fonts."""
    css = read("layer", "web", "common", "theme.css")
    used = re.findall(r"url\(\"?'?([^\"')]+\.ttf)", css)
    assert len(used) >= 5
    for font in used:
        path = os.path.normpath(os.path.join(LAYER, "web", "common", font))
        with open(path, "rb") as f:
            assert f.read(4) in (b"\x00\x01\x00\x00", b"true", b"OTTO"), font
    licence = read("layer", "assets", "fonts", "OFL.txt")
    assert "SIL OPEN FONT LICENSE" in licence and "Barlow" in licence and "JetBrains" in licence


# ---------------------------------------------------------------- Firefox
def test_firefox_keeps_its_buttons_clear_of_the_island():
    css = read("layer", "assets", "firefox", "userChrome.css")
    assert css.count("{") == css.count("}") and "--jx-bar" in css and "prefers-color-scheme: dark" in css
    prefs = read("layer", "assets", "firefox", "user.js")
    assert 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);' in prefs  # without it Firefox ignores the file
    for line in prefs.splitlines():
        assert not line.strip() or line.startswith("//") or re.fullmatch(r'user_pref\("[\w.-]+", (?:true|false|-?\d+|"[^"]*")\);(?:\s*//.*)?', line), line
