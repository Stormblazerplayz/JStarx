"""Whole-system updates for the Jetson board image (Wi-Fi drivers, apps, services and desktop).

GitHub Actions publishes each new build of the board image as a release called board-<number> with:
  system.json            {"system": "/nix/store/...-nixos-system-...", "version": "...", "deps": [...]}
  system-cache.tar.zst   the parts of the system that are not on cache.nixos.org (a small Nix cache)
(The system-<number> releases are for the newer JStarx image and are not used here.)

Installing: fetch the parts from cache.nixos.org, unpack our cache, let Nix copy everything into
place, read the new files back from the card, then tell /sbin/init (os-22/board-init.sh) to start the new system
next time. If its desk does not appear in two starts, the last version that worked comes back (board.py).
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request

from . import board
from .common import REPO, STATE, Busy, fetch, log, merge_status, no_internet, only_one, run, sha256_file, status

UA = {"User-Agent": "JStarx-SystemUpdate/1.0", "Accept": "application/vnd.github+json"}
WORK = os.path.join(STATE, "system-update")
REPAIR = os.path.join(STATE, "system-repair")
NIXOS = "https://cache.nixos.org/"
PROFILE = os.environ.get("JSTARX_SYSTEM_PROFILE", "/nix/var/nix/profiles/system")
CURRENT = os.environ.get("JSTARX_CURRENT_SYSTEM", "/run/current-system")
PREFIX = "board-"


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def releases():
    """The board-* releases of the repo, the newest first."""
    rels = json.loads(_get(f"https://api.github.com/repos/{REPO}/releases?per_page=30"))
    rels = [r for r in rels if str(r.get("tag_name", "")).startswith(PREFIX) and not r.get("draft")]
    return sorted(rels, key=lambda r: (_build_number(r), r.get("published_at") or r.get("created_at") or ""), reverse=True)


def latest_release():
    return (releases() or [None])[0]


def _build_number(rel):
    """board-N: the higher N, the newer the build (builds can finish out of order)."""
    tail = str(rel.get("tag_name", ""))[len(PREFIX):]
    return int(tail) if tail.isdigit() else -1


def _asset(rel, name):
    for a in rel.get("assets", []):
        if a.get("name") == name:
            return a
    return None


def _current_system():
    try:
        return os.path.realpath(CURRENT)
    except OSError:
        return ""


def _alone():
    return only_one("system-update", "a system update is being installed already")


def check():
    with _alone():  # else it would say "ready to download" in the middle of the download
        return _check()


def _check():
    try:
        rel = latest_release()
    except Exception as e:
        return _trouble(e)
    if not rel or not _asset(rel, "system.json"):
        return _publish(state="up-to-date", message="No system updates have been published yet")
    info = json.loads(_get(_asset(rel, "system.json")["browser_download_url"]))
    target = info.get("system", "")
    if not target.startswith("/nix/store/"):
        return _publish(state="error", message="The system update description is damaged")
    if target == _current_system():
        return _publish(state="up-to-date", version=info.get("version"), message="JStarx is up to date")
    if target == board.read("next"):
        return _publish(state="ready", version=info.get("version"), message="The update is installed: restart to finish")
    if target == board.read("bad"):
        return _publish(state="rolled-back", version=info.get("version"),
                        message="The newest version did not work here, so JStarx went back to the one before it")
    size = (_asset(rel, "system-cache.tar.zst") or {}).get("size", 0)
    return _publish(state="available", version=info.get("version"), release=rel.get("tag_name"), size=size,
                    message=f"A system update is ready to download ({size / 1e6:.0f} MB)")


def _publish(**fields):
    merge_status("sysupdate", **fields)
    return fields


def _trouble(e):
    """Say what went wrong. No internet is not a fault: the timer looks again in some hours."""
    if no_internet(e):
        return _publish(state="offline", message="There is no internet right now. JStarx looks again later")
    return _publish(state="error", message=f"GitHub did not answer (error {e.code})" if isinstance(e, urllib.error.HTTPError) else str(e)[:300])


def _run(cmd, step, timeout=6 * 3600, tell=True):
    log("system update:", step)
    if tell:
        _publish(state="installing", message=step)
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"{step} failed: {r.stdout.strip()[-300:]}")
    return r.stdout


def _fetch(rel, folder, tell=None):
    """Download the parts of a release that only JStarx has, and unpack them into a folder that Nix can read."""
    cache = _asset(rel, "system-cache.tar.zst")
    os.makedirs(folder, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < cache.get("size", 0) * 4 + (1 << 30):
        raise RuntimeError(f"not enough free space for the system update ({free / 1e9:.1f} GB free)")
    archive = folder + ".tar.zst"
    fetch(cache["browser_download_url"], archive, cache.get("size", 0), tell, UA["User-Agent"])
    if str(cache.get("digest") or "").startswith("sha256:") and sha256_file(archive) != cache["digest"][7:]:
        raise RuntimeError("the update was damaged on its way, try again")
    _run(["tar", "-I", "zstd", "-xf", archive, "-C", folder], "Unpacking the update", tell=tell is not None)
    os.remove(archive)


def _fetch_from_nixos(part, folder):
    """Download one part of the system from cache.nixos.org into that folder. False when it does not have this part."""
    name = os.path.basename(part)[:32] + ".narinfo"
    try:
        info = _get(NIXOS + name).decode()
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return False
        raise
    url = re.search(r"^URL: (nar/[\w.-]+)$", info, re.M).group(1)
    os.makedirs(os.path.join(folder, "nar"), exist_ok=True)
    fetch(NIXOS + url, os.path.join(folder, url), agent=UA["User-Agent"])
    with open(os.path.join(folder, name), "w") as f:
        f.write(info)
    return True


def _own_release():
    """The release that brought the running system, or else the newest one (most parts stay the same)."""
    here, newest = _current_system(), None
    for rel in releases()[:10]:
        if _asset(rel, "system.json") and _asset(rel, "system-cache.tar.zst"):
            newest = newest or rel
            if json.loads(_get(_asset(rel, "system.json")["browser_download_url"])).get("system") == here:
                return rel
    return newest


@contextlib.contextmanager
def fresh_parts(parts):
    """For repairs: fresh copies of these parts of the running system, in a folder that Nix can read. Nix throws the damaged
    part away before it reads the new one. That is why everything is on the card first: a lost connection leaves no hole."""
    with _alone():
        shutil.rmtree(REPAIR, ignore_errors=True)
        folder = os.path.join(REPAIR, "cache")
        os.makedirs(folder)
        try:
            with open(os.path.join(folder, "nix-cache-info"), "w") as f:
                f.write("StoreDir: /nix/store\n")
            ours = [part for part in parts if not _fetch_from_nixos(part, folder)]
            if ours:  # only JStarx has them
                rel = _own_release()
                if rel:
                    _fetch(rel, folder)
            yield folder
        finally:
            shutil.rmtree(REPAIR, ignore_errors=True)


def apply():
    """Install the newest system: the running one stays until the next start."""
    with _alone():
        return _apply()


def start():
    """The same in the background, for the button. When it is happening already, that is said at once."""
    alone = _alone()
    alone.__enter__()

    def work():
        try:
            _apply()
        except Exception as e:
            log("system update failed:", e)
            _trouble(e)
        finally:
            alone.__exit__(None, None, None)
    threading.Thread(target=work, daemon=True).start()


def _apply():
    from . import repair
    if not board.is_board():
        raise RuntimeError("this card was not flashed with a board image that can update itself")
    rel = latest_release()
    if not rel:
        raise RuntimeError("no system update has been published")
    info = json.loads(_get(_asset(rel, "system.json")["browser_download_url"]))
    target = info["system"]
    if not target.startswith("/nix/store/") or "/" in target[len("/nix/store/"):]:
        raise RuntimeError("the system update description is damaged")
    cache = _asset(rel, "system-cache.tar.zst")
    if not cache:
        raise RuntimeError("the system update has no files")
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    # make room: drop old system versions (the running one, the last good one and recent ones stay)
    try:
        _run(["nix-env", "-p", PROFILE, "--delete-generations", "+3"], "Removing old versions")
        _run(["nix-store", "--gc"], "Freeing space")
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        log("system update: cleanup skipped:", e)
    try:
        # 1. download our part of the system (with progress)
        cache_dir = os.path.join(WORK, "cache")
        size = cache.get("size", 0)

        def tell(got, waiting):
            _publish(state="downloading", progress=round(100 * got / size) if size else None,
                     message="The internet is gone. It goes on when it is back" if waiting else "Downloading the system update")
        _fetch(rel, cache_dir, tell)
        # 2. everything else comes from cache.nixos.org; ours from the unpacked cache
        _run(["nix-store", "--realise", target,
              "--option", "extra-substituters", f"file://{cache_dir}",
              "--option", "require-sigs", "false",   # our cache is checked by its download from this repo
              "--option", "builders", ""],          # never try to build anything on the Jetson
             "Installing the new system")
        # 3. read the new parts once more from the card, before anything starts from them
        parts = _run(["nix-store", "--query", "--requisites", target], "Checking the new files").split()
        here = run(["nix-store", "--query", "--requisites", _current_system()], timeout=900)
        here = set(here.stdout.split()) if here is not None and here.returncode == 0 else ()
        repair.read_back([part for part in parts if part.startswith("/nix/store/") and part not in here], cache_dir)
        # 4. start it next time (/sbin/init goes back to the last good version if it fails twice)
        _run(["nix-env", "-p", PROFILE, "--set", target], "Adding the new system")
        board.start_next(target)
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
    done = {"state": "ready", "version": info.get("version"), "message": "System update installed: restart to finish"}
    status("sysupdate", **done)
    return done


def auto():
    try:
        res = check()
        return apply() if res.get("state") == "available" else res
    except Busy:
        return {"state": "installing"}  # somebody pressed the button before the timer came
    except Exception as e:
        log("system update failed:", e)
        return _trouble(e)
