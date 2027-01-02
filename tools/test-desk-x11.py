#!/usr/bin/env python3
"""Try the board's desk (X11, openbox) on a screen that is not there, with a real mouse and a real keyboard.

    python3 tools/test-desk-x11.py OUTDIR [WIDTHxHEIGHT]

It clicks, types, opens every app and makes things crash on purpose. It also looks into the memory of that screen many hundred
times a second: nobody finds a black picture of a fiftieth of a second on a screenshot, but everybody sees it on a real screen.
It prints what is wrong and puts pictures into OUTDIR. Nothing of it touches your own home folder or your own screen.

With Nix, everything it needs comes in the versions of the board, and this is all there is to do (about seven minutes):

    nix-shell default-22.nix -A deskShell --run "python3 tools/test-desk-x11.py OUTDIR"

Without: Xvfb, openbox, xcompmgr, xsetroot, xset, xrandr, wmctrl, xdotool, import (ImageMagick), and a Python with PyGObject, pycairo
and WebKit2GTK for the desk itself. If that is another one than python3: STARX_PYTHON=/path/to/starx-python."""
import collections
import json
import mmap
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEEDS = "Xvfb openbox xcompmgr xsetroot xset xrandr wmctrl xdotool import".split()
QUIET = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


APPS = "settings store ai spark snake dodge breaker".split()


class Screen:
    """The memory of the screen: what somebody in front of it would see right now."""

    def __init__(self, path):
        with open(path, "rb") as f:
            self.m = mmap.mmap(f.fileno(), 0, mmap.MAP_SHARED, mmap.PROT_READ)
        head = struct.unpack(">25I", self.m[:100])  # the header of an X window dump
        self.first, self.stride, self.size, self.w, self.h = head[0] + head[19] * 12, head[12], head[11] // 8, head[4], head[5]

    def at(self, x, y):
        i = self.first + y * self.stride + x * self.size
        return self.m[i:i + 3]

    def colours(self):
        """So many colours there are in the middle of the screen, and how much of it has the one that is there the most."""
        seen = collections.Counter(self.at(x, y) for x in range(self.w // 20, self.w, 9) for y in range(self.h // 10, self.h, 9))
        return len(seen), seen.most_common(1)[0][1] / sum(seen.values())


class Desk:
    """The desk on a screen of its own, with an empty home folder."""

    def __init__(self, out, size):
        self.out, (self.w, self.h) = out, size
        self.top = tempfile.mkdtemp(prefix="jstarx-desk-")
        self.started, self.asked = [], 0
        folders = {name: os.path.join(self.top, name) for name in ("home", "xdg", "run", "state", "screen")}
        for path in folders.values():
            os.makedirs(path, mode=0o700)
        self.settings = os.path.join(folders["home"], ".config", "jstarx", "settings.json")
        os.makedirs(os.path.dirname(self.settings))
        with open(self.settings, "w") as f:
            json.dump({"welcome_done": True}, f)
        fonts = os.path.join(folders["home"], ".local", "share", "fonts")
        os.makedirs(fonts)
        os.symlink(os.path.join(ROOT, "layer", "assets", "fonts"), os.path.join(fonts, "jstarx"))
        self.env = {k: v for k, v in os.environ.items() if k not in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS")}
        self.env.update(
            HOME=folders["home"], XDG_RUNTIME_DIR=folders["xdg"], JSTARX_LAYER=os.path.join(ROOT, "layer"), JSTARX_RUN=folders["run"],
            JSTARX_STATE=folders["state"], STARXD_SOCKET=os.path.join(self.top, "starxd.sock"), STARAI_SOCKET=os.path.join(self.top, "starai.sock"),
            OPENBOX_CONFIG=os.path.join(ROOT, "os-22", "config", "openbox", "rc.xml"), LIBGL_ALWAYS_SOFTWARE="1", STARX_CONSOLE="1", STARX_TEST="1",
            STARX_PYTHON=os.environ.get("STARX_PYTHON") or shutil.which("python3"),
            PATH=os.pathsep.join([os.path.join(ROOT, "layer", "bin"), os.path.join(ROOT, "os", "pkgs", "jstarx-core", "bin"), os.environ["PATH"]]))
        number, told = os.pipe()
        self.start(["Xvfb", "-displayfd", str(told), "-screen", "0", f"{self.w}x{self.h}x24", "-fbdir", folders["screen"], "-nolisten", "tcp"], pass_fds=(told,))
        os.close(told)
        with os.fdopen(number) as f:
            self.env["DISPLAY"] = ":" + f.readline().strip()
        self.screen = Screen(os.path.join(folders["screen"], "Xvfb_screen0"))
        self.log = open(os.path.join(out, "session.log"), "w")
        self.start(["bash", os.path.join(ROOT, "jetpack", "files", "starx-session-x11")], env=self.env, stdout=self.log, stderr=self.log)
        if not self.until(self.healthy, 120):
            raise SystemExit(f"The desk did not start, see {self.log.name}")
        time.sleep(3)

    def healthy(self):
        return '"healthy": true' in self.run("starx-ctl", "health")

    @staticmethod
    def until(what, seconds):
        """Wait until it is so, but not longer than that. Says whether it is."""
        end = time.time() + seconds
        while time.time() < end:
            if what():
                return True
            time.sleep(.25)
        return False

    def start(self, command, **kw):
        kw = dict(QUIET, **kw)
        self.started.append(subprocess.Popen(command, start_new_session=True, **kw))

    def stop(self):
        for p in reversed(self.started):
            for how in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, how)
                    p.wait(3)
                    break
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    continue
        self.log.close()
        shutil.rmtree(self.top, ignore_errors=True)

    def run(self, *command):
        return subprocess.run(command, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True).stdout.strip()

    # ------------------------------------------------ what a person does
    def ctl(self, *words, wait=1.2):
        answer = self.run("starx-ctl", *words)
        time.sleep(wait)
        return answer

    def click(self, x, y, wait=1.3):
        self.run("xdotool", "mousemove", str(x), str(y))
        time.sleep(.25)
        self.run("xdotool", "click", "1")
        time.sleep(wait)

    def type(self, words, wait=.8):
        self.run("xdotool", "type", "--delay", "60", words)
        time.sleep(wait)

    def keys(self, *keys, wait=1):
        for key in keys:
            self.run("xdotool", "key", key)
            time.sleep(.3)
        time.sleep(wait)

    def picture(self, name):
        self.run("import", "-window", "root", os.path.join(self.out, name + ".png"))

    # ------------------------------------------------ what a person sees
    def keyboard(self):
        """The name of the window that gets what is typed."""
        return self.run("xdotool", "getwindowfocus", "getwindowname")

    def card(self):
        return json.loads(self.run("starx-ctl", "state") or "{}").get("overlay")

    def ask(self, page, expression):
        """The value of a JavaScript expression in a page of the shell. It comes back as the user name in the settings of this home."""
        self.asked += 1
        mark = f"{self.asked}|"
        self.run("starx-ctl", "js", page, f"StarX.call('settings.set', {{path: 'user.name', value: '{mark}' + ({expression})}})")
        for _ in range(60):
            time.sleep(.05)
            try:
                with open(self.settings) as f:
                    name = json.load(f).get("user", {}).get("name", "")
            except ValueError:
                continue
            if name.startswith(mark):
                return name[len(mark):]
        return "no answer"

    def message(self):
        """The message that is rolled out at the top, or ''."""
        return self.ask("island", "document.querySelector('#note').classList.contains('on') ? document.querySelector('#note .sum').textContent : ''")

    def pages(self):
        """The processes that draw the pages."""
        return self.processes("WebKitWebProcess") or self.processes(".WebKitWebProces")

    @staticmethod
    def parents(pid):
        """Who started this process, and who started that one, and so on."""
        line = []
        while pid > 1:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rsplit(")", 1)[1].split()[1])
            line.append(pid)
        return line

    def processes(self, name, *words):
        """The processes of this desk with that name, and with those words behind it."""
        found = []
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    command, *more = f.read().decode(errors="replace").split("\0")
                with open(f"/proc/{pid}/environ", "rb") as f:
                    mine = ("HOME=" + self.env["HOME"]).encode() in f.read().split(b"\0")
            except OSError:
                continue
            if mine and os.path.basename(command).startswith(name) and all(word in more for word in words):
                found.append(int(pid))
        return found


class Eye(threading.Thread):
    """Looks at a few spots of the screen memory as often as it can, and remembers every colour that was there."""

    def __init__(self, desk):
        super().__init__(daemon=True)
        self.spots = [(int(desk.w * x), int(desk.h * y)) for x, y in ((.83, .21), (.57, .65), (.36, .93), (.5, .5))]
        self.seen, self.looks, self.open, self.screen = [[] for _ in self.spots], 0, True, desk.screen
        self.start()

    def run(self):
        while self.open:
            for seen, (x, y) in zip(self.seen, self.spots):
                colour = self.screen.at(x, y)
                if not seen or seen[-1] != colour:
                    seen.append(colour)
            self.looks += 1
            time.sleep(.0004)

    def close(self):
        self.open = False
        self.join()
        return self

    def black(self):
        return max(seen.count(b"\0\0\0") for seen in self.seen)


class Report:
    def __init__(self):
        self.bad = 0

    def same(self, what, got, want):
        good = got == want
        self.bad += not good
        print(f"  {'ok ' if good else 'BAD'}  {what}" + ("" if good else f": wanted {want!r}, got {got!r}"), flush=True)


def cards(d, r):
    print("Cards, mouse and keyboard")
    middle = (d.w // 2, int(d.h * .65))
    d.run("xdotool", "mousemove", *map(str, middle))
    time.sleep(.5)
    r.same("the desk has the keyboard at rest", d.keyboard(), "starx-desktop")
    d.click(36, 40)
    r.same("a click on the star opens Start", (d.card(), d.keyboard()), ("start", "starx-overlay"))
    d.type("snake")
    r.same("typing searches", d.ask("overlay", "document.activeElement.value"), "snake")
    d.keys("Escape", "Escape")
    r.same("Escape closes it and the desk has the keyboard", (d.card(), d.keyboard()), (None, "starx-desktop"))
    d.type("ter")
    r.same("typing on the desk searches every tool", (d.card(), d.ask("overlay", "document.activeElement.value")), ("launchpad", "ter"))
    d.keys("Escape", "Escape")
    for n in range(7):
        d.run("xdotool", "mousemove", "36", "40", "click", "1")
        time.sleep(.01 * n)
    time.sleep(1.5)
    r.same("after seven fast clicks the keyboard is where the picture is", d.keyboard(), "starx-overlay" if d.card() else "starx-desktop")
    if d.card():
        d.keys("Escape")
    for _ in range(12):
        d.ctl("start", wait=0)
        d.ctl("close", wait=0)
    d.ctl("control", wait=1.6)
    r.same("after twelve fast turns the next card opens", (d.card(), d.keyboard()), ("control", "starx-overlay"))
    d.picture("controls")
    d.click(int(d.w * .8), int(d.h * .75))
    r.same("a click beside the card closes it", d.card(), None)
    d.ctl("launch", "settings", wait=8)
    d.picture("settings")
    r.same("an app has the keyboard", d.keyboard(), "Settings")
    d.ctl("control")
    r.same("a card over the app has it", d.keyboard(), "starx-overlay")
    d.keys("Escape")
    r.same("then the app has it again", d.keyboard(), "Settings")
    d.run("xdotool", "keydown", "alt", "key", "Tab")
    time.sleep(.4)
    d.run("xdotool", "keyup", "alt")
    time.sleep(.6)
    r.same("Alt+Tab does not bring the closed card back", (d.card(), d.keyboard() == "starx-overlay"), (None, False))
    d.run("wmctrl", "-c", "Settings")
    time.sleep(1.5)
    r.same("after closing the app the desk has the keyboard", d.keyboard(), "starx-desktop")


def messages(d, r):
    print("Messages and cards share the top of the screen")

    def say(words, **more):
        d.ctl("notify", json.dumps(dict(more, summary=words, body="A test")), wait=.6)
    say("one")
    r.same("a message comes", d.message(), "one")
    d.ctl("control")
    r.same("Controls opens: it makes room", d.message(), "")
    d.ctl("close", wait=1.8)
    r.same("it does not come again, it was listed in Controls", d.message(), "")
    d.ctl("start")
    say("two")
    r.same("a message waits while a card is open", d.message(), "")
    d.ctl("close", wait=1.8)
    r.same("and comes after that", d.message(), "two")
    time.sleep(5)
    d.ctl("start")
    say("three", urgent=True)
    r.same("an urgent one comes at once", d.message(), "three")
    d.ctl("power", wait=1.5)
    r.same("it makes room for the next card", d.message(), "")
    d.ctl("close", wait=1.8)
    r.same("and comes back", d.message(), "three")
    d.click(d.w // 2, 50)
    r.same("a click puts it away", d.message(), "")
    d.run("xdotool", "mousemove", str(d.w // 2), str(int(d.h * .65)))
    d.ctl("close")


def blinks(d, r):
    print("The screen while cards open and close")
    window_manager = d.processes("openbox")[0]
    for name, times in (("normal", 20), ("with a window manager that hardly gets any time", 15)):
        slow = threading.Event()

        def brake():
            while not slow.wait(.004):
                os.kill(window_manager, signal.SIGSTOP)
                time.sleep(.03)
                os.kill(window_manager, signal.SIGCONT)
        helper = threading.Thread(target=brake, daemon=True)
        if name != "normal":
            helper.start()
        eye = Eye(d)
        for n in range(times):
            d.ctl(("control", "start", "power", "launchpad", "spark")[n % 5], wait=.9)
            d.ctl("close", wait=.6)
        eye.close()
        slow.set()
        if helper.is_alive():
            helper.join()
        os.kill(window_manager, signal.SIGCONT)
        r.same(f"{name}: no black moment while {times} cards open and close ({eye.looks} looks)", eye.black(), 0)


def frozen(d, r):
    print("The desk while the computer has no time for its pages")
    pages = d.pages()
    d.ctl("launch", "settings", wait=8)
    eye = Eye(d)
    before = [seen[-1] for seen in eye.close().seen]
    d.run("wmctrl", "-c", "Settings")
    time.sleep(2)
    want = [seen[-1] for seen in Eye(d).close().seen]
    d.ctl("launch", "settings", wait=8)
    for pid in pages:
        os.kill(pid, signal.SIGSTOP)
    try:
        d.run("wmctrl", "-c", "Settings")
        time.sleep(2.5)
        d.picture("frozen")
        got = [seen[-1] for seen in Eye(d).close().seen]
    finally:
        for pid in pages:
            os.kill(pid, signal.SIGCONT)
    r.same("an app was in front of it", before != want, True)
    r.same("the desk keeps its picture", got, want)


def apps(d, r):
    print("Every app opens, shows something and ends")
    for app in APPS:
        d.ctl("launch", app, wait=0)
        there = d.until(lambda: f"os.jstarx.{app}." in d.run("wmctrl", "-lx"), 30)
        full = there and d.until(lambda: d.screen.colours()[0] > 30 and d.screen.colours()[1] < .96, 30)
        time.sleep(1)
        d.picture("app-" + app)
        r.same(f"{app} shows its page", full or d.screen.colours(), True)
        d.run("wmctrl", "-xc", f"os.jstarx.{app}.")
        r.same(f"{app} ends", d.until(lambda: not d.processes("python3", "starx.app", app), 15), True)


def crashes(d, r):
    print("Things that crash come back by themselves")
    d.run("xdotool", "mousemove", str(d.w // 2), str(int(d.h * .65)))
    time.sleep(1)
    want = [seen[-1] for seen in Eye(d).close().seen]

    def like_before():
        return [seen[-1] for seen in Eye(d).close().seen] == want and d.keyboard() == "starx-desktop"
    for name, card in (("the pages of the desk", None), ("the same with a card open", "start")):
        if card:
            d.ctl(card)
        before = d.pages()
        for pid in before:
            os.kill(pid, signal.SIGKILL)
        r.same(f"{name}: new ones are there", d.until(lambda: d.pages() and not set(d.pages()) & set(before), 30), True)
        r.same(f"{name}: they answer", [d.until(lambda: d.ask(page, "6 * 7") == "42", 40) for page in ("desktop", "rail", "island", "overlay")], [True] * 4)
        r.same(f"{name}: the desk looks like before", d.until(like_before, 20), True)
        r.same(f"{name}: a card opens", (d.ctl("control") and d.card(), d.keyboard()), ("control", "starx-overlay"))
        d.ctl("close")
    d.ctl("launch", "settings", wait=8)
    for pid in d.pages():
        if d.processes("python3", "starx.app", "settings")[0] in d.parents(pid):
            os.kill(pid, signal.SIGKILL)
    time.sleep(1)
    r.same("the page of an app", d.until(lambda: d.screen.colours()[0] > 30 and d.screen.colours()[1] < .96, 30), True)
    d.picture("app-again")
    d.run("wmctrl", "-c", "Settings")
    time.sleep(2)
    old = d.processes("python3", "starx.shell")
    for pid in old:
        os.kill(pid, signal.SIGKILL)
    r.same("the whole desk", d.until(lambda: d.processes("python3", "starx.shell") not in ([], old) and d.healthy(), 90), True)
    r.same("it looks like before", d.until(like_before, 30), True)
    d.picture("desk-again")


def sizes(d, r):
    print("Another screen size while the cards are away")
    d.run("xrandr", "--newmode", "small", "74.5", "1280", "1390", "1430", "1650", "720", "725", "730", "750")
    d.run("xrandr", "--addmode", "screen", "small")
    for name, mode, width in (("small", "small", 1280), ("big", f"{d.w}x{d.h}", d.w)):
        d.run("xrandr", "--output", "screen", "--mode", mode)
        time.sleep(3)
        d.ctl("start", wait=1.6)
        d.picture(name)
        r.same(f"{name}: the pages know it", d.ask("overlay", "screenX + innerWidth"), str(width))
        d.ctl("close")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    missing = [name for name in NEEDS if not shutil.which(name)]
    if missing:
        raise SystemExit("Not installed: " + ", ".join(missing))
    os.makedirs(sys.argv[1], exist_ok=True)
    size = [int(n) for n in (sys.argv[2] if len(sys.argv) > 2 else "1920x1080").split("x")]
    d, r = Desk(os.path.abspath(sys.argv[1]), size), Report()
    try:
        d.picture("desk")
        for part in (cards, messages, blinks, frozen, sizes, apps, crashes):
            part(d, r)
        with open(d.log.name) as f:
            r.same("nothing in the log went wrong", [line.strip() for line in f if "Traceback" in line or "JS ERROR" in line], [])
    finally:
        d.stop()
    print(f"{r.bad} bad" if r.bad else "all good")
    raise SystemExit(1 if r.bad else 0)


if __name__ == "__main__":
    main()
