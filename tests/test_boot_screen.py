"""The boot screen: when the board shows it, the pictures it needs, and the same mat in all places.

Run: python3 -m pytest -q tests
"""
import os
import re
import shutil
import struct
import subprocess
import zlib

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = os.path.join(ROOT, "os-22", "boot-screen.sh")
THEME = os.path.join(ROOT, "os-22", "plymouth", "jstarx")


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def png(path):
    """(width, height, rows of (r, g, b)) of an 8 bit PNG, without any library."""
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    at, body, palette = 8, b"", None
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        part = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width, height, depth, colour, _, _, laced = struct.unpack(">IIBBBBB", part)
        elif kind == b"PLTE":
            palette = [tuple(part[i:i + 3]) for i in range(0, len(part), 3)]
        elif kind == b"IDAT":
            body += part
        at += 12 + size
    assert depth == 8 and not laced, path
    n = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    raw, rows, before = zlib.decompress(body), [], bytearray(width * n)
    for y in range(height):
        start = y * (width * n + 1)
        how, line = raw[start], bytearray(raw[start + 1:start + 1 + width * n])
        for i in range(len(line)):
            a, b, c = line[i - n] if i >= n else 0, before[i], before[i - n] if i >= n else 0
            if how == 1:
                line[i] = (line[i] + a) & 255
            elif how == 2:
                line[i] = (line[i] + b) & 255
            elif how == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif how == 4:
                p = a + b - c
                line[i] = (line[i] + (a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c)) & 255
        before = line
        rows.append([palette[v] if colour == 3 else (v, v, v) for v in line] if n == 1 else [tuple(line[i:i + 3]) for i in range(0, len(line), n)])
    return width, height, rows


def hexa(colour):
    return "#%02x%02x%02x" % tuple(colour)


# ---------------------------------------------------------------- should it be shown?
class Start:
    """boot-screen.sh, one start of the computer after the other."""

    def __init__(self, tmp_path):
        self.note, self.seen, self.id, self.count = tmp_path / "state" / "boot-screen", tmp_path / "seen", tmp_path / "boot_id", 0
        self.env = dict(os.environ, JSTARX_BOOT_SCREEN=str(self.note), JSTARX_SEEN=str(self.seen), JSTARX_BOOT_ID=str(self.id))

    def leaving(self):
        """The same start ends: is there a picture while the board restarts or switches off?"""
        return subprocess.run(["bash", CHECK, "leaving"], env=self.env, timeout=10).returncode == 0

    def __call__(self, used):
        """Start once. used: somebody clicked around on the desk afterwards. True when the boot screen was shown."""
        self.count += 1
        self.id.write_text(f"start-{self.count}\n")
        shown = subprocess.run(["bash", CHECK], env=self.env, timeout=10).returncode == 0
        if used:
            self.seen.write_text(f"start-{self.count}\n")
        return shown


@pytest.fixture
def start(tmp_path):
    return Start(tmp_path)


def test_it_stays_once_somebody_used_the_desk_after_it(start):
    assert [start(used=True) for _ in range(4)] == [True] * 4
    assert start.note.read_text() == "works\n"
    assert start(used=False) is True  # one evening without a click changes nothing any more


def test_it_switches_itself_off_when_the_screen_stays_black_after_it(start):
    assert start(used=False) is True      # tried: black screen, nobody could click
    assert start(used=True) is False      # left out: now the desk is there
    assert start(used=True) is False and start.note.read_text() == "off\n"
    assert [start(used=True) for _ in range(3)] == [False] * 3


def test_switching_off_only_waits_for_a_picture_where_the_boot_screen_works(start):
    assert start(used=False) is True and start.leaving() is True     # being tried right now
    assert start(used=True) is False and start.leaving() is False    # left out
    assert start(used=True) is False and start.leaving() is False    # off
    start.note.write_text("again\n")                                 # switched on again in Settings
    assert start(used=True) is True and start.leaving() is True
    note = start.note.read_text()
    assert start.leaving() is True and start.note.read_text() == note  # asking changes nothing
    assert start(used=True) is True and start.note.read_text() == "works\n" and start.leaving() is True


def test_nothing_waits_long_for_the_boot_screen():
    """If Plymouth ever hangs on the board's screen memory, starting and switching off must go on."""
    module = read("os-22", "modules", "bootscreen.nix")
    leaving = re.search(r"leaving = mode: \{(.*?)\n  \};", module, re.S).group(1)
    assert int(re.search(r'TimeoutStartSec = "(\d+)s"', leaving).group(1)) <= 10 and '"${check} leaving"' in leaving
    script = re.search(r"script = ''(.*?)'';", module, re.S).group(1)
    calls = re.findall(r"(?:timeout (\d+) )?plymouth (?:--ping|quit)", script)
    assert len(calls) == 2 and all(calls), "every question to Plymouth needs a time limit"
    limit = int(re.search(r"jstarx-boot-screen-done = \{.*?TimeoutStartSec = \"(\d+)s\"", module, re.S).group(1))
    assert sum(int(c) for c in calls) < limit  # so the kill at the end always runs


def test_when_nobody_was_there_it_tries_again(start):
    assert [start(used=False) for _ in range(4)] == [True, False, True, False]
    assert start(used=True) is True and start(used=True) is True and start.note.read_text() == "works\n"


def test_an_old_note_of_somebody_who_was_there_does_not_count(start):
    start.seen.write_text("start-of-last-year\n")
    assert start(used=False) is True
    assert start(used=False) is False


def test_it_is_not_shown_when_it_cannot_remember(tmp_path):
    start = Start(tmp_path)
    (tmp_path / "state").write_text("a file where the folder should be")
    assert start(used=True) is False  # a card that cannot be written: nothing is tried


def test_the_desk_writes_the_note_where_the_boot_screen_looks():
    where = re.search(r"JSTARX_SEEN:-([^}]+)", read("os-22", "boot-screen.sh")).group(1)
    assert where == "/home/storm/.local/share/jstarx/seen"
    assert 'os.path.join(paths.DATA, "seen")' in read("layer", "starx", "shell.py")
    assert re.search(r'DATA = .*"\.local", "share"\)?.*"jstarx"', read("layer", "starx", "paths.py"))


# ---------------------------------------------------------------- the pictures
def test_every_picture_of_the_boot_screen_is_there():
    script = read("os-22", "plymouth", "jstarx", "jstarx.script")
    used = set(re.findall(r"(?:Image|part)\(\"([^\"]+)\"\)", script))
    assert len(used) >= 9
    there = {n for n in os.listdir(THEME) if n.endswith(".png")}
    assert used == there, used ^ there
    assert png(os.path.join(THEME, "background.png"))[:2] == (1920, 1080)
    assert script.count("{") == script.count("}") and script.count("(") == script.count(")")


def test_the_mat_looks_the_same_from_the_boot_screen_to_the_desk():
    """Three programs draw it: the boot screen, the start of the desktop (mat.png as tiles) and the desk itself."""
    art = read("layer", "web", "common", "art.js")
    mat = re.search(r"\n    mat\(c, o\) \{(.*?)\n    \},", art, re.S).group(1)
    base = re.search(r"fillStyle = '(#\w{6})'", mat).group(1)
    minor, major = re.search(r"grid\(c, o, '(#\w{6})', '(#\w{6})'\)", mat).groups()
    width, height, tile = png(os.path.join(ROOT, "layer", "assets", "mat.png"))
    assert (width, height) == (200, 200)  # five squares of 40 dots
    for x, want in ((114, major), (115, major), (116, base), (154, minor), (155, base), (194, minor)):
        assert hexa(tile[60][x]) == want, x  # the desk's first line is at 114 on a screen of 1920x1080 (82 for the rail, 32 for the ruler)
    for y, want in ((32, major), (33, major), (34, base), (72, minor), (73, base)):
        assert hexa(tile[y][130]) == want, y
    _, _, boot = png(os.path.join(THEME, "background.png"))
    for y in (300, 432, 433, 472, 700, 912):  # the boot screen also has angle lines: a few dots per row may differ
        same = sum(boot[y][x] == tile[y % 200][x % 200] for x in range(114, 1700))
        assert same > 0.97 * (1700 - 114), (y, same)
    top = re.search(r"SetBackgroundTopColor\(([\d.]+), ([\d.]+), ([\d.]+)\)", read("os-22", "plymouth", "jstarx", "jstarx.script")).groups()
    assert all(abs(round(float(v) * 255) - int(base[1 + 2 * i:3 + 2 * i], 16)) <= 1 for i, v in enumerate(top))


def test_the_desk_starts_at_the_dot_the_mat_expects():
    node = shutil.which("node") or shutil.which("nodejs")
    if not node:
        pytest.skip("needs node")
    code = """
const fs = require('fs'), rects = [];
const ctx = new Proxy({}, { get: (t, k) => k === 'fillRect' ? (x, y, w, h) => rects.push([t.fillStyle, x, y, w, h]) : k === 'measureText' ? () => ({ width: 100 }) : k in t ? t[k] : () => {}, set: (t, k, v) => (t[k] = v, true) });
global.window = global; global.addEventListener = () => {}; global.document = { fonts: { load: () => Promise.resolve() }, addEventListener() {} };
global.StarX = { settings: {}, on() {}, ctx: {} }; global.Path2D = class { };
eval(fs.readFileSync(process.argv[1], 'utf8'));
StarX.art.paintMat({ width: 1920, height: 1080, getContext: () => ctx }, 'mat', { unit: 40, left: 82, things: false });
console.log(JSON.stringify(rects.filter(r => r[0] === '#47877b').slice(0, 3)));
process.exit(0);
"""
    out = subprocess.run([node, "-e", code, os.path.join(ROOT, "layer", "web", "common", "art.js")], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         universal_newlines=True)
    assert out.stdout.strip() == '[["#47877b",114,32,2,1048],["#47877b",314,32,2,1048],["#47877b",514,32,2,1048]]', out.stderr[:800]


# ---------------------------------------------------------------- who starts when (os-22/modules)
def service(text, name):
    """The body of systemd.services.<name> = { ... } in a Nix file."""
    at = text.index(f"systemd.services.{name} = {{")
    depth, i = 0, text.index("{", at)
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
    raise AssertionError(name)


def test_the_screen_goes_from_one_to_the_other_in_order():
    module = read("os-22", "modules", "bootscreen.nix")
    hand = service(module, "jstarx-boot-screen-done")
    for after in ("plymouth-start.service", "jstarx-repair.service"):
        assert after in re.search(r"after = \[([^]]*)\]", hand).group(1)
    for before in ("display-manager.service", "plymouth-quit.service"):
        assert before in re.search(r"before = \[([^]]*)\]", hand).group(1)
    assert "plymouth quit --retain-splash" in hand  # the last picture stays until the desk is there
    assert 'plymouth-read-write.after = [ "plymouth-start.service" ]' in module  # or it never learns how long a start takes
    assert "hsetroot" in module and "layer/assets/mat.png" in module
    assert "--tty=tty7" in module  # the same screen as the desktop


def test_a_new_card_grows_and_gets_its_swap_file_on_the_first_start():
    board = read("os-22", "modules", "jstarx.nix") + read("os-22", "modules", "sd-image.nix") if os.path.exists(
        os.path.join(ROOT, "os-22", "modules", "sd-image.nix")) else "".join(read("os-22", "modules", n) for n in sorted(os.listdir(os.path.join(ROOT, "os-22", "modules"))))
    assert "partx -u" in board  # the running kernel has to hear about the bigger partition, or the card only grows at the second start
