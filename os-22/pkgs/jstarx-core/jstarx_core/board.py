"""The Jetson board image: which version of the system starts next (/sbin/init there is os-22/board-init.sh).

JStarx comes along inside the system on that image, so an update replaces both together. A new version is kept once its
desk has really appeared. Until then the version before it stays the good one: /sbin/init goes back to it when the new
one does not get that far in two starts, and undo() goes back at once when the desk of the new one keeps stopping, also
when it had appeared before in that same start. A robot often starts without a screen: that says nothing about a new
version, so such a start does not count (watch()).

Files in /boot/jstarx-board: next = what starts, good = the last one whose desk appeared, tries = starts of "next" so
far, bad = a version that did not work here, alone = starts without a screen that did not count. On the other images the
folder does not exist and nothing here does anything.
"""
import glob
import os
import time

from .common import RUN, log, run

BOOT = os.environ.get("JSTARX_BOARD_BOOT", "/boot/jstarx-board")
GCROOTS = os.environ.get("JSTARX_GCROOTS", "/nix/var/nix/gcroots/jstarx")
BOOTED = os.environ.get("JSTARX_BOOTED_SYSTEM", "/run/booted-system")
SCREENS = os.environ.get("JSTARX_EXTCON", "/sys/class/extcon")  # what is plugged in, says NVIDIA's kernel
FORGIVEN = 10  # so many starts without a screen do not count. Not more: should the kernel be wrong, a broken version must not stay
BEFORE = os.path.join(RUN, "board-before")  # the good version until this start. In /run, so the next start does not know it


def is_board():
    return os.path.isdir(BOOT)


def read(name):
    """A file of /boot/jstarx-board, or the file with this whole path."""
    try:
        with open(os.path.join(BOOT, name)) as f:
            return f.readline().strip()
    except OSError:
        return ""


def write(name, text):
    """Replace a file in one step and write it to the card, so a power cut cannot damage it."""
    path = os.path.join(BOOT, name)
    with open(path + ".new", "w") as f:
        f.write(text + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(path + ".new", path)


def keep(name, target):
    """Cleaning up must not throw this system away."""
    os.makedirs(GCROOTS, exist_ok=True)
    link = os.path.join(GCROOTS, name)
    if os.path.lexists(link + ".new"):
        os.remove(link + ".new")
    os.symlink(target, link + ".new")
    os.replace(link + ".new", link)  # in one step: there is never a moment without protection


def start_next(target):
    """Start this system from now on (it was just installed)."""
    keep("next", target)
    write("tries", "0")
    write("next", target)
    for name in ("bad", "alone"):
        try:
            os.remove(os.path.join(BOOT, name))
        except OSError:
            pass
    os.sync()


def mark_ok():
    """The desk of the running version has appeared: this is the one to go back to from now on."""
    here, before = os.path.realpath(BOOTED), read("good")
    if not is_board() or here != read("next") or here == before:
        return False
    os.makedirs(RUN, exist_ok=True)
    write(BEFORE, before)
    keep("good", here)
    write("good", here)
    write("tries", "0")
    os.sync()
    log("board: keeping", here)
    return True


def undo():
    """The desk of a new version keeps stopping in its first start: start the version before it again.
    True when there is one to go back to (the caller restarts the computer)."""
    here, back = os.path.realpath(BOOTED), read("good")
    if here == back:  # its desk was there for a moment, so it counts as good already
        back = read(BEFORE)
    if not is_board() or not back or here != read("next") or here == back or not os.path.exists(os.path.join(back, "init")):
        return False
    write("bad", here)
    write("tries", "0")
    write("next", back)
    keep("good", back)
    write("good", back)
    os.sync()
    log("board: going back from", here, "to", back)
    return True


def screen():
    """Whether a screen is plugged in, or None when this kernel does not tell."""
    plugged = None
    for path in glob.glob(os.path.join(SCREENS, "*", "state")):
        try:
            with open(path) as f:
                lines = f.read().split()
        except OSError:
            continue
        for name, _, on in (line.partition("=") for line in lines):  # (others are there too, like USB=1)
            if name in ("HDMI", "DP", "DVI", "VGA"):
                plugged = bool(plugged) or on == "1"
    return plugged


def forgive():
    """The running version is on trial and nobody has a screen to see its desk on: this start does not count."""
    here = os.path.realpath(BOOTED)
    if not is_board() or here != read("next") or here == read("good") or screen() is not False:
        return False
    tries, times = (int(n) if n.isdigit() else 0 for n in (read("tries"), read("alone")))
    if not tries or times >= FORGIVEN:
        return False
    write("alone", str(times + 1))
    write("tries", str(tries - 1))
    os.sync()
    log("board: no screen, this start does not count")
    return True


def watch(every=10, patience=60):
    """Runs as long as the board does. patience: a version that stops the whole computer does so before that."""
    had, end = screen(), time.monotonic() + patience
    while True:
        time.sleep(every)
        have = screen()
        if end and time.monotonic() >= end:
            end = None
            forgive()
        if have and had is False:  # a screen was plugged in: without one, the desk may have given up
            state = run(["systemctl", "is-failed", "display-manager"], timeout=30)
            if state is not None and state.returncode == 0:
                log("board: a screen is there now, starting the desk")
                run(["systemctl", "reset-failed", "display-manager"], timeout=30)
                run(["systemctl", "--no-block", "restart", "display-manager"], timeout=30)
        had = have
