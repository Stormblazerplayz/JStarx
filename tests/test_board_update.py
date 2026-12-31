"""System updates on the Jetson board image: the /sbin/init start-up script and the updater."""
import importlib
import json
import os
import shutil
import subprocess
import sys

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
@pytest.fixture
def sysupdate(tmp_path, monkeypatch):
    boot = tmp_path / "boot"
    boot.mkdir()
    monkeypatch.setenv("JSTARX_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("JSTARX_BOARD_BOOT", str(boot))
    monkeypatch.setenv("JSTARX_GCROOTS", str(tmp_path / "gcroots"))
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


def test_only_board_releases_are_used(sysupdate, monkeypatch):
    serve(sysupdate, monkeypatch)
    assert sysupdate.latest_release()["tag_name"] == "board-12"
    assert sysupdate.check()["state"] == "available"


def test_installing_points_the_start_up_at_the_new_system(sysupdate, monkeypatch, tmp_path):
    serve(sysupdate, monkeypatch)
    ran = []

    class Done:
        returncode, stdout = 0, ""

    class Body:
        def __init__(self):
            self.data = [b"zstd", b""]

        def read(self, _n=None):
            return self.data.pop(0)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(sysupdate.urllib.request, "urlopen", lambda req, timeout=60: Body())
    monkeypatch.setattr(sysupdate.subprocess, "run", lambda cmd, **kw: (ran.append(cmd), Done())[1])
    assert sysupdate.apply()["state"] == "ready"
    assert [c[0] for c in ran] == ["nix-env", "nix-store", "tar", "nix-store", "nix-env"]
    assert (tmp_path / "boot" / "next").read_text().strip() == TARGET
    assert (tmp_path / "boot" / "tries").read_text().strip() == "0"
    assert os.readlink(tmp_path / "gcroots" / "next") == TARGET
    assert sysupdate.check()["state"] == "ready"


def test_a_system_that_failed_to_start_is_not_installed_again(sysupdate, monkeypatch, tmp_path):
    serve(sysupdate, monkeypatch)
    (tmp_path / "boot" / "bad").write_text(TARGET + "\n")
    res = sysupdate.auto()
    assert res["state"] == "up-to-date" and "did not start" in res["message"]


def test_a_card_without_the_start_up_script_is_left_alone(sysupdate, monkeypatch, tmp_path):
    shutil.rmtree(tmp_path / "boot")
    with pytest.raises(RuntimeError, match="not flashed"):
        sysupdate.apply()
