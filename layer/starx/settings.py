"""User settings with self-repair.

Settings live in ~/.config/jstarx/settings.json. Every load is checked against
DEFAULTS: wrong types or unknown values are replaced, and a broken file is
restored from the last good backup (or defaults). What was fixed is reported,
so Settings -> Repair can show it.
"""
import copy
import json
import os
import tempfile

from . import paths

DEFAULTS = {
    "user": {"name": "Storm"},
    # The old look's options (wallpaper, accent, glass...) are simply not read any more: everybody
    # starts on the cutting mat, and nothing is reported as "repaired".
    "appearance": {
        "mat": "mat",                   # the desk: mat | blueprint | plywood | graph | slate
        "things": True,                 # tools and parts lying on it
        "paper": "white",               # cards and windows: white | night
        "marker": "yellow",             # yellow | blue | red | green
        "text_size": 1.0,               # 0.9 - 1.15
        "motion": "full",               # full | reduced | off
        "bounce": 0.6,                  # 0.0 - 1.0
    },
    "dock": {                           # the tool rail on the left
        "size": 54,                     # a tile, in pixels on a 1920x1080 screen
        "swing": True,
        "autohide": False,
        "pinned": ["firefox", "terminal", "spark", "claude", "store", "settings"],
    },
    "island": {"seconds": False, "ai_activity": True, "notifications": True, "dnd": False},
    "launchpad": {"columns": 7},
    "clock": {"h24": True},
    "power": {"screen_off_min": 5, "dim_min": 3},
    "spark": {
        "model_url": "https://github.com/Stormblazerplayz/JStarx/releases/tag/Spark1",
        "threads": 4,
        "ctx": 2048,
        "fast": False,
        "personality": "You are Spark 1, the friendly built-in assistant of JStarx OS. Keep answers short and clear.",
    },
    "updates": {"auto": True, "branch": "main"},
    "cast": {"auto": True, "device": "", "fps": 15, "resolution": "1280x720"},
    "welcome_done": False,
}

CHOICES = {
    "appearance.mat": ["mat", "blueprint", "plywood", "graph", "slate"],
    "appearance.paper": ["white", "night"],
    "appearance.marker": ["yellow", "blue", "red", "green"],
    "appearance.motion": ["full", "reduced", "off"],
    "cast.resolution": ["854x480", "1280x720", "1920x1080"],
}
RANGES = {
    "appearance.bounce": (0.0, 1.0),
    "appearance.text_size": (0.9, 1.15),
    "dock.size": (36, 80),
    "launchpad.columns": (4, 10),
    "power.screen_off_min": (0, 240),
    "power.dim_min": (0, 240),
    "spark.threads": (1, 16),
    "spark.ctx": (256, 32768),
    "cast.fps": (5, 30),
}


OLD_TOOLS = ["firefox", "spark", "claude", "store", "settings"]  # the dock of JStarx 2


def _from_old_look(raw):
    """Settings that JStarx 2 wrote: somebody who never changed the dock gets the rail with all its tools."""
    look, dock = raw.get("appearance"), raw.get("dock")
    if isinstance(look, dict) and isinstance(dock, dict) and "mat" not in look and dock.get("pinned") == OLD_TOOLS:
        dock["pinned"] = list(DEFAULTS["dock"]["pinned"])


def _validate(data, defaults, prefix, fixes):
    """Return a clean copy of data shaped like defaults."""
    out = {}
    if not isinstance(data, dict):
        fixes.append(f"{prefix or 'settings'}: not a section, reset")
        return copy.deepcopy(defaults)
    for key, dval in defaults.items():
        path = f"{prefix}.{key}" if prefix else key
        if key not in data:
            out[key] = copy.deepcopy(dval)
            continue
        val = data[key]
        if isinstance(dval, dict):
            out[key] = _validate(val, dval, path, fixes)
        elif isinstance(dval, bool):
            if isinstance(val, bool):
                out[key] = val
            else:
                out[key] = dval
                fixes.append(f"{path}: expected on/off, reset")
        elif isinstance(dval, (int, float)):
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                out[key] = dval
                fixes.append(f"{path}: expected a number, reset")
            else:
                lo, hi = RANGES.get(path, (float("-inf"), float("inf")))
                v = min(hi, max(lo, val))
                if v != val:
                    fixes.append(f"{path}: {val} out of range, clamped")
                out[key] = type(dval)(v) if isinstance(dval, int) and not isinstance(dval, bool) else float(v)
        elif isinstance(dval, list):
            if isinstance(val, list) and all(isinstance(x, str) for x in val):
                out[key] = val
            else:
                out[key] = copy.deepcopy(dval)
                fixes.append(f"{path}: expected a list, reset")
        else:  # string
            if isinstance(val, str) and (path not in CHOICES or val in CHOICES[path]):
                out[key] = val
            else:
                out[key] = dval
                fixes.append(f"{path}: invalid value, reset")
    return out


def atomic_write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_kept(path):
    """A file that write_kept() made: the newest copy that can be read, or None."""
    for copy_of in (path, path + ".bak"):
        try:
            with open(copy_of) as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return None


def write_kept(path, data):
    """Save data and keep the version before it. When a bad spot on the SD card eats the file, the other one is still there."""
    try:
        with open(path) as f:
            json.load(f)  # never keep a broken one
        if os.path.lexists(path + ".bak.new"):
            os.remove(path + ".bak.new")
        os.link(path, path + ".bak.new")
        os.replace(path + ".bak.new", path + ".bak")
    except (OSError, ValueError):
        pass
    atomic_write_json(path, data)


class Settings:
    def __init__(self, path=None):
        self.path = path or paths.SETTINGS_FILE
        self.backup = self.path + ".bak"
        self.fixes = []
        self.data = self.load()

    def load(self):
        self.fixes = []
        raw = None
        for candidate, label in ((self.path, "settings"), (self.backup, "backup")):
            try:
                with open(candidate) as f:
                    raw = json.load(f)
                if label == "backup":
                    self.fixes.append("settings.json was damaged, restored from backup")
                break
            except FileNotFoundError:
                continue
            except (OSError, ValueError):
                self.fixes.append(f"{label} file was damaged")
                continue
        if raw is None:
            raw = {}
        if isinstance(raw, dict):
            _from_old_look(raw)
        data = _validate(raw, DEFAULTS, "", self.fixes)
        if self.fixes or not os.path.exists(self.path):
            try:
                self._write(data)
            except OSError as e:  # a full card must not keep the desk away
                print("could not save the settings:", e)
        return data

    def _write(self, data):
        atomic_write_json(self.path, data)
        try:
            atomic_write_json(self.backup, data)
        except OSError:
            pass

    def get(self, path=None):
        if not path:
            return copy.deepcopy(self.data)
        node = self.data
        for part in path.split("."):
            node = node[part]
        return copy.deepcopy(node)

    def set(self, path, value):
        parts = path.split(".")
        candidate = copy.deepcopy(self.data)
        node = candidate
        for part in parts[:-1]:
            if part not in node or not isinstance(node[part], dict):
                raise KeyError(path)
            node = node[part]
        if parts[-1] not in node:
            raise KeyError(path)
        node[parts[-1]] = value
        fixes = []
        clean = _validate(candidate, DEFAULTS, "", fixes)
        if fixes:
            raise ValueError("; ".join(fixes))
        self.data = clean
        self._write(clean)
        return self.get()

    def reset(self):
        self.data = copy.deepcopy(DEFAULTS)
        self._write(self.data)
        return self.get()


DEFAULT_HOME = {
    "items": [
        {"type": "folder", "id": "internet", "name": "Internet", "apps": ["firefox", "claude"]},
        {"type": "folder", "id": "ai", "name": "AI", "apps": ["spark", "ai"]},
        {"type": "folder", "id": "games", "name": "Games", "apps": ["snake", "dodge", "breaker"]},
        {"type": "folder", "id": "system", "name": "System", "apps": ["settings", "store", "terminal"]},
    ]
}


def load_home(path=None):
    """The trays on the desk (folders of apps). Repaired if broken."""
    path = path or paths.HOME_FILE
    try:
        items = read_kept(path)["items"]
        assert isinstance(items, list)
        clean = []
        for it in items:
            if it.get("type") == "folder" and isinstance(it.get("apps"), list):
                clean.append({"type": "folder", "id": str(it.get("id") or f"f{len(clean)}"),
                              "name": str(it.get("name") or "Tray")[:24],
                              "apps": [str(a) for a in it["apps"]]})
            elif it.get("type") == "app" and it.get("id"):
                clean.append({"type": "app", "id": str(it["id"])})
        return {"items": clean}
    except (ValueError, KeyError, AssertionError, AttributeError, TypeError):
        try:
            save_home(DEFAULT_HOME, path)
        except OSError as e:  # a full card
            print("could not save the trays:", e)
        return copy.deepcopy(DEFAULT_HOME)


def save_home(layout, path=None):
    write_kept(path or paths.HOME_FILE, layout)
