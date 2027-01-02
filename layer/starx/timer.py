"""The timer of the desktop: Star Clock sets it, the island shows it, and the shell tells when it is over.

The end is counted from the start of the Jetson, not from the time of day: a Jetson Nano has no battery for its clock,
so the time of day jumps as soon as it finds the internet."""
import json
import os
import time

from . import paths
from .settings import atomic_write_json

NAME = "timer.json"
LONGEST = 24 * 3600 - 1


def _path():
    return os.path.join(paths.RUNTIME, NAME)


def uptime():
    return time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))


def when(up):
    """The time of day of something that happened when the Jetson was on for `up` seconds, by the clock as it is now."""
    return time.time() - max(0.0, uptime() - up)


def get():
    """state: off, running, paused or over. left and total are seconds, uptime is how long the Jetson is on."""
    off = {"state": "off", "left": 0, "total": 0, "label": "", "uptime": uptime()}
    try:
        with open(_path(), encoding="utf-8") as f:
            t = json.load(f)
        out = {"state": str(t["state"]), "left": float(t["left"]), "total": float(t["total"]), "label": str(t.get("label", "")),
               "uptime": off["uptime"]}
        if out["state"] == "running":
            out["left"] = round(float(t["end"]) - uptime(), 3)
    except (OSError, ValueError, KeyError, TypeError):
        return off
    return out if out["state"] in ("running", "paused", "over") else off


def put(state, left=0, total=0, label=""):
    if state not in ("off", "running", "paused", "over"):
        raise ValueError("a timer can be off, running, paused or over")
    left, total = max(0.0, min(LONGEST, float(left))), max(0.0, min(LONGEST, float(total)))
    if state in ("running", "paused") and left <= 0:
        raise ValueError("a timer needs some time")
    atomic_write_json(_path(), {"state": state, "left": left, "total": max(left, total), "end": uptime() + left, "label": str(label)[:60]})
    return get()


def words(seconds):
    """120 -> "2 minutes", 5400 -> "1 hour and 30 minutes", 90 -> "1 minute and 30 seconds"."""
    s = int(round(seconds))
    parts = [(s // 3600, "hour"), (s % 3600 // 60, "minute"), (s % 60, "second")]
    said = [f"{n} {name}{'' if n == 1 else 's'}" for n, name in parts if n]
    return " and ".join(said[:2]) or "0 seconds"
