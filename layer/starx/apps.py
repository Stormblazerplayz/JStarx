"""The list of apps the shell knows about, and how to start them."""
import json
import os
import shlex
import shutil
import subprocess
import time

from . import paths

BUILTIN = [
    # id, name, kind, target, app_id, icon, category, description
    ("firefox", "Firefox", "exec", ["firefox"], "firefox", "globe", "Internet", "Browse the web."),
    ("claude", "Claude", "exec", ["starx-claude"], "claude", "claude", "AI", "Chat with Claude by Anthropic."),
    ("spark", "Spark", "web", "apps/spark/index.html", "os.jstarx.spark", "spark", "AI", "Spark 1, your built-in assistant."),
    ("ai", "AI Center", "web", "apps/ai/index.html", "os.jstarx.ai", "ai", "AI", "Run and train AI models 24/7."),
    ("settings", "Settings", "web", "apps/settings/index.html", "os.jstarx.settings", "settings", "System", "Wi-Fi, looks, power, updates and repair."),
    ("store", "Star Store", "web", "apps/store/index.html", "os.jstarx.store", "store", "System", "Install official JStarx apps."),
    ("terminal", "Terminal", "exec", ["foot"], "foot", "terminal", "System", "Type commands."),
    ("snake", "Wire Snake", "web", "games/snake/index.html", "os.jstarx.snake", "snake", "Games", "Collect the lights and don't bite your own wire."),
    ("dodge", "Bolt Dodge", "web", "games/dodge/index.html", "os.jstarx.dodge", "dodge", "Games", "Drive your robot car between falling bolts."),
    ("breaker", "Block Breaker", "web", "games/breaker/index.html", "os.jstarx.breaker", "breaker", "Games", "Knock down the wooden blocks."),
]

NIX_APPS_FILE = os.path.join(paths.DATA, "nix-apps.json")
RECENT_FILE = os.path.join(paths.DATA, "recent.json")

# xterm has no config file of its own here: the look travels with the command. The 16 colours are the
# same as in assets/foot.ini (made by tools/make_look.py).
TERM_COLOURS = ("14191b", "e8604c", "57c97b", "ffc52e", "5b93ee", "c58ce0", "5cc4bd", "e9ece6",
                "5f6b6f", "ff8d7a", "8be3a6", "ffdb7a", "9bbcf7", "dfb5f0", "9be0da", "ffffff")
XTERM = (["xterm", "-fa", "JetBrains Mono", "-fs", "12", "-bg", "#14191b", "-fg", "#e9ece6", "-cr", "#ffc52e", "-b", "14", "-sl", "4000",
          "-title", "Terminal"] + [x for i, c in enumerate(TERM_COLOURS) for x in ("-xrm", f"XTerm*color{i}: #{c}")])


def icon_url(name):
    """One of the drawings in web/icons, or a picture given by its full path. Unknown names get the cardboard box."""
    if str(name).startswith("/"):
        return "file://" + name
    path = os.path.join(paths.WEB, "icons", f"{name}.svg")
    return "file://" + (path if os.path.exists(path) else os.path.join(paths.WEB, "icons", "box.svg"))


def _wayland():
    return bool(os.environ.get("WAYLAND_DISPLAY"))


def _terminal():
    """foot draws on Wayland only; the X11 desktops (Jetson carrier board, JetPack) use xterm, even if foot is installed."""
    return "foot" if _wayland() and shutil.which("foot") else "xterm"


def _foot():
    """foot in the JStarx look. Your own ~/.config/foot/foot.ini comes first."""
    mine = os.path.join(os.path.dirname(paths.CONFIG), "foot", "foot.ini")
    return ["foot"] if os.path.exists(mine) else ["foot", "-c", os.path.join(paths.ASSETS, "foot.ini")]


def terminal_command(run=None):
    """The command that opens a terminal window, running `run` in it (a list) or the shell."""
    cmd = _foot() if _terminal() == "foot" else list(XTERM)
    return cmd + (["-e"] + list(run) if run else [])


def _builtin_records():
    out = []
    for aid, name, kind, target, app_id, icon, cat, desc in BUILTIN:
        if aid == "terminal":
            target, app_id = terminal_command(), _terminal()
        out.append({
            "id": aid, "name": name, "kind": kind, "app_id": app_id, "icon": icon_url(icon),
            "category": cat, "description": desc, "builtin": True,
            "exec": target if kind == "exec" else None,
            "entry": os.path.join(paths.WEB, target) if kind == "web" else None,
        })
    return out


def version(text):
    """"2.0.10" as something that can be compared."""
    return tuple(int(x) if x.isdigit() else 0 for x in str(text).split("."))


def _manifest(folder):
    with open(os.path.join(folder, "app.json")) as f:
        m = json.load(f)
    return dict(m, entry=os.path.join(folder, m.get("entry", "index.html")), icon=os.path.join(folder, m.get("icon", "icon.svg")))


def _newest_copy(name):
    """An app from the store: the copy that was installed, or the one that came with this JStarx when that is newer.
    Apps are drawn with the look of JStarx, so they have to move along with it. Nothing is copied for that: after going
    back to the version before, the installed copy is still the one that fits there."""
    ours = None
    try:
        ours = _manifest(os.path.join(paths.LAYER, "store", "apps", name))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    try:
        mine = _manifest(os.path.join(paths.USER_APPS, name))
    except (OSError, ValueError, TypeError, AttributeError):  # a damaged copy
        mine = {}
    return ours if ours and version(ours.get("version", "0")) > version(mine.get("version", "0")) else mine


def _user_web_apps():
    out = []
    try:
        names = sorted(os.listdir(paths.USER_APPS))
    except OSError:
        return out
    for name in names:
        if name.startswith("."):  # an installation that was cut short
            continue
        try:
            m = _newest_copy(name)
            entry, icon = m["entry"], m["icon"]
            out.append({
                "id": m["id"], "name": m.get("name", m["id"]), "kind": "web", "app_id": "os.jstarx." + m["id"],
                "icon": "file://" + icon if os.path.exists(icon) else icon_url("box"),
                "category": m.get("category", "Apps"), "description": m.get("description", ""), "builtin": False,
                "exec": None, "entry": entry, "version": m.get("version", "1.0.0"), "source": "store",
            })
        except (KeyError, TypeError):
            continue
    return out


def _nix_apps():
    try:
        with open(NIX_APPS_FILE) as f:
            items = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for m in items if isinstance(items, list) else []:
        try:
            cmd = m["exec"] if isinstance(m["exec"], list) else shlex.split(m["exec"])
            app_id = m.get("app_id", m["id"])
            if cmd and cmd[0] == "foot":  # a program that runs in a terminal: use the one that works here
                cmd = terminal_command(cmd[2:] if cmd[1:2] == ["-e"] else cmd[1:])
                app_id = _terminal() if app_id == "foot" else app_id
            out.append({
                "id": m["id"], "name": m["name"], "kind": "exec", "app_id": app_id,
                "icon": icon_url(m.get("icon", "box")), "category": m.get("category", "Apps"),
                "description": m.get("description", ""), "builtin": False,
                "exec": cmd,
                "entry": None, "source": "store-nix",
            })
        except (KeyError, TypeError):
            continue
    return out


def all_apps():
    seen, out = set(), []
    for rec in _builtin_records() + _user_web_apps() + _nix_apps():
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        out.append(rec)
    return out


def find(app_id):
    for rec in all_apps():
        if rec["id"] == app_id:
            return rec
    return None


def recent():
    """What was opened last, newest first: [{"id", "time"}]."""
    try:
        with open(RECENT_FILE) as f:
            items = json.load(f)
        return [{"id": str(i["id"]), "time": float(i["time"])} for i in items][:12]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def remember(app_id):
    from .settings import atomic_write_json
    items = [{"id": app_id, "time": time.time()}] + [i for i in recent() if i["id"] != app_id]
    try:
        atomic_write_json(RECENT_FILE, items[:12])
    except OSError:
        pass


def _without_ours(python_path):
    """Our Python finds the desk and its own gi and cairo through PYTHONPATH. Other programs bring another Python, in which
    those do not work (GIMP's plug-ins, things that people write in the terminal)."""
    return ":".join(p for p in python_path.split(":") if p and p != paths.LAYER and not p.endswith("-starx-python-ready"))


def launch(rec, page=None, extra_env=None):
    """Start an app in its own process (a crash never takes the shell down). `page`: where a JStarx app opens."""
    env = dict(os.environ)
    if rec["kind"] == "web":
        argv = shlex.split(os.environ.get("STARX_APP_BIN", "starx-app")) + [rec["id"]] + ([str(page)] if page else [])
    else:
        argv = list(rec["exec"])
        env["PYTHONPATH"] = _without_ours(env.get("PYTHONPATH", ""))
        if not env["PYTHONPATH"]:
            del env["PYTHONPATH"]
    env.update(extra_env or {})
    try:
        subprocess.Popen(argv, env=env, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=paths.HOME)
        return True
    except OSError as e:
        return str(e)
