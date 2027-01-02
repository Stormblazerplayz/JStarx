"""Every setting can be found by its name: in Settings, in Start, and by typing on the desk.

web/common/pages.js lists the pages and the names of their settings for the search; web/apps/settings/settings.js draws
them. Nothing else keeps the two together, so this test reads both.

Run: python3 -m pytest -q tests/test_settings_search.py
"""
import json
import os
import re
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "layer", "web")
TEXT = r"'((?:[^'\\]|\\.)*)'"

# headlines that say nothing by themselves: nobody types them to find a setting
NOT_SEARCHED = {"The rail", "The island", "Before", "Now"}


def read(*path):
    with open(os.path.join(WEB, *path), encoding="utf-8") as f:
        return f.read()


def pages():
    """The list in pages.js: {id: {name, about, words, sets}}."""
    found = {}
    for entry in re.findall(r"^    (\{ id: .*?\},)$", read("common", "pages.js"), re.S | re.M):
        one = {key: text for key, text in re.findall(r"\b(id|name|about|words): " + TEXT, entry)}
        sets = re.search(r"sets: \[(.*?)\]", entry, re.S)
        one["sets"] = re.findall(TEXT, sets.group(1)) if sets else []
        found[one["id"]] = one
    return found


def drawn():
    """What settings.js draws: {page: names of its settings and headlines}."""
    js = read("apps", "settings", "settings.js")
    body = js[js.index("const PAGES = {"):]
    body = body[:body.index("\n  };")]
    parts = re.split(r"^    (\w+): \{$", body, flags=re.M)[1:]
    found = {}
    for page, code in zip(parts[::2], parts[1::2]):
        names = re.findall(r"\b(?:set|section)\(" + TEXT, code) + re.findall(r"\b(?:setting|slide)\('[^']*', " + TEXT, code)
        names += [name for _, name in re.findall(r"\['(low|saver|balanced|performance|extreme)', " + TEXT, code)]
        found[page] = [n for n in names if n]
    return found


def words(text):
    return [w for w in re.split(r"[\s,.:;!?()/]+", re.sub("[-'\u2019]", "", text.lower())) if w]


def fits(typed, name, about=""):
    """StarX.fits in web/common/starx.js."""
    want, here = words(typed), words(name)
    if not want:
        return 9
    if " ".join(here).startswith(" ".join(want)):
        return 0
    if all(any(x.startswith(w) for x in here) for w in want):
        return 1
    if "".join(want) in "".join(here):
        return 2
    return 3 if all(any(x.startswith(w) for x in here + words(about)) for w in want) else 9


def find(typed, listed):
    """StarX.findPages in web/common/pages.js: [(page, setting)], the best first."""
    found = []
    for page in listed.values():
        s = fits(typed, page["name"], page["about"] + " " + page["words"])
        one = min(((fits(typed, name), i, name) for i, name in enumerate(page["sets"])), default=(9, 0, ""))
        if one[0] < s:
            found.append((one[0], page["id"], one[2]))
        else:
            s = s if s < 9 else fits(typed, page["name"], " ".join([page["about"], page["words"]] + page["sets"]))
            found.append((s, page["id"], ""))
    return [(page, name) for s, page, name in sorted((f for f in found if f[0] < 9), key=lambda f: f[0])]


def test_settings_and_its_search_know_the_same_pages():
    assert list(pages()) == list(drawn()) and len(pages()) == 13


def test_every_setting_is_found_by_its_name():
    listed, lost = pages(), []
    for page, names in drawn().items():
        assert names, page
        lost += [(page, name) for name in names if name not in NOT_SEARCHED and page not in [p for p, _ in find(name, listed)]]
    assert lost == [], "web/common/pages.js does not know these settings"


def test_the_search_never_points_at_a_setting_that_is_not_there():
    shown = drawn()
    for page in pages().values():
        assert [name for name in page["sets"] if name not in shown[page["id"]]] == [], page["id"]


@pytest.mark.parametrize("typed, first", [
    ("wifi", ("wifi", "")), ("Wi-Fi", ("wifi", "")), ("wi fi", ("wifi", "")), ("quiet", ("rail", "Quiet")), ("swing", ("rail", "Swing on their hooks")),
    ("fan", ("power", "")), ("password", ("you", "Password")), ("24 hours", ("you", "24 hours")), ("dark", ("desk", "")), ("tv", ("screen", "")),
    ("full power", ("power", "Full power")), ("boot screen", ("screen", "")), ("tokenizer", ("spark", "")), ("time zone", ("you", "")),
    ("volume", ("sound", "")), ("reset", ("repair", "")), ("update", ("updates", "")), ("swing tools", ("rail", "")), ("dock", ("rail", ""))])
def test_what_somebody_types_finds_the_right_page(typed, first):
    assert find(typed, pages())[0] == first


@pytest.mark.parametrize("typed", ["", "  ", "?", "blockchain", "wifi zebra"])
def test_nothing_is_found_for_nothing(typed):
    assert find(typed, pages()) == []


@pytest.mark.skipif(not shutil.which("node"), reason="Node is only used to compare; the board and the build server have none")
def test_this_test_searches_like_the_real_search(tmp_path):
    """The real starx.js and pages.js, with a tiny stand-in for the browser."""
    listed, asked = pages(), ["wifi", "wi fi", "boot scr", "swing tools", "x", "", "?", "ful", "24", "go back", "Don't", "a", "the"]
    asked += [name for names in drawn().values() for name in names]
    script = tmp_path / "search.js"
    script.write_text("""
const fs = require('fs'), vm = require('vm');
const el = () => ({ style: {}, dataset: {}, classList: { add() {}, remove() {}, toggle() {} }, appendChild() {}, setAttribute() {}, addEventListener() {} });
const win = { addEventListener() {}, innerWidth: 1920, innerHeight: 1080, screen: { width: 1920, height: 1080 }, performance, setTimeout() {}, clearTimeout() {},
  setInterval() {}, requestAnimationFrame() {}, console, matchMedia: () => ({ matches: false, addEventListener() {} }), __ctx: {} };
win.window = win;
win.document = Object.assign(el(), { documentElement: el(), body: el(), querySelectorAll: () => [], querySelector: () => null, createElement: el, readyState: 'complete', fonts: { load: async () => [] } });
vm.createContext(win);
for (const f of process.argv.slice(3)) vm.runInContext(fs.readFileSync(f, 'utf8'), win, { filename: f });
console.log(JSON.stringify(JSON.parse(process.argv[2]).map(q => win.StarX.findPages(q).map(x => [x.page.id, x.set]))));
""", encoding="utf-8")
    out = subprocess.run(["node", str(script), json.dumps(asked), os.path.join(WEB, "common", "starx.js"), os.path.join(WEB, "common", "pages.js")],
                         stdout=subprocess.PIPE, universal_newlines=True, check=True, timeout=60).stdout
    for typed, real in zip(asked, json.loads(out)):
        assert [list(x) for x in find(typed, listed)] == real, typed
