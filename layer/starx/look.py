"""The look of everything JStarx does not draw itself: title bars made by the window manager, GTK programs, Firefox.

The themes are in the layer (assets/themes, made by tools/make_look.py). One link decides which one is used:
~/.themes/JStarx points to the theme for white or for night paper. openbox, labwc and GTK all look there before they
look in the system. Other links give the fonts of the layer to every program, and its top bar to Firefox."""
import configparser
import os
import shutil
import subprocess

from . import paths

THEMES = os.path.join(paths.ASSETS, "themes")
OURS = ("/assets/fonts", "/assets/firefox/userChrome.css", "/assets/firefox/user.js")  # what our links end in


def theme(paper):
    """The folder of the theme that belongs to a paper ("white" or "night")."""
    return os.path.join(THEMES, "JStarx-night" if paper == "night" else "JStarx")


def _ours(target):
    """Was a link made by us (by this layer, or by an older one that may be gone)?"""
    return "/assets/themes/JStarx" in target or target.endswith(OURS)


def _link(path, target):
    """Make path a link to target. True if it changed. Something the user put there themselves is left alone."""
    try:
        if os.path.islink(path):
            now = os.readlink(path)
            if now == target or not _ours(now):
                return False
        elif os.path.exists(path):
            return False
        os.makedirs(os.path.dirname(path), exist_ok=True)
        new = f"{path}.{os.getpid()}"
        os.symlink(target, new)
        os.replace(new, path)
        return True
    except OSError as e:
        print(f"look: {path}: {e}", flush=True)
        return False


def _tell_window_manager():
    """Draw the borders of the open windows again."""
    wm = "labwc" if os.environ.get("WAYLAND_DISPLAY") else "openbox"
    if not shutil.which(wm):
        return False
    try:
        return subprocess.run([wm, "--reconfigure"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def firefox():
    """Firefox's top bar steps around the Dynamic Island. Returns the folder of the profile that Firefox opens."""
    base = os.path.join(paths.HOME, ".mozilla", "firefox")
    ini = os.path.join(base, "profiles.ini")
    if not os.path.isfile(ini):  # Firefox never ran here: give it one profile
        os.makedirs(os.path.join(base, "jstarx.default"), exist_ok=True)
        with open(ini, "w", encoding="utf-8") as f:
            f.write("[General]\nStartWithLastProfile=1\nVersion=2\n\n"
                    "[Profile0]\nName=default\nIsRelative=1\nPath=jstarx.default\nDefault=1\n")
    conf = configparser.ConfigParser(interpolation=None, strict=False)
    conf.read(ini, encoding="utf-8")
    profiles = [conf[s] for s in conf.sections() if s.startswith("Profile") and conf[s].get("Path")]
    if not profiles:
        return None
    path = next((p for p in profiles if p.get("Default") == "1"), profiles[0])["Path"]
    folder = os.path.join(base, path)  # an absolute path stays as it is
    _link(os.path.join(folder, "chrome", "userChrome.css"), os.path.join(paths.ASSETS, "firefox", "userChrome.css"))
    if os.path.basename(folder) == "jstarx.default":  # only in our own profile: these switch the style sheet on
        _link(os.path.join(folder, "user.js"), os.path.join(paths.ASSETS, "firefox", "user.js"))
    return folder


def apply(paper):
    """Follow the paper chosen in Settings. Open windows get their new borders now, programs when they start again."""
    _link(os.path.join(os.path.dirname(paths.DATA), "fonts", "jstarx"), os.path.join(paths.ASSETS, "fonts"))
    changed = _link(os.path.join(paths.HOME, ".themes", "JStarx"), theme(paper))
    if changed:
        _tell_window_manager()
    try:
        firefox()
    except (OSError, configparser.Error) as e:
        print(f"look: firefox: {e}", flush=True)
    return changed
