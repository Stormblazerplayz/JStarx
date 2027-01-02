"""System updates on the Jetson board image: the /sbin/init start-up script and the updater."""
import contextlib
import hashlib
import importlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INIT = os.path.join(ROOT, "os-22", "board-init.sh")
BUSYBOX = shutil.which("busybox")


# ---------------------------------------------------------------- /sbin/init
def make_system(tmp_path, name):
    path = tmp_path / name
    path.mkdir()
    (path / "init").write_text(f"#!/bin/sh\necho started {name}\n")
    (path / "init").chmod(0o755)
    return str(path)


class Board:
    """The start-up script with its paths pointed at a test folder."""

    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.state = tmp_path / "jstarx-board"
        self.state.mkdir()
        self.factory = make_system(tmp_path, "factory")
        text = open(INIT).read()
        for old, new in (("#!/sbin/busybox sh", f"#!{BUSYBOX} sh"), ("B=/sbin/busybox", f"B={BUSYBOX}"),
                         ("$B mount -o remount,rw / 2>/dev/null", "true"), ("S=/boot/jstarx-board", f"S={self.state}"),
                         ("@factory@", self.factory)):
            assert old in text, old
            text = text.replace(old, new)
        self.script = tmp_path / "init"
        self.script.write_text(text)
        self.script.chmod(0o755)

    def write(self, **files):
        for name, value in files.items():
            (self.state / name).write_text(value + "\n")

    def read(self, name):
        p = self.state / name
        return p.read_text().strip() if p.exists() else None

    def start(self):
        out = subprocess.run([str(self.script)], stdout=subprocess.PIPE, universal_newlines=True, timeout=20, check=True)
        return out.stdout.strip().splitlines()[-1].split()[-1]


@pytest.fixture
def board(tmp_path):
    if not BUSYBOX:
        pytest.skip("needs busybox")
    return Board(tmp_path)


def test_the_good_system_starts_and_nothing_is_counted(board):
    a = make_system(board.tmp, "a")
    board.write(next=a, good=a)
    for _ in range(4):
        assert board.start() == "a"
    assert board.read("tries") is None


def test_a_new_system_gets_two_tries_then_the_good_one_comes_back(board):
    old, new = make_system(board.tmp, "old"), make_system(board.tmp, "new")
    board.write(next=new, good=old, tries="0")
    assert [board.start(), board.start()] == ["new", "new"]
    assert board.start() == "old"
    assert board.read("bad") == new and board.read("next") == old
    assert board.start() == "old"  # and it stays there


def test_a_new_system_that_is_missing_is_skipped_at_once(board):
    old = make_system(board.tmp, "old")
    board.write(next=str(board.tmp / "gone"), good=old)
    assert board.start() == "old"


def test_with_no_files_at_all_the_flashed_system_starts(board):
    assert board.start() == "factory"
    board.write(next="", good="", tries="rubbish")
    assert board.start() == "factory"


# ---------------------------------------------------------------- the updater
class Body(io.BytesIO):
    """An answer from a web server."""
    def __init__(self, data, code=200):
        super().__init__(data)
        self.headers, self.code = {"Content-Length": str(len(data))}, code

    def getcode(self):
        return self.code


@pytest.fixture
def sysupdate(tmp_path, monkeypatch):
    boot = tmp_path / "boot"
    boot.mkdir()
    monkeypatch.setenv("JSTARX_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("JSTARX_BOARD_BOOT", str(boot))
    monkeypatch.setenv("JSTARX_GCROOTS", str(tmp_path / "gcroots"))
    monkeypatch.setenv("JSTARX_RUN", str(tmp_path / "run"))
    monkeypatch.setenv("JSTARX_CURRENT_SYSTEM", str(tmp_path / "current"))
    monkeypatch.setattr(sys, "path", [os.path.join(ROOT, "os-22", "pkgs", "jstarx-core")] + sys.path)
    for name in list(sys.modules):
        if name.split(".")[0] == "jstarx_core":
            del sys.modules[name]
    module = importlib.import_module("jstarx_core.sysupdate")
    monkeypatch.setattr(module, "merge_status", lambda *a, **k: None)
    monkeypatch.setattr(module, "status", lambda *a, **k: None)
    yield module
    for name in list(sys.modules):  # other tests import the other jstarx_core
        if name.split(".")[0] == "jstarx_core":
            del sys.modules[name]


RELEASES = [
    {"tag_name": "system-99"}, {"tag_name": "board-7"}, {"tag_name": "board-12", "assets": [
        {"name": "system.json", "browser_download_url": "https://example.invalid/json"},
        {"name": "system-cache.tar.zst", "browser_download_url": "https://example.invalid/cache", "size": 4}]},
    {"tag_name": "board-20", "draft": True}, {"tag_name": "v2.0.1"}]
TARGET = "/nix/store/abc-nixos-system-jstarx-new"


def serve(sysupdate, monkeypatch):
    monkeypatch.setattr(sysupdate, "_get", lambda url, timeout=30: json.dumps(
        {"system": TARGET, "version": "2.0.1"} if url.endswith("/json") else RELEASES).encode())


NEW, SAME = "/nix/store/new-app", "/nix/store/same-app"


def install(sysupdate, monkeypatch, tmp_path, ran, damaged=(), mends=True):
    """A stand-in for Nix. The new system has two new parts, and one that the running system has too."""
    def run(cmd, **kw):
        ran.append(cmd)
        out, code = "", 0
        if cmd[:3] == ["nix-store", "--query", "--requisites"]:
            out = f"{TARGET}\n{NEW}\n{SAME}\n" if cmd[3] == TARGET else f"{SAME}\n"
        elif cmd[1] == "--verify-path":
            code = 1 if set(cmd[2:]) & set(damaged) else 0
        elif cmd[1] == "--repair-path" and mends:
            damaged.discard(cmd[2])
        return subprocess.CompletedProcess(cmd, code, out, "")
    monkeypatch.setattr(sysupdate.urllib.request, "urlopen", lambda req, timeout=60: Body(b"zstd"))
    monkeypatch.setattr(sysupdate.subprocess, "run", run)
    monkeypatch.setattr(importlib.import_module("jstarx_core.repair"), "MEMORY", str(tmp_path / "memory"))


def test_only_board_releases_are_used(sysupdate, monkeypatch):
    serve(sysupdate, monkeypatch)
    assert sysupdate.latest_release()["tag_name"] == "board-12"
    assert sysupdate.check()["state"] == "available"


def test_installing_points_the_start_up_at_the_new_system(sysupdate, monkeypatch, tmp_path):
    serve(sysupdate, monkeypatch)
    ran = []

    install(sysupdate, monkeypatch, tmp_path, ran)
    assert sysupdate.apply()["state"] == "ready"
    assert [" ".join(c[:2]) for c in ran] == ["nix-env -p", "nix-store --gc", "tar -I", "nix-store --realise", "nix-store --query",
                                              "nix-store --query", "nix-store --verify-path", "nix-env -p"]
    assert ran[6][2:] == [TARGET, NEW]  # the new parts, and only those, are read once more
    assert (tmp_path / "memory").read_text() == "1"  # from the card, not from memory
    assert (tmp_path / "boot" / "next").read_text().strip() == TARGET
    assert (tmp_path / "boot" / "tries").read_text().strip() == "0"
    assert os.readlink(tmp_path / "gcroots" / "next") == TARGET
    assert sysupdate.check()["state"] == "ready"


def test_new_parts_that_the_card_did_not_keep_are_written_again(sysupdate, monkeypatch, tmp_path):
    """A worn-out card, or a damaged file of the version before that Nix used once more: it compares only the sizes."""
    serve(sysupdate, monkeypatch)
    ran, damaged = [], {NEW}
    install(sysupdate, monkeypatch, tmp_path, ran, damaged)
    assert sysupdate.apply()["state"] == "ready" and not damaged
    again = [c for c in ran if c[1] == "--repair-path"]
    assert len(again) == 1 and again[0][2] == NEW
    options = dict(zip(again[0][4::3], again[0][5::3]))  # --option name value
    assert options["auto-optimise-store"] == "false"  # or else the damaged file comes right back
    assert options["extra-substituters"].startswith("file://") and options["max-jobs"] == "0"
    assert [c[2:] for c in ran if c[1] == "--verify-path"] == [[TARGET, NEW], [TARGET], [NEW], [NEW]]


def test_an_update_that_the_card_does_not_keep_never_starts(sysupdate, monkeypatch, tmp_path):
    serve(sysupdate, monkeypatch)
    ran = []
    install(sysupdate, monkeypatch, tmp_path, ran, {NEW}, mends=False)
    with pytest.raises(RuntimeError, match="may be worn out"):
        sysupdate.apply()
    assert not (tmp_path / "boot" / "next").exists() and ran[-1][1] == "--verify-path"  # the old one stays


def test_a_system_that_failed_to_start_is_not_installed_again(sysupdate, monkeypatch, tmp_path):
    serve(sysupdate, monkeypatch)
    (tmp_path / "boot" / "bad").write_text(TARGET + "\n")
    res = sysupdate.auto()
    assert res["state"] == "rolled-back" and "did not work here" in res["message"]
    assert not (tmp_path / "boot" / "next").exists()


def test_a_card_without_the_start_up_script_is_left_alone(sysupdate, monkeypatch, tmp_path):
    shutil.rmtree(tmp_path / "boot")
    with pytest.raises(RuntimeError, match="not flashed"):
        sysupdate.apply()


# ---------------------------------------------------------------- keeping a new version, or going back by itself
@pytest.fixture
def running(sysupdate, monkeypatch, tmp_path):
    """A board with an old system that worked, which now runs a new one for the first time."""
    board = sys.modules["jstarx_core.board"]
    for name in ("old", "new"):
        make_system(tmp_path, name)
    booted = tmp_path / "booted"
    booted.symlink_to(tmp_path / "new")
    monkeypatch.setattr(board, "BOOTED", str(booted))

    class Running:
        old, new, files = str(tmp_path / "old"), str(tmp_path / "new"), tmp_path / "boot"
        commands = []

        def write(self, **files):
            for name, value in files.items():
                (self.files / name).write_text(value + "\n")

        def boot(self, name):
            booted.unlink()
            booted.symlink_to(tmp_path / name)

    r = Running()
    r.write(next=r.new, good=r.old, tries="1")
    r.board, r.commands = board, []
    return r


def test_a_new_version_is_kept_once_its_desk_appeared(running, tmp_path):
    assert running.board.mark_ok()
    assert running.board.read("good") == running.new and running.board.read("tries") == "0"
    assert os.readlink(tmp_path / "gcroots" / "good") == running.new  # cleaning up cannot throw it away
    assert not running.board.mark_ok()  # the second time there is nothing to write on the card


def test_only_the_version_that_starts_next_can_become_the_good_one(running):
    running.boot("old")  # an update was just installed, and the desk of the running one is fine
    assert not running.board.mark_ok()
    assert running.board.read("good") == running.old and running.board.read("next") == running.new
    make_system(running.files.parent, "flashed")
    running.boot("flashed")  # neither of the two would start, so the one from the flashed card did
    assert not running.board.mark_ok()
    assert running.board.read("good") == running.old


def test_a_version_whose_desk_keeps_stopping_goes_back_and_restarts(running, monkeypatch):
    repair = importlib.import_module("jstarx_core.repair")
    monkeypatch.setattr(repair, "REPORT", str(running.files / "report.json"))
    monkeypatch.setattr(repair, "status", lambda *a, **k: None)
    monkeypatch.setattr(repair, "run", lambda args, timeout=60: running.commands.append(args))
    rep = repair.shell_failed()
    assert running.board.read("next") == running.old and running.board.read("bad") == running.new and running.board.read("tries") == "0"
    assert running.commands == [["systemctl", "--no-block", "reboot"]]
    assert rep["undone"] == running.new and "Went back" in rep["fixed"][0]
    assert 0 < rep["uptime"] < 1e9  # so that the desk can say how long ago it was, whatever the clock does


def test_a_new_version_whose_desk_was_there_for_a_moment_still_goes_back(running, tmp_path):
    """The desk appears, which makes the version the good one. Then it stops three times, all in its first start."""
    assert running.board.mark_ok()
    assert running.board.undo()
    assert running.board.read("next") == running.board.read("good") == running.old and running.board.read("bad") == running.new
    assert os.readlink(tmp_path / "gcroots" / "good") == running.old  # cleaning up cannot throw away what starts next
    running.boot("old")
    assert not running.board.undo()  # and from there it does not go back and forth


def test_a_version_that_worked_before_is_never_thrown_away(running, tmp_path):
    assert running.board.mark_ok()
    shutil.rmtree(tmp_path / "run")  # the computer starts again: /run is empty then
    assert not running.board.mark_ok()
    assert not running.board.undo()  # its desk was fine once: something else is wrong, another version would not help
    assert running.board.read("next") == running.new and running.board.read("bad") == ""


def test_without_a_version_to_go_back_to_nothing_changes(running):
    running.write(good=str(running.files / "gone"))
    assert not running.board.undo()
    running.write(good="")  # the first version on a fresh card
    assert running.board.mark_ok() and not running.board.undo()
    assert running.board.read("next") == running.new and running.board.read("bad") == ""


def test_the_version_before_comes_back_after_a_start_or_two_in_the_real_start_up_script(running, tmp_path):
    """The same files, read by /sbin/init: what undo() wrote is what starts."""
    if not BUSYBOX:
        pytest.skip("needs busybox")
    assert running.board.undo()
    place = tmp_path / "card"
    place.mkdir()
    b = Board(place)
    b.write(next=running.board.read("next"), good=running.board.read("good"), tries=running.board.read("tries"), bad=running.board.read("bad"))
    assert [b.start() for _ in range(3)] == ["old"] * 3


def plug(running, monkeypatch, **devices):
    """What the kernel says about its plugs: plug(hdmi="HDMI=1", usb="USB=0 USB-HOST=1")."""
    folder = running.files.parent / "extcon"
    shutil.rmtree(str(folder), ignore_errors=True)
    for name, lines in devices.items():
        (folder / name).mkdir(parents=True)
        (folder / name / "state").write_text("".join(line + "\n" for line in lines.split()))
    monkeypatch.setattr(running.board, "SCREENS", str(folder))


def test_it_knows_whether_a_screen_is_plugged_in(running, monkeypatch):
    for devices, answer in (({}, None), ({"usb": "USB=1 USB-HOST=0"}, None), ({"usb": "0"}, None), ({"hdmi": ""}, None),
                            ({"usb": "USB=1", "disp": "HDMI=0 DP=0"}, False), ({"disp": "HDMI=1 DP=0", "usb": "USB=0"}, True), ({"disp": "HDMI=0", "other": "DP=1"}, True)):
        plug(running, monkeypatch, **devices)
        assert running.board.screen() is answer, devices


def test_a_start_without_a_screen_does_not_count(running, monkeypatch):
    for devices in ({"disp": "HDMI=1"}, {}):  # with a screen it does, and also when nobody knows
        plug(running, monkeypatch, **devices)
        assert not running.board.forgive() and running.board.read("tries") == "1"
    plug(running, monkeypatch, disp="HDMI=0")
    assert running.board.forgive() and running.board.read("tries") == "0" and running.board.read("alone") == "1"
    assert not running.board.forgive()  # one start is forgiven once
    running.write(tries="1", good=running.new)
    assert not running.board.forgive()  # a version that is good already is not counted at all
    running.write(good=running.old)
    make_system(running.files.parent, "flashed")
    for other in ("old", "flashed"):
        running.boot(other)
        assert not running.board.forgive()  # the running one is not the one on trial


def test_a_robot_without_a_screen_keeps_its_update_but_not_for_ever(running, monkeypatch, tmp_path):
    """The same files, counted up by the real start-up script and down by the running system."""
    if not BUSYBOX:
        pytest.skip("needs busybox")
    place = tmp_path / "card"
    place.mkdir()
    b = Board(place)
    monkeypatch.setattr(running.board, "BOOT", str(b.state))
    b.write(next=running.new, good=running.old, tries="0")
    plug(running, monkeypatch, disp="HDMI=0")
    started = []
    for _ in range(14):
        started.append(b.start())
        running.boot(started[-1])
        running.board.forgive()
    assert started == ["new"] * 12 + ["old"] * 2  # ten that were forgiven, and the two that every new version has
    running.board.start_next(running.new)  # the next update starts from nothing
    assert running.board.read("alone") == "" and b.start() == "new"
    running.boot("new")
    assert running.board.forgive()
    plug(running, monkeypatch, disp="HDMI=1")  # with a screen, two starts without a desk are enough
    assert [b.start(), b.start(), b.start()] == ["new", "new", "old"]


def test_a_screen_that_is_plugged_in_later_gets_its_desk(running, monkeypatch):
    seen = iter([False, False, True, True, False, True, None, True])
    now, calls, failed = [0], [], [True]

    def sleep(seconds):
        now[0] += seconds
    monkeypatch.setattr(running.board.time, "sleep", sleep)
    monkeypatch.setattr(running.board.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(running.board, "forgive", lambda: calls.append(("forgive", now[0])))

    def screen():
        try:
            return next(seen)
        except StopIteration:
            raise KeyboardInterrupt

    def run(args, timeout=0):
        calls.append((" ".join(args), now[0]))
        answer = subprocess.CompletedProcess(args, 0 if failed[0] else 1)
        failed[0] = False
        return answer
    monkeypatch.setattr(running.board, "screen", screen)
    monkeypatch.setattr(running.board, "run", run)
    with pytest.raises(KeyboardInterrupt):
        running.board.watch(every=10, patience=60)
    assert calls == [("systemctl is-failed display-manager", 20), ("systemctl reset-failed display-manager", 20),
                     ("systemctl --no-block restart display-manager", 20),  # it had given up
                     ("systemctl is-failed display-manager", 50),  # unplugged and back: the desk is still there
                     ("forgive", 60)]  # once, after a minute


def test_other_images_are_left_alone(running, monkeypatch, tmp_path):
    monkeypatch.setattr(running.board, "BOOT", str(tmp_path / "not-there"))
    assert not running.board.is_board() and not running.board.mark_ok() and not running.board.undo() and not running.board.forgive()
    assert running.board.read("bad") == ""


def test_the_desk_that_reports_itself_healthy_keeps_the_version(running, monkeypatch):
    starxd = importlib.import_module("jstarx_core.starxd")
    marked = []
    monkeypatch.setattr(starxd.boot, "mark_ok", lambda *a: marked.append(a))
    starxd.op_session_healthy()
    assert running.board.read("good") == running.new and len(marked) == 1


def test_the_installed_version_replaces_an_older_bad_one(running):
    running.write(bad="/nix/store/some-older-one")
    running.board.start_next("/nix/store/the-newest")
    assert running.board.read("next") == "/nix/store/the-newest" and running.board.read("bad") == "" and running.board.read("tries") == "0"


# ---------------------------------------------------------------- new copies of damaged parts
class Internet:
    """Stands in for cache.nixos.org and GitHub. It has the program "public" there, and the desk in the releases."""
    def __init__(self, sysupdate, monkeypatch, releases):
        self.module, self.asked, self.releases, self.broken = sysupdate, [], releases, None
        monkeypatch.setattr(sysupdate, "_get", self.get)
        monkeypatch.setattr(sysupdate, "fetch", self.fetch)
        monkeypatch.setattr(sysupdate, "_run", self.run)
        monkeypatch.setattr(sysupdate, "_current_system", lambda: TARGET)

    def get(self, url, timeout=30):
        self.asked.append(url)
        if url.startswith("https://cache.nixos.org/"):
            if url.endswith("/" + "p" * 32 + ".narinfo"):
                return b"StorePath: /nix/store/" + b"p" * 32 + b"-public\nURL: nar/123.nar.xz\nNarSize: 5\n"
            raise urllib.error.HTTPError(url, 404, "not there", {}, None)
        if "/json/" in url:
            return json.dumps({"system": url.split("/json/")[1]}).encode()
        return json.dumps(self.releases).encode()

    def fetch(self, url, path, size=0, tell=None, agent=""):
        self.asked.append(url)
        if url == self.broken:
            raise OSError("the connection is gone")
        with open(path, "w") as f:
            f.write(url)

    def run(self, cmd, step, **kw):
        assert cmd[0] == "tar"
        with open(os.path.join(cmd[-1], "from-" + open(cmd[-3]).read().rsplit("/", 1)[1]), "w") as f:
            f.write("unpacked")


def release(number, system):
    return {"tag_name": f"board-{number}", "assets": [{"name": "system.json", "browser_download_url": "https://github.invalid/json/" + system},
                                                      {"name": "system-cache.tar.zst", "browser_download_url": f"https://github.invalid/cache-{number}", "size": 4}]}


PUBLIC, OURS = "/nix/store/" + "p" * 32 + "-public", "/nix/store/" + "j" * 32 + "-jstarx-layer"


def test_new_copies_come_from_nixos_and_from_the_release_of_this_very_system(sysupdate, monkeypatch, tmp_path):
    net = Internet(sysupdate, monkeypatch, [release(31, "/nix/store/newer"), release(30, TARGET), release(29, "/nix/store/older")])
    with sysupdate.fresh_parts([PUBLIC, OURS]) as folder:
        assert sorted(os.listdir(folder)) == ["from-cache-30", "nar", "nix-cache-info", "p" * 32 + ".narinfo"]
        assert os.listdir(os.path.join(folder, "nar")) == ["123.nar.xz"]
        assert not os.path.exists(folder + ".tar.zst")  # 100 MB that nobody needs any more
    assert not os.path.exists(sysupdate.REPAIR)
    net.asked.clear()
    with sysupdate.fresh_parts([PUBLIC]) as folder:
        assert os.path.exists(os.path.join(folder, "p" * 32 + ".narinfo"))
    assert not any("github" in url for url in net.asked)  # a program that everybody has does not need our 100 MB


def test_the_newest_release_helps_when_the_own_one_is_gone(sysupdate, monkeypatch):
    Internet(sysupdate, monkeypatch, [release(31, "/nix/store/newer"), release(28, "/nix/store/older")])
    with sysupdate.fresh_parts([OURS]) as folder:
        assert "from-cache-31" in os.listdir(folder)
    Internet(sysupdate, monkeypatch, [])
    with sysupdate.fresh_parts([OURS]) as folder:  # nobody has it: Nix will say so
        assert os.listdir(folder) == ["nix-cache-info"]


def test_a_lost_connection_stops_the_repair_before_anything_is_replaced(sysupdate, monkeypatch):
    net = Internet(sysupdate, monkeypatch, [release(30, TARGET)])
    net.broken = "https://github.invalid/cache-30"
    with pytest.raises(OSError, match="connection is gone"):
        with sysupdate.fresh_parts([PUBLIC, OURS]):
            raise AssertionError("must not get here")
    assert not os.path.exists(sysupdate.REPAIR)


def test_a_download_that_was_changed_on_its_way_is_not_installed(sysupdate, monkeypatch, tmp_path):
    good = "sha256:" + hashlib.sha256(b"zstd").hexdigest()
    monkeypatch.setattr(sysupdate.urllib.request, "urlopen", lambda req, timeout=60: Body(b"zstd"))
    monkeypatch.setattr(sysupdate, "_run", lambda *a, **k: None)
    for digest, fine in ((good, True), ("sha256:" + "0" * 64, False)):
        rel = release(30, TARGET)
        rel["assets"][1]["digest"] = digest
        with contextlib.nullcontext() if fine else pytest.raises(RuntimeError, match="damaged on its way"):
            sysupdate._fetch(rel, str(tmp_path / "cache"))


def test_two_updates_never_run_at_the_same_time(sysupdate, monkeypatch, tmp_path):
    """The timer is another program than the button in Settings. Both used the same folder, and both failed."""
    serve(sysupdate, monkeypatch)
    said = []
    monkeypatch.setattr(sysupdate, "merge_status", lambda *a, **k: said.append(k))
    other = subprocess.Popen([sys.executable, "-c", "import sys, time; sys.path.insert(0, sys.argv[1]); from jstarx_core import sysupdate\n"
                              "with sysupdate._alone():\n    print('mine', flush=True); time.sleep(60)", os.path.join(ROOT, "os-22", "pkgs", "jstarx-core")],
                             stdout=subprocess.PIPE, universal_newlines=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    try:
        assert other.stdout.readline() == "mine\n"
        assert sysupdate.auto() == {"state": "installing"}
        for ask in (sysupdate.check, sysupdate.apply, sysupdate.start, lambda: sysupdate.fresh_parts([OURS]).__enter__()):
            with pytest.raises(RuntimeError, match="already"):
                ask()
        assert not said  # and nobody writes over what the first one tells
    finally:
        other.kill()
        other.wait()
        other.stdout.close()
    assert sysupdate.check()["state"] == "available"  # a program that was ended does not stand in the way


def test_the_button_installs_in_the_background_and_tells_how_it_ended(sysupdate, monkeypatch):
    serve(sysupdate, monkeypatch)
    told, go = [], threading.Event()
    monkeypatch.setattr(sysupdate, "merge_status", lambda *a, **k: told.append(k))

    def install():
        go.wait(10)
        raise urllib.error.URLError(OSError("the network is unreachable"))
    monkeypatch.setattr(sysupdate, "_apply", install)
    sysupdate.start()
    with pytest.raises(RuntimeError, match="already"):
        sysupdate.start()
    go.set()
    for _ in range(500):
        if told:
            break
        threading.Event().wait(.01)
    assert told[-1]["state"] == "offline"
    threading.Event().wait(.05)
    assert sysupdate.check()["state"] == "available"


# ---------------------------------------------------------------- who publishes a system for the boards
def test_boards_get_their_updates_from_the_main_branch_and_not_from_a_run_by_hand():
    """A run that somebody starts by hand can be of any old branch. And once the work is merged, updates must go on."""
    with open(os.path.join(ROOT, ".github", "workflows", "build-image-2205.yml"), encoding="utf-8") as f:
        text = f.read()
    push = re.search(r"\n  push:\n((?:    .*\n)+)", text).group(1)
    assert "main" in re.search(r"branches: \[([^\]]+)\]", push).group(1).replace(" ", "").split(",")
    step = re.search(r"- name: Publish the system update\n((?:        .*\n|\n)+)", text).group(1)
    assert re.search(r"^        if: github\.event_name == 'push'$", step, re.M)
    assert text.count("action-gh-release") == 1  # and nothing else publishes one
