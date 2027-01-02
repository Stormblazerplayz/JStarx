"""Star Store: its catalog, and installing official JStarx web apps and Nix apps (per user, no root)."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request

from . import apps, paths, system
from .apps import NIX_APPS_FILE, version
from .settings import atomic_write_json

ONLINE_CATALOG = os.path.join(paths.DATA, "catalog.json")  # the newest one seen on GitHub
NIX = ["nix", "--extra-experimental-features", "nix-command flakes"]


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _fetch(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read()


def _read_json(path):
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- the catalog
def bundled():
    """The catalog that came with this layer, and the folder its apps are in."""
    base = os.path.join(paths.LAYER, "store")
    return _read_json(os.path.join(base, "catalog.json")) or {"apps": []}, base


def newest():
    """The bundled catalog, or one from GitHub that belongs to a newer JStarx. Never an older one."""
    here, online = bundled()[0], _read_json(ONLINE_CATALOG)
    return online if online.get("apps") and version(online.get("version", "0")) > version(here.get("version", "0")) else here


def refresh(repo, branch):
    """Look on GitHub for a newer catalog. True when GitHub answered."""
    try:
        data = json.loads(_fetch(f"https://raw.githubusercontent.com/{repo}/{branch}/layer/store/catalog.json", 12).decode())
    except (OSError, ValueError):
        return False
    if isinstance(data, dict) and isinstance(data.get("apps"), list):
        atomic_write_json(ONLINE_CATALOG, data)
    return True


def lacks(entry):
    """What is missing here to install this app, "" when nothing is:
    "newer"   a JStarx app that needs a newer JStarx,
    "image"   a program from the NixOS collection, and this is not the JStarx card image,
    "system"  only the collection of a newer NixOS has one that works on a Jetson,
    "other"   it is made for an older NixOS: here the store has something better in its place."""
    if entry.get("type") != "nix":
        return "" if version(entry.get("needs", "0")) <= version(bundled()[0].get("version", "0")) else "newer"
    if not shutil.which("nix"):
        return "image"
    have = version(system.os_release().get("VERSION_ID", "0"))
    return "system" if have < version(entry.get("from", "0")) else "other" if have > version(entry.get("until", "99")) else ""


def works_here(entry):
    return not lacks(entry)


def catalog():
    """What the store shows: every app with its picture, and whether it is here, can be here, or has a newer version."""
    data, here = newest(), {a["id"]: a for a in apps.all_apps() if not a.get("builtin")}
    for a in data.get("apps", []):
        mine = here.get(a["id"])
        a["lacks"] = lacks(a)
        fits = not a["lacks"]
        a["installed"], a["works"] = bool(mine), bool(mine) or fits
        a["update"] = bool(mine) and fits and a.get("type") == "web" and version(a.get("version", "0")) > version(mine.get("version", "0"))
        a["icon_url"] = apps.icon_url(a.get("icon", "box"))
    return data


def entry(app_id):
    found = next((a for a in newest().get("apps", []) if a["id"] == app_id), None)
    if not found:
        raise ValueError("the store does not have that app")
    return found


# ---------------------------------------------------------------- installing
def check_id(app_id):
    """The name of an app is a folder name too: nothing like ".." gets through."""
    if not re.match(r"[a-z0-9][a-z0-9_-]*$", str(app_id)):
        raise ValueError("that is not the name of an app")
    return app_id


def _own_copy(base, app_id, rel, digest):
    """A file of an app, from the copy that came with this JStarx (if it is the same version)."""
    try:
        with open(os.path.join(base, "apps", app_id, rel), "rb") as f:
            data = f.read()
    except OSError:
        return None
    return data if _sha256(data) == digest else None


def install_web(entry, bundled_base, branch, repo, progress):
    """Put every file of a web app into place, after checking its SHA-256. What came with JStarx needs no internet."""
    app_id, files = check_id(entry["id"]), entry.get("files", {})
    if not files:
        raise ValueError("catalog entry has no files")
    if not works_here(entry):
        raise RuntimeError(f"{entry['name']} needs a newer JStarx")
    for name in os.listdir(paths.USER_APPS):
        if name.startswith(f".{app_id}-"):  # left from an installation that was cut short
            shutil.rmtree(os.path.join(paths.USER_APPS, name), ignore_errors=True)
    staging = tempfile.mkdtemp(prefix=f".{app_id}-", dir=paths.USER_APPS)
    try:
        for i, (rel, digest) in enumerate(sorted(files.items())):
            if rel.startswith("/") or ".." in rel.split("/"):
                raise ValueError(f"unsafe file name {rel}")
            data = _own_copy(bundled_base, app_id, rel, digest)
            if data is None:
                progress(f"Downloading {rel}", round(100 * i / len(files)))
                try:
                    data = _fetch(f"https://raw.githubusercontent.com/{repo}/{branch}/layer/store/apps/{app_id}/{rel}")
                except OSError:
                    raise RuntimeError(f"could not download {rel}. Is the internet working?")
            if _sha256(data) != digest:
                raise RuntimeError(f"{rel} failed its safety check (checksum mismatch)")
            dest = os.path.join(staging, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
        final = os.path.join(paths.USER_APPS, app_id)
        if os.path.exists(final):
            shutil.rmtree(final)
        os.replace(staging, final)
        progress("Installed", 100)
        return {"ok": True, "id": app_id}
    finally:
        if os.path.exists(staging):
            shutil.rmtree(staging, ignore_errors=True)


def _nix_records():
    try:
        with open(NIX_APPS_FILE) as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _profile_elements():
    """What the user's Nix profile holds: [{attrPath, storePaths}]. Nix 2.8 writes a list, newer ones a dictionary."""
    found = _read_json(os.path.join(paths.HOME, ".nix-profile", "manifest.json")).get("elements", [])
    return [e for e in (found.values() if isinstance(found, dict) else found) if isinstance(e, dict)]


def _step(line, count):
    """One line of Nix output in plain words (or None)."""
    m = re.search(r"copying path '[^']*/[a-z0-9]{32}-([^']+)'", line)
    if m:
        return f"Downloading {m.group(1)[:50]} ({count} so far)"
    return "Putting it together" if line.startswith("building ") else None


def install_nix(entry, progress):
    """Install a package from the same nixpkgs the system was built from (binary cache, no compiling)."""
    if not shutil.which("nix"):
        raise RuntimeError("this app needs the JStarx SD card image (Nix is not on this system)")
    if not works_here(entry):
        raise RuntimeError(f"there is no {entry['name']} for the system of this computer")
    attr = entry["nix"]
    env = dict(os.environ, NIXPKGS_ALLOW_UNFREE="1" if entry.get("unfree") else "0")
    cmd = NIX + ["profile", "install", "--impure"]
    if entry.get("nix_expr"):  # e.g. a Python with AI libraries
        cmd += ["--expr", entry["nix_expr"]]
    else:
        cmd += [f"nixpkgs#{attr}"]
    progress("Looking for its parts", None)
    before = {p for e in _profile_elements() for p in e.get("storePaths", [])}
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env)
    last, count = "", 0
    for line in proc.stdout:
        line = line.strip()
        if line:
            last = line
            count += "copying path" in line
            step = _step(line, count)
            if step:
                progress(step, None)
    if proc.wait() != 0:
        if re.search(r"resolve host|unable to download|timed out|Connection", last):
            raise RuntimeError("could not download it. Is the internet working?")
        raise RuntimeError(f"could not install {entry['name']}: {last[-200:]}")
    parts = sorted({p for e in _profile_elements() for p in e.get("storePaths", [])} - before)
    recs = [r for r in _nix_records() if r.get("id") != entry["id"]]
    recs.append({"id": entry["id"], "name": entry["name"], "exec": entry["exec"], "app_id": entry.get("app_id", entry["id"]),
                 "icon": entry.get("icon", "box"), "category": entry.get("category", "Apps"),
                 "description": entry.get("description", ""), "nix": attr, "paths": parts})
    atomic_write_json(NIX_APPS_FILE, recs)
    progress("Installed", 100)
    return {"ok": True, "id": entry["id"]}


def remove_nix(rec):
    """Take a package out of the user's profile. Only its store path is a name that every version of Nix understands."""
    parts = rec.get("paths") or [p for e in _profile_elements() if str(e.get("attrPath", "")).endswith("." + str(rec.get("nix")))
                                 for p in e.get("storePaths", [])]
    for args in ([["remove"] + parts] if parts else []) + [["wipe-history"]]:  # the history would keep it on the card
        subprocess.run(NIX + ["profile"] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)


def install(entry, bundled_base, branch, repo, progress):
    if entry.get("type") == "nix":
        return install_nix(entry, progress)
    return install_web(entry, bundled_base, branch, repo, progress)


def uninstall(app_id):
    path = os.path.join(paths.USER_APPS, check_id(app_id))
    if os.path.isdir(path):
        shutil.rmtree(path)
        return {"ok": True}
    recs = _nix_records()
    rec = next((r for r in recs if r.get("id") == app_id), None)
    if rec:
        if shutil.which("nix"):
            remove_nix(rec)
        atomic_write_json(NIX_APPS_FILE, [r for r in recs if r.get("id") != app_id])
        return {"ok": True, "clean": True}  # its files leave the card with the next clean up
    raise ValueError("that app is not installed")
