"""Talk to the window manager about open windows.

The JStarx SD card image runs labwc (Wayland) and uses wlrctl. JetPack runs an X11 session with
openbox and uses wmctrl (and xdotool to minimize).
"""
import os
import shutil
import subprocess
import time

# On X11 the windows of Firefox are all called "Navigator". The second half of the name tells them apart:
# "Navigator.firefox" is Firefox itself, "Navigator.claude" is the Claude window that runs in it.
FIREFOX_WINDOW = "Navigator"


def _run(args, timeout=2):
    """stdout of a command ('' if it failed), or None if the program is not installed."""
    if not shutil.which(args[0]):
        return None
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return None


def _ok(args, timeout=2):
    """True only if the program is installed and succeeded."""
    if not shutil.which(args[0]):
        return False
    try:
        return subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _on_wayland():
    # a real Wayland display (labwc sets WAYLAND_DISPLAY); having wlrctl installed is not enough
    return bool(os.environ.get("WAYLAND_DISPLAY")) and shutil.which("wlrctl") is not None


def _is_panel(title):
    """The shell's own panels (desktop, rail, island, overlay) are named starx-<panel>."""
    return title.startswith("starx-")


def _x11_windows():
    """Open X11 windows as [{id, app_id, title}], from 'wmctrl -l -x'."""
    items = []
    for line in (_run(["wmctrl", "-l", "-x"]) or "").splitlines():
        parts = line.split(None, 3)  # window id, desktop, WM_CLASS, then "machine title"
        if len(parts) < 3:
            continue
        wm_class = parts[2]  # "os.jstarx.settings.JStarxApp": the app id, then the class
        instance, _, kind = wm_class.rpartition(".") if "." in wm_class else (wm_class, "", "")
        app_id = kind.lower() or "firefox" if instance == FIREFOX_WINDOW else instance
        title_part = parts[3].split(None, 1) if len(parts) > 3 else []
        title = title_part[1] if len(title_part) > 1 else ""
        items.append({"id": parts[0], "app_id": app_id, "title": title})
    return items


def _x11_id(app_id):
    for w in _x11_windows():
        if w["app_id"] == app_id and not _is_panel(w["title"]):
            return w["id"]
    return None


def windows():
    """List open windows as [{app_id, title}]."""
    if _on_wayland():
        out = _run(["wlrctl", "toplevel", "list"])
        items = []
        for line in (out or "").splitlines():
            app_id, sep, title = line.partition(":")
            if sep:
                items.append({"app_id": app_id.strip(), "title": title.strip()})
        return items
    return [{"app_id": w["app_id"], "title": w["title"]} for w in _x11_windows() if not _is_panel(w["title"])]


def focus(app_id):
    if _on_wayland():
        return _ok(["wlrctl", "toplevel", "focus", f"app_id:{app_id}"])
    wid = _x11_id(app_id)
    return wid is not None and _ok(["wmctrl", "-i", "-a", wid])


def close(app_id):
    if _on_wayland():
        return _ok(["wlrctl", "toplevel", "close", f"app_id:{app_id}"])
    wid = _x11_id(app_id)
    return wid is not None and _ok(["wmctrl", "-i", "-c", wid])


def close_all(app_id):
    """Ask every window of an app to close."""
    if _on_wayland():
        close(app_id)  # wlrctl closes all that match
        return
    for w in _x11_windows():
        if w["app_id"] == app_id and not _is_panel(w["title"]):
            _ok(["wmctrl", "-i", "-c", w["id"]])


def _own_programs():
    """The other JStarx apps that are running: the windows, and those that are still saving after theirs was closed."""
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                if b"starx.app" in f.read().split(b"\0") and os.stat(f"/proc/{pid}").st_uid == os.getuid() and int(pid) != os.getpid():
                    found.append(pid)
        except OSError:
            continue  # it has just ended
    return found


def close_own_apps(mine=None, wait=12):
    """Before the Jetson goes off: close the JStarx apps, and wait until they have saved everything (that is over at once).
    `mine`: the app that asks for it. It stays, because it still has to give the command."""
    for app_id in {w["app_id"] for w in windows() if w["app_id"].startswith("os.jstarx.")} - {f"os.jstarx.{mine}"}:
        close_all(app_id)
    end = time.monotonic() + wait
    while _own_programs() and time.monotonic() < end:
        time.sleep(.2)


def minimize(app_id):
    if _on_wayland():
        return _ok(["wlrctl", "toplevel", "minimize", f"app_id:{app_id}"])
    wid = _x11_id(app_id)
    return wid is not None and _ok(["xdotool", "windowminimize", wid])


def logout_command():
    """The command that ends the desktop session."""
    return ["labwc", "--exit"] if _on_wayland() else ["openbox", "--exit"]
