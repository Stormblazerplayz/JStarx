"""Shared by all tests."""
import importlib
import os
import shutil
import sys
import tempfile
from unittest import mock

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = os.path.join(ROOT, "layer")


HARMLESS = ("nix nix-store nix-env nix-collect-garbage systemctl reboot shutdown poweroff halt sysctl swapon swapoff mkswap partx "
            "sfdisk resize2fs mount umount chpasswd hostnamectl timedatectl nmcli rfkill modprobe nvpmodel jetson_clocks").split()


@pytest.fixture(scope="session", autouse=True)
def harmless(tmp_path_factory):
    """These tests look at what JStarx would do to a computer. If one ever goes wrong, it must not happen to the computer
    that runs the tests: while they run, the commands that change a system do nothing and report a failure."""
    folder, old = tmp_path_factory.mktemp("harmless"), os.environ.get("PATH", os.defpath)
    for name in HARMLESS:
        command = folder / name
        command.write_text("#!/bin/sh\nexit 1\n")
        command.chmod(0o755)
    os.environ["PATH"] = str(folder) + os.pathsep + old
    yield folder
    os.environ["PATH"] = old


def forget(*tops):
    for name in list(sys.modules):
        if name.split(".")[0] in tops:
            del sys.modules[name]


@pytest.fixture
def short():
    """An empty folder with a short name, for sockets: their whole path may only have 107 letters, and the folder of a test can
    be longer than that."""
    folder = tempfile.mkdtemp(prefix="jx", dir="/tmp")
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.fixture
def starx(tmp_path, short, monkeypatch):
    """Import a module of the desk (starx("store") is starx.store) in an empty home folder, without a screen.

    PyGObject is replaced by a stand-in that accepts everything: the build server does not have it, and these tests
    look at what JStarx decides, not at what GTK draws."""
    home = tmp_path / "home"
    (home / ".config").mkdir(parents=True)
    for name, value in {"HOME": home, "XDG_RUNTIME_DIR": short, "JSTARX_LAYER": LAYER, "JSTARX_RUN": tmp_path / "run",
                        "JSTARX_STATE": tmp_path / "state", "STARXD_SOCKET": short + "/starxd.sock", "STARAI_SOCKET": short + "/starai.sock",
                        "JSTARX_SYSFS": tmp_path / "sys"}.items():
        monkeypatch.setenv(name, str(value))
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "WAYLAND_DISPLAY", "JSTARX_LAYER_FIXED", "JSTARX_BOARD", "JSTARX_PLATFORM"):
        monkeypatch.delenv(name, raising=False)
    gi, repository = mock.MagicMock(name="gi"), mock.MagicMock(name="gi.repository")
    repository.GtkLayerShell.is_supported.return_value = False  # X11, as on the board
    monkeypatch.setitem(sys.modules, "gi", gi)
    monkeypatch.setitem(sys.modules, "gi.repository", repository)
    monkeypatch.setattr(sys, "path", [LAYER] + sys.path)
    forget("starx")
    yield lambda name: importlib.import_module("starx." + name)
    forget("starx")
