"""Nothing gets lost: windows that close, apps that are still being installed, files that break, and odd messages to the desk.

Run: python3 -m pytest -q tests/test_windows.py
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
from unittest import mock

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = os.path.join(ROOT, "layer")


def put(path, text):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with open(str(path), "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text))


def text_of(path):
    with open(str(path), encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------- the window of an app
@pytest.fixture
def window(starx, monkeypatch):
    """An app window without its GTK parts, and a list of what it does."""
    module, api = starx("app"), starx("api")
    host = object.__new__(module.AppHost)
    host.did, host.timers = [], {}
    host.win, host.closing, host.patience = mock.MagicMock(), False, None
    for name in ("hide", "destroy", "present"):
        getattr(host.win, name).side_effect = lambda name=name: host.did.append(name)
    host.bridge = mock.MagicMock()
    host.bridge.emit.side_effect = lambda what, *a: host.did.append(what)
    host.api = module.AppApi("store", host)
    host.api.bridge = host.bridge
    monkeypatch.setattr(module.GLib, "timeout_add_seconds", lambda s, fn: host.timers.update({len(host.timers) + 1: (s, fn)}) or len(host.timers))
    monkeypatch.setattr(module.GLib, "source_remove", lambda n: host.timers.update({n: None}))
    monkeypatch.setattr(module.GLib, "timeout_add", lambda ms, fn: fn())
    host.told = []
    monkeypatch.setattr(module, "_notify_shell", host.told.append)
    monkeypatch.setattr(api, "_notify_shell", lambda command: None)
    host.module = module
    return host


def test_a_closed_window_is_gone_at_once_and_its_program_when_everything_is_saved(window):
    assert window._closing() is True  # GTK must not throw the page away
    window._closing()  # somebody is impatient
    assert window.did == ["hide", "closing"]
    window.api.m_app_saved()
    assert window.did == ["hide", "closing", "destroy"] and window.timers == {1: None}


def test_a_page_that_does_not_answer_gets_ten_seconds(window):
    window._closing()
    seconds, over = window.timers[1]
    assert seconds == 10 and over() is False
    assert window.did[-1] == "destroy"


def test_an_app_that_is_opened_again_while_it_closes_stays(window):
    window._closing()
    window.show("rail")
    window.api.m_app_saved()  # the answer to "closing" comes late
    assert window.did == ["hide", "closing", "present", "open-page"] and window.timers == {1: None}
    window._closing()
    window.api.m_app_saved()
    assert window.did[-1] == "destroy"


@pytest.mark.parametrize("broken", [None, "no internet"])
def test_an_installation_goes_on_when_the_store_is_closed(window, starx, monkeypatch, broken):
    store = starx("store")

    def install(*a):
        window._closing()
        window.api.m_app_saved()
        assert "destroy" not in window.did  # it waits for this
        if broken:
            raise RuntimeError(broken)
        return {"ok": True}
    monkeypatch.setattr(store, "install", install)
    if broken:
        with pytest.raises(RuntimeError):
            window.api.m_store_install("gimp")
    else:
        assert window.api.m_store_install("gimp") == {"ok": True}
    assert window.did == ["hide", "closing", "destroy"]
    command, _, message = window.told[0].partition(" ")
    message = json.loads(message)
    assert command == "notify" and message["summary"] == "GIMP"
    assert message["body"] == ("It could not be installed: no internet" if broken else "It is installed")


def test_an_open_store_says_it_itself(window, starx, monkeypatch):
    monkeypatch.setattr(starx("store"), "install", lambda *a: {"ok": True})
    window.api.m_store_install("gimp")
    assert window.told == [] and window.did == [] and window.api.installing == []


def test_every_page_answers_when_its_window_closes():
    """starx.js waits for what the page does on "closing", also when that fails, and then says "app.saved"."""
    js = text_of(os.path.join(LAYER, "web", "common", "starx.js"))
    part = js[js.index("__event(name, data) {"):]
    part = part[:part.index("    },\n")]
    assert "Promise.all" in part and "await f()" in part and "catch" in part and "this.send('app.saved')" in part
    for app in ("notes", "paint"):  # the two that hold something that was typed or drawn
        assert re.search(r"S\.on\('closing', \w+\)", text_of(os.path.join(LAYER, "store", "apps", app, app + ".js"))), app


def test_going_off_closes_every_app_but_the_one_that_asks(starx, monkeypatch):
    """Settings restarts the Jetson itself: closed first, it could not do that any more."""
    wm, now = starx("wm"), [0.0]
    real = wm._own_programs
    closed, running = [], [["7", "8"], ["8"], []]
    monkeypatch.setattr(wm, "windows", lambda: [{"app_id": a} for a in ("os.jstarx.notes", "os.jstarx.paint", "os.jstarx.settings", "firefox", "os.jstarx.notes")])
    monkeypatch.setattr(wm, "close_all", closed.append)
    monkeypatch.setattr(wm, "_own_programs", lambda: running.pop(0) if running else [])
    monkeypatch.setattr(wm.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(wm.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    wm.close_own_apps("settings")
    assert sorted(closed) == ["os.jstarx.notes", "os.jstarx.paint"] and running == []  # it waited for both
    monkeypatch.setattr(wm, "_own_programs", lambda: ["9"])
    wm.close_own_apps(wait=12)
    assert "os.jstarx.settings" in closed and 12 <= now[0] < 14  # one that hangs does not keep the Jetson on
    app = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()", "starx.app", "notes"], stdin=subprocess.PIPE)
    try:
        assert str(app.pid) in real()
        monkeypatch.setattr(wm.os, "getpid", lambda: app.pid)
        assert str(app.pid) not in real()  # the app that asks does not wait for itself
    finally:
        app.communicate()


def test_the_app_that_restarts_the_jetson_says_who_it_is(starx, monkeypatch):
    api, order, over = starx("api"), [], threading.Event()
    monkeypatch.setattr(api.wm, "close_own_apps", lambda mine=None, wait=12: order.append(("close", mine)))
    monkeypatch.setattr(api.subprocess, "Popen", lambda cmd, **kw: (order.append(tuple(cmd)), over.set()))
    api.Api(role="app", app_id="settings").m_session_action("reboot")
    assert over.wait(5) and order == [("close", "settings"), ("systemctl", "reboot")]
    with pytest.raises(ValueError):
        api.Api().m_session_action("format the card")


# ---------------------------------------------------------------- files that are kept twice
def test_a_damaged_file_comes_back_from_its_last_good_copy(starx, tmp_path):
    settings, path = starx("settings"), str(tmp_path / "notes.json")
    assert settings.read_kept(path) is None
    settings.write_kept(path, {"n": 1})
    settings.write_kept(path, {"n": 2})
    assert settings.read_kept(path) == {"n": 2}
    for damage in ("", "{\"n\": 2", "\0\0\0\0"):
        put(path, damage)
        assert settings.read_kept(path) == {"n": 1}, damage
    settings.write_kept(path, {"n": 3})  # the broken one never becomes the copy
    put(path, "")
    assert settings.read_kept(path) == {"n": 1}


def test_what_an_app_keeps_survives_a_damaged_file(starx):
    api = starx("api").Api(role="app", app_id="notes")
    api.m_appdata_set("notes", ["one"])
    api.m_appdata_set("notes", ["one", "two"])
    put(api._appdata_path(), "")
    assert api.m_appdata_get("notes") == ["one"]


# ---------------------------------------------------------------- apps from the store
@pytest.fixture
def shelf(starx, tmp_path, monkeypatch):
    """Apps of a layer of our own, so that the versions can be anything."""
    paths, apps = starx("paths"), starx("apps")
    monkeypatch.setattr(paths, "LAYER", str(tmp_path / "layer"))
    shutil.copytree(os.path.join(LAYER, "web", "icons"), str(tmp_path / "layer" / "web" / "icons"))

    def app(where, name, version):
        put(os.path.join(paths.USER_APPS if where == "mine" else os.path.join(paths.LAYER, "store", "apps"), name, "app.json"),
            {"id": name, "name": name.title(), "version": version} if version else "null")
    apps.put = app
    apps.shown = lambda: {a["id"]: (a["version"], "mine" if a["entry"].startswith(paths.USER_APPS) else "ours") for a in apps._user_web_apps()}
    return apps


def test_an_app_moves_along_with_the_look_of_the_desk(shelf):
    shelf.put("mine", "notes", "1.0.0")
    shelf.put("ours", "notes", "2.0.0")
    shelf.put("ours", "paint", "2.0.0")  # never installed
    assert shelf.shown() == {"notes": ("2.0.0", "ours")}
    shelf.put("mine", "notes", "2.10.0")  # from GitHub
    assert shelf.shown() == {"notes": ("2.10.0", "mine")}


def test_a_damaged_app_is_replaced_or_left_out_but_never_breaks_the_desk(shelf):
    shelf.put("mine", "notes", None)
    shelf.put("mine", "robots", None)
    shelf.put("mine", ".calc-x1y2", "1.0.0")  # an installation that was cut short
    shelf.put("ours", "notes", "2.0.0")
    assert shelf.shown() == {"notes": ("2.0.0", "ours")}


@pytest.fixture
def store(starx, monkeypatch):
    starx("paths").ensure_user_dirs()
    s = starx("store")
    s.asked = []
    monkeypatch.setattr(s, "_fetch", lambda url, timeout=30: s.asked.append(url) or b"something else")
    return s


def test_what_came_with_jstarx_is_installed_without_the_internet(store, starx):
    mine = starx("paths").USER_APPS
    put(os.path.join(mine, ".notes-old", "x"), "left from an installation that was cut short")
    assert store.install(store.entry("notes"), store.bundled()[1], "main", "x/y", lambda *a: None)["ok"]
    assert store.asked == [] and os.listdir(mine) == ["notes"]


def test_a_file_that_is_not_the_promised_one_is_never_installed(store, starx):
    newer = dict(store.entry("notes"), files=dict(store.entry("notes")["files"], **{"index.html": "0" * 64}))
    with pytest.raises(RuntimeError, match="safety check"):
        store.install(newer, store.bundled()[1], "main", "x/y", lambda *a: None)
    assert [u.rsplit("/", 1)[1] for u in store.asked] == ["index.html"]  # only what is different was asked for
    assert os.listdir(starx("paths").USER_APPS) == []


def test_an_app_for_a_newer_jstarx_waits_for_the_update(store):
    newer = dict(store.entry("notes"), needs="99.0.0")
    assert store.lacks(newer) == "newer" and store.lacks(store.entry("notes")) == ""
    with pytest.raises(RuntimeError, match="newer JStarx"):
        store.install(newer, store.bundled()[1], "main", "x/y", lambda *a: None)


@pytest.mark.parametrize("name", ["..", "../../.config", "/etc", "", ".", "a/b", "-rf", None])
def test_the_name_of_an_app_never_leads_out_of_its_folder(store, starx, name):
    keep = os.path.join(starx("paths").HOME, ".config", "mine")
    put(keep, "x")
    with pytest.raises(ValueError):
        store.uninstall(name)
    with pytest.raises(ValueError):
        store.install_web({"id": name, "name": "Bad", "files": {"x": "y"}}, "", "main", "x/y", lambda *a: None)
    assert os.path.exists(keep) and store.asked == []


def test_the_store_says_why_an_app_is_not_there(store, monkeypatch):
    why = {}
    monkeypatch.setattr(store.shutil, "which", lambda name: "/bin/nix")
    for version in ("22.05", "26.05"):
        monkeypatch.setattr(store.system, "os_release", lambda v=version: {"VERSION_ID": v})
        why[version] = {a["id"]: a["lacks"] for a in store.catalog()["apps"] if a["lacks"]}
    monkeypatch.setattr(store.shutil, "which", lambda name: None)
    why["jetpack"] = {a["id"]: a["lacks"] for a in store.catalog()["apps"] if a["lacks"]}
    assert why["22.05"] == {"claude-code": "system", "ai-kit": "system"} and why["26.05"] == {"data-kit": "other"}
    assert set(why["jetpack"].values()) == {"image"} and "gimp" in why["jetpack"] and "notes" not in why["jetpack"]
    monkeypatch.setattr(store.shutil, "which", lambda name: "/bin/nix")
    monkeypatch.setattr(store.system, "os_release", lambda: {"VERSION_ID": "22.05"})
    assert store.lacks({"type": "nix", "from": "22.05", "until": "22.05"}) == ""
    js = text_of(os.path.join(LAYER, "web", "apps", "store", "store.js"))
    said = js[js.index("const LACKS"):].split("\n")[0]
    assert all(re.search(rf"\b{k}: n =>", said) for k in ("newer", "image", "system"))


# ---------------------------------------------------------------- the desk listens
@pytest.fixture
def desk(starx, monkeypatch):
    module = starx("shell")
    sh = object.__new__(module.Shell)
    sh.module, sh.said = module, []
    sh.api, sh.surfaces, sh.ready_views, sh.overlay_panel, sh._pending_overlay = mock.MagicMock(), {}, set(), None, None
    sh.status_cache, sh.started, sh.idle = {}, 0, False
    monkeypatch.setattr(sh, "notify", lambda summary="", body="", **kw: sh.said.append((summary, body, kw)), raising=False)
    return sh


def test_an_odd_message_never_makes_the_desk_deaf(desk, starx):
    """The keys of the desktop (volume, start, every tool) come over this socket."""
    paths = starx("paths")
    desk._start_socket()

    def tell(data):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect(paths.SHELL_SOCKET)
        s.sendall(data)
        s.shutdown(socket.SHUT_WR)
        answers = []
        if data != b"gone":
            reader = threading.Thread(target=lambda: answers.append(s.recv(65536)))
            reader.start()
        else:
            s.close()
        assert desk._accept() is True  # GLib stops listening when this is anything else
        if data != b"gone":
            reader.join(5)
            s.close()
        return json.loads(answers[0].decode() or "{}") if answers and answers[0] else None
    try:
        tell(b"gone")  # hung up before the answer
        tell(b"\xff\xfe\x00 rubbish")
        for bad in (b"notify", b"notify []", b"notify {broken", b"notify 7"):
            assert tell(bad)["ok"] is False, bad
        whole, desk.command = desk.command, mock.Mock(side_effect=KeyError("a mistake in the desk itself"))
        assert tell(b"state") is None
        desk.command = whole
        desk.api.m_apps_launch.side_effect = RuntimeError("no such app")
        assert tell(b"launch nothing") == {"ok": False, "error": "no such app"}
        desk.api.m_apps_launch.side_effect = None
        assert tell(b"launch settings wifi")["ok"] and desk.api.m_apps_launch.call_args[0] == ("settings", "wifi")
        assert tell(b"launch settings rail/Quiet")["ok"] and desk.api.m_apps_launch.call_args[0] == ("settings", "rail/Quiet")
        assert tell(b'notify {"summary": "Hello", "body": 5}')["ok"] and desk.said[-1][:2] == ("Hello", "5")
    finally:
        desk.sock.close()


def test_a_desk_without_its_socket_is_still_a_desk(desk, starx, monkeypatch, tmp_path):
    """The folder can be full, or not there for a moment. That was a crash once, and three crashes undo the last update."""
    paths, shell = starx("paths"), starx("shell")
    (tmp_path / "a-file").write_text("not a folder")
    later = []
    monkeypatch.setattr(shell.GLib, "timeout_add_seconds", lambda seconds, what: later.append(what))
    good = paths.RUNTIME, paths.SHELL_SOCKET
    for folder, name in ((str(tmp_path / "a-file" / "jstarx"), "shell.sock"), (str(tmp_path / "x"), "y" * 200)):
        monkeypatch.setattr(paths, "RUNTIME", folder)
        monkeypatch.setattr(paths, "SHELL_SOCKET", os.path.join(folder, name))
        assert desk._start_socket() is False
    assert len(later) == 2
    monkeypatch.setattr(paths, "RUNTIME", good[0])
    monkeypatch.setattr(paths, "SHELL_SOCKET", good[1])
    assert later[0]() is False and len(later) == 2  # the next try works, and there is no other after it
    desk.sock.close()
    assert os.path.exists(good[1])


def test_the_end_of_an_ai_job_is_told_once_and_not_for_old_ones(desk):
    def jobs(**states):
        return {"jobs": [{"id": k, "name": k.title(), "state": v} for k, v in states.items()]}
    desk._status_note("ai", {}, jobs(old="finished", bad="failed"))  # the list appears after a start
    assert desk.said == []
    desk._status_note("ai", jobs(a="running", b="running"), jobs(a="finished", b="failed"))
    assert [(s[0], s[1]) for s in desk.said] == [("AI job finished", "A"), ("AI job stopped with an error", "B")]
    desk._status_note("ai", jobs(a="finished", b="failed"), jobs(a="finished", b="failed", c="running"))
    desk._status_note("ai", jobs(c="running"), jobs(c="stopped"))  # somebody did that
    assert len(desk.said) == 2


def test_a_page_that_crashed_does_not_leave_its_window_over_the_desk(desk):
    overlay, closed = mock.MagicMock(), []
    desk.surfaces, desk.close_overlay, desk.open_overlay = {"overlay": overlay}, lambda: closed.append("closed"), lambda *a: closed.append(a)
    desk.surface_ready(overlay.view)
    assert closed == []
    desk.overlay_panel = "control"
    desk.surface_ready(mock.MagicMock())  # another page
    assert closed == []
    desk.surface_ready(overlay.view)  # the card was drawn by the page that is gone
    assert closed == ["closed"]
    desk._pending_overlay = ("start", None)
    desk.surface_ready(overlay.view)
    assert closed == ["closed", ("start", None)] and desk._pending_overlay is None


# ---------------------------------------------------------------- what this computer can do
def test_casting_needs_a_wayland_desktop(starx, monkeypatch):
    system = starx("system")
    monkeypatch.setattr(system.shutil, "which", lambda name: "/bin/" + name)
    assert system.casting_available() is False  # X11: the program is there, but gets no picture
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert system.casting_available() is True
    monkeypatch.setattr(system.shutil, "which", lambda name: None)
    assert system.casting_available() is False


@pytest.mark.parametrize("answer, why", [
    (None, "does not answer"), ((8, "", "Error: NetworkManager is not running."), "network service is not running"),
    ((1, "", "Error: No Wi-Fi device found.\n"), "No Wi-Fi device found$"), ((4, "", ""), "error 4")])
def test_wifi_says_why_it_found_nothing(starx, monkeypatch, answer, why):
    system = starx("system")
    done = mock.Mock(returncode=answer[0], stdout=answer[1], stderr=answer[2]) if answer else None
    monkeypatch.setattr(system, "_run", lambda args, timeout=8: done)
    with pytest.raises(RuntimeError, match=why):
        system.wifi_list()
    monkeypatch.setattr(system, "_run", lambda args, timeout=8: mock.Mock(returncode=0, stdout="", stderr=""))
    assert system.wifi_list() == []  # really none around
