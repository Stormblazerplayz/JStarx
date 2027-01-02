"""Shared helpers for the JStarx system services (run as root)."""
import contextlib
import errno
import fcntl
import hashlib
import http.client
import json
import os
import ssl
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

STATE = os.environ.get("JSTARX_STATE", "/var/lib/jstarx")
RUN = os.environ.get("JSTARX_RUN", "/run/jstarx")
LAYERS = os.path.join(STATE, "layers")
CURRENT = os.path.join(LAYERS, "current")
FACTORY = os.environ.get("JSTARX_FACTORY_LAYER", "/etc/jstarx/factory-layer")
REPO = os.environ.get("JSTARX_REPO", "Stormblazerplayz/JStarx")
BOOT_DIR = os.environ.get("JSTARX_BOOT", "/boot/jstarx")
NIX_DIR = os.environ.get("JSTARX_NIX_DIR", "/nix/var/nix")
NV_RELEASE = os.environ.get("JSTARX_NV_RELEASE", "/etc/nv_tegra_release")


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if default is None else default


def write_json(path, data, mode=0o644):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(tmp, mode)
    os.replace(tmp, path)


def uptime():
    """Seconds since the start. A Jetson has no battery for its clock: the time of day jumps once it finds the internet."""
    return time.clock_gettime(getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC))


def status(name, **fields):
    """Publish a status file in /run/jstarx (the shell watches these, no polling)."""
    data = dict(fields)
    data.setdefault("time", time.time())
    write_json(os.path.join(RUN, f"{name}.json"), data)
    return data


def merge_status(name, **fields):
    data = read_json(os.path.join(RUN, f"{name}.json"))
    data.update(fields)
    data["time"] = time.time()
    write_json(os.path.join(RUN, f"{name}.json"), data)
    return data


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def run(args, timeout=120, check=False):
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        if check:
            raise RuntimeError(f"{args[0]} failed: {e}")
        return None
    if check and r.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r


class Busy(RuntimeError):
    """Somebody else is doing that already."""


@contextlib.contextmanager
def only_one(name, busy):
    """One at a time, also when two programs want to: the timer for updates is another one than the helper behind the buttons
    in Settings. busy: what to say to the second."""
    os.makedirs(STATE, exist_ok=True)
    fd = os.open(os.path.join(STATE, f".{name}.lock"), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Busy(busy)
        yield
    finally:
        os.close(fd)  # lets go of it, and so does a program that is ended


def no_internet(e):
    """Was it only a missing connection? Then nothing is broken, and it is tried again later."""
    answered = isinstance(e, urllib.error.HTTPError) or isinstance(getattr(e, "reason", e), ssl.SSLError)
    return isinstance(e, (OSError, http.client.HTTPException)) and not answered and getattr(e, "errno", None) != errno.ENOSPC


def fetch(url, path, size=0, tell=None, agent="JStarx/3.0", tries=40, pause=15):
    """Download one file. A break in the internet costs nothing: it goes on where it stopped, for ten minutes, and when it
    is started again with the same path. tell(bytes so far, True while it waits for the internet)."""
    tell = tell or (lambda *a: None)
    while True:
        have = os.path.getsize(path) if os.path.exists(path) else 0
        if size and have > size:
            os.remove(path)
            have = 0
        if size and have == size:
            return
        try:
            head = {"User-Agent": agent}
            if have and size:
                head["Range"] = f"bytes={have}-"
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=60) as r:
                if r.getcode() != 206:
                    have = 0  # the server starts from the beginning
                want = size or int(r.headers.get("Content-Length") or 0)
                with open(path, "ab" if have else "wb") as out:
                    last = 0
                    while True:
                        chunk = r.read(1 << 20)
                        if not chunk:
                            break
                        out.write(chunk)
                        have += len(chunk)
                        if time.time() - last > 1:
                            last = time.time()
                            tell(have, False)
            if not want or have == want:
                return
            raise ConnectionError("the download did not finish, try again")
        except (OSError, http.client.HTTPException) as e:
            tries -= 1
            if tries <= 0 or not (no_internet(e) or isinstance(e, urllib.error.HTTPError) and e.code >= 500):
                raise
            tell(have, True)
            time.sleep(pause)


def log(*parts):
    print("[jstarx]", *parts, flush=True)


def platform():
    """Where JStarx runs: "nixos" (the JStarx SD card image), "jetpack" (NVIDIA JetPack on Ubuntu,
    the original Jetson Nano) or "other" (any other computer). JSTARX_PLATFORM overrides the check."""
    forced = os.environ.get("JSTARX_PLATFORM")
    if forced:
        return forced
    if os.path.isdir(NIX_DIR):
        return "nixos"
    if os.path.exists(NV_RELEASE):
        return "jetpack"
    return "other"


def version_tuple(v):
    out = []
    for p in str(v).split("."):
        num = "".join(ch for ch in p if ch.isdigit())
        out.append(int(num) if num else 0)
    while len(out) < 3:
        out.append(0)
    return tuple(out[:3])
