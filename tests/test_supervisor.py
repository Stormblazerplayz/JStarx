"""The supervisor of the desk (starx-shell-supervisor): it starts the desk again when it stops, and asks the system to
repair JStarx when that does not help. Here with a stand-in for the desk that stops the way a test wants it to.

Run: python3 -m pytest -q tests
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUPERVISOR = os.path.join("pkgs", "jstarx-core", "bin", "starx-shell-supervisor")
DESK = """#!/bin/sh
# a stand-in for the desk: writes down how it was started, and stops with the next number of the list
echo "$JSTARX_LAYER|${STARX_SAFE_MODE:-0}|$STARX_APP_BIN" >> "$HOME/starts"
n=$(wc -l < "$HOME/starts")
if [ -n "$RUNS" ]; then read -r t _ < "$JSTARX_UPTIME"; echo "$((${t%.*} + RUNS)).50 99.00" > "$JSTARX_UPTIME"; fi  # so many seconds go by
code=$(sed -n "$((n))p" "$HOME/codes")
[ "$code" = gone ] && { rm -f "$XDG_RUNTIME_DIR/wayland-0"; exit 1; }
exit "${code:-0}"
"""


class System:
    """A stand-in for the service that repairs JStarx: writes down what it is asked."""
    def __init__(self, path):
        self.asked = []
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.bind(path)
        self.socket.listen(5)
        threading.Thread(target=self.answer, daemon=True).start()

    def answer(self):
        while True:
            try:
                peer, _ = self.socket.accept()
            except OSError:
                return
            with peer, peer.makefile("rwb") as f:
                self.asked.append(json.loads(f.readline())["op"])
                f.write(b'{"ok": true, "result": {"state": "repaired"}}\n')


@pytest.fixture(params=["os", "os-22"])
def desk(request, tmp_path, short):
    """start(codes) lets the supervisor run a desk that stops with those codes, and gives what happened."""
    layers = {}
    (tmp_path / "home").mkdir(mode=0o700)
    for name in ("mine", "factory"):
        layer = tmp_path / name
        (layer / "bin").mkdir(parents=True)
        (layer / "layer.json").write_text("{}")
        (layer / "bin" / "starx-shell").write_text(DESK)
        (layer / "bin" / "starx-shell").chmod(0o755)
        shutil.copytree(os.path.join(ROOT, "layer", "starx"), str(layer / "starx"), ignore=shutil.ignore_patterns("__pycache__"))
        layers[name] = str(layer)
    screen = socket.socket(socket.AF_UNIX)
    screen.bind(short + "/wayland-0")
    system = System(short + "/starxd.sock")

    def start(codes, **more):
        (tmp_path / "home" / "codes").write_text("".join(f"{c}\n" for c in codes))
        env = dict(os.environ, HOME=str(tmp_path / "home"), XDG_RUNTIME_DIR=short, WAYLAND_DISPLAY="wayland-0", JSTARX_LAYER=layers["mine"], STARX_APP_BIN=layers["mine"] + "/bin/starx-app",
                   JSTARX_FACTORY_LAYER=layers["factory"], STARX_PYTHON=sys.executable, STARXD_SOCKET=short + "/starxd.sock", JSTARX_LAYER_FIXED="1",
                   PYTHONDONTWRITEBYTECODE="1", **more)
        env.pop("STARX_SAFE_MODE", None)
        began = time.time()
        p = subprocess.run(["bash", os.path.join(ROOT, request.param, SUPERVISOR)], env=env, timeout=60, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        starts = [line.split("|") for line in (tmp_path / "home" / "starts").read_text().splitlines()]
        names = {path: name for name, path in layers.items()}
        for layer, _, app in starts:
            assert app == layer + "/bin/starx-app"  # the apps come from the same JStarx as the desk
        return p.returncode, [(names[layer], safe == "1") for layer, safe, _ in starts], system.asked, time.time() - began
    yield start
    screen.close()
    system.socket.close()


def test_a_desk_that_is_closed_on_purpose_stays_closed(desk):
    code, starts, asked, _ = desk([0, 1])
    assert (code, starts, asked) == (0, [("mine", False)], [])


def test_a_desk_that_stops_is_started_again(desk):
    code, starts, asked, took = desk([1, 139, 0])
    assert (code, starts, asked) == (0, [("mine", False)] * 3, [])
    assert took > 1.5  # (with a pause each time, or a broken desk would keep the whole Jetson busy)


def test_after_three_stops_in_a_row_it_asks_for_a_repair(desk):
    code, starts, asked, _ = desk([1, 1, 1, 0])
    assert starts == [("mine", False)] * 3 + [("factory", True)]  # then the JStarx from the card image, in Safe Mode
    assert asked == ["shell_failed"] and code == 0


@pytest.mark.parametrize("runs, repairs", [(85, 1), (95, 0)])
def test_only_stops_that_follow_quickly_are_in_a_row(desk, tmp_path, runs, repairs):
    """A desk that stops once an hour is annoying, but the version before would not be better."""
    (tmp_path / "uptime").write_text("20.00 9.00\n")
    code, starts, asked, _ = desk([1, 1, 1, 0], JSTARX_UPTIME=str(tmp_path / "uptime"), RUNS=str(runs))
    assert asked == ["shell_failed"] * repairs and len(starts) == 4 and code == 0


def test_the_time_of_day_may_jump_while_the_desk_keeps_stopping(desk, tmp_path):
    """A Jetson has no battery for its clock. It gets the time from the internet, right when a new version shows its desk."""
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "date").write_text('#!/bin/sh\necho x >> "$HOME/asked"\necho $(($(wc -l < "$HOME/asked") * 1000000))\n')
    (tmp_path / "tools" / "date").chmod(0o755)
    _, starts, asked, _ = desk([1, 1, 1, 0], PATH=f"{tmp_path / 'tools'}:{os.environ['PATH']}")
    assert asked == ["shell_failed"] and len(starts) == 4


@pytest.mark.parametrize("tree", ["os", "os-22"])
def test_without_a_working_graphics_chip_the_session_draws_by_itself(tree, tmp_path):
    """Also when the internet sets the clock in that very moment (see above)."""
    tools = tmp_path / "layer" / "bin"  # (the session looks there first)
    tools.mkdir(parents=True)
    (tools / "labwc").write_text('#!/bin/sh\necho "${WLR_RENDERER:-auto}" >> "$HOME/tried"\n[ "$WLR_RENDERER" = pixman ]\n')
    (tools / "date").write_text('#!/bin/sh\necho x >> "$HOME/asked"\necho $(($(wc -l < "$HOME/asked") * 1000000))\n')
    for name in ("labwc", "date"):
        (tools / name).chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith("WLR_")}
    env.update(HOME=str(tmp_path), XDG_RUNTIME_DIR=str(tmp_path))
    with open(os.path.join(ROOT, tree, "pkgs", "jstarx-core", "bin", "starx-session")) as f:
        script = f.read()
    assert script.count("/sys/class/drm/card*-*/status") == script.count("/etc/jstarx/factory-layer") == 1
    (tmp_path / "card0-HDMI-A-1").mkdir()
    (tmp_path / "card0-HDMI-A-1" / "status").write_text("connected\n")
    script = script.replace("/sys/class/drm/card*-*/status", f"{tmp_path}/card*-*/status").replace("/etc/jstarx/factory-layer", f"{tmp_path}/layer")
    assert subprocess.run(["bash", "-c", script], env=env, timeout=30).returncode == 0
    assert (tmp_path / "tried").read_text().split() == ["auto", "pixman"]


def test_a_session_that_ends_is_no_crash(desk):
    code, starts, asked, _ = desk([1, 1, "gone", 1])
    assert (code, starts, asked) == (0, [("mine", False)] * 3, [])
