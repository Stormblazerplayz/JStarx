"""JStarx layer slots: factory (read-only, from the image), A and B (updates)."""
import compileall
import os
import py_compile
import shutil
import time

from .common import CURRENT, FACTORY, LAYERS, STATE, log, read_json, sha256_file, version_tuple, write_json

STATE_FILE = os.path.join(STATE, "layers.json")
SLOTS = ("a", "b")


def state():
    st = read_json(STATE_FILE)
    st.setdefault("previous", None)
    st.setdefault("pending", False)
    st.setdefault("good", {})
    st.setdefault("history", [])
    return st


def save_state(st):
    write_json(STATE_FILE, st)


def slot_path(name):
    return os.path.realpath(FACTORY) if name == "factory" else os.path.join(LAYERS, name)


def current_slot():
    try:
        target = os.readlink(CURRENT)
    except OSError:
        return None
    base = os.path.basename(target.rstrip("/"))
    return base if base in SLOTS else "factory"


def set_current(name):
    """Point layers/current at a slot. A symlink swap is atomic, so a power cut can't leave it half done."""
    os.makedirs(LAYERS, exist_ok=True)
    target = slot_path(name)
    tmp = CURRENT + ".new"
    try:
        os.unlink(tmp)
    except OSError:
        pass
    os.symlink(target, tmp)
    os.replace(tmp, CURRENT)


def layer_info(path):
    info = read_json(os.path.join(path, "layer.json"))
    return {"version": info.get("version", "0.0.0"), "codename": info.get("codename", ""), "notes": info.get("notes", [])}


def verify(path):
    """Check every file of a layer against its MANIFEST.json. Returns (ok, problems)."""
    manifest = read_json(os.path.join(path, "MANIFEST.json"))
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        return False, [("MANIFEST.json", "missing")]
    problems = []
    for rel, digest in files.items():
        full = os.path.join(path, rel)
        try:
            if not os.path.isfile(full):
                problems.append((rel, "missing"))
            elif sha256_file(full) != digest:
                problems.append((rel, "damaged"))
        except OSError:  # a worn-out spot on the card cannot be read any more
            problems.append((rel, "damaged"))
    return not problems, problems


def ensure_initialized():
    """First boot, or the 'current' link is missing or broken: use the factory layer. That one comes with the system, so
    after an update of the system it is another folder, and the link has to follow. It is also the one to use when it is
    newer than the desk that was downloaded before."""
    os.makedirs(LAYERS, exist_ok=True)
    cur = current_slot()
    if cur in SLOTS:
        here, with_system = (version_tuple(layer_info(slot_path(name))["version"]) for name in (cur, "factory"))
        if (0, 0, 0) < here < with_system:
            log("the desk of the system is newer than the one in slot", cur)
            save_state(dict(state(), previous=None, pending=False))
            cur = "factory"
    if cur in (None, "factory") or not os.path.isdir(os.path.realpath(CURRENT)):
        if os.path.realpath(CURRENT) != slot_path("factory"):
            set_current("factory")
        return "factory"
    return cur


def inactive_slot():
    cur = current_slot()
    return "b" if cur == "a" else "a"


def install_tree(src, slot):
    """Copy a verified layer into a slot (staging dir first, then a quick rename)."""
    dest = slot_path(slot)
    staging = os.path.join(LAYERS, f".staging-{slot}-{int(time.time())}")
    shutil.copytree(src, staging, symlinks=False, ignore=shutil.ignore_patterns("__pycache__"))
    settle(staging)
    if os.path.exists(dest):
        old = dest + ".old"
        shutil.rmtree(old, ignore_errors=True)
        os.replace(dest, old)
        os.replace(staging, dest)
        shutil.rmtree(old, ignore_errors=True)
    else:
        os.replace(staging, dest)
    return dest


def settle(layer):
    """The last steps for a new desk. The folder of a download is closed for everybody else, and the person at the desk would
    get the built-in desk instead, without a word."""
    os.chmod(layer, 0o755)
    make_ready(layer)


def _ready_made(rel):
    return "__pycache__" in rel.split("/")


def make_ready(layer):
    """Ready-made code for Python next to the programs of the desk, and its checksums in the manifest. Every app would make
    this code again at each start, because the person at the desk may not write here. Python compares it with the program, so
    one that is changed later is not missed. Damage inside of it would be: that is what the checksums are for."""
    how = {"invalidation_mode": py_compile.PycInvalidationMode.CHECKED_HASH} if hasattr(py_compile, "PycInvalidationMode") else {}
    path, programs, files = os.path.join(layer, "MANIFEST.json"), os.path.join(layer, "starx"), {}
    shutil.rmtree(os.path.join(programs, "__pycache__"), ignore_errors=True)  # a damaged one must not get a checksum
    try:
        compileall.compile_dir(programs, quiet=2, maxlevels=0, **how)
        for name in os.listdir(os.path.join(programs, "__pycache__")):
            files["starx/__pycache__/" + name] = sha256_file(os.path.join(programs, "__pycache__", name))
    except Exception as e:  # only slower without it
        log("no ready-made code for", layer, repr(e))
    manifest = read_json(path)
    if isinstance(manifest.get("files"), dict):
        files.update((rel, digest) for rel, digest in manifest["files"].items() if not _ready_made(rel))
        write_json(path, dict(manifest, files=files))


def _same(path, digest):
    try:
        return os.path.isfile(path) and sha256_file(path) == digest
    except OSError:
        return False


def repair_files(path, problems):
    """Fix damaged/missing files in a slot by copying good copies from another layer. Ready-made code is made again."""
    fixed, left, again = [], [], False
    manifest = read_json(os.path.join(path, "MANIFEST.json")).get("files", {})
    donors = [slot_path(s) for s in ("a", "b", "factory") if slot_path(s) != os.path.realpath(path)]
    for rel, _kind in problems:
        if rel.startswith("starx/"):
            again = True
        if _ready_made(rel):
            continue
        want = manifest.get(rel)
        done = False
        for donor in donors:
            cand = os.path.join(donor, rel)
            if want and _same(cand, want):
                dest = os.path.join(path, rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copy2(cand, dest)
                fixed.append(f"Restored {rel}")
                done = True
                break
        if not done:
            left.append(rel)
    if again:
        make_ready(path)
        manifest = read_json(os.path.join(path, "MANIFEST.json")).get("files", {})
        for rel, _kind in problems:
            if _ready_made(rel):  # one that is not wanted any more is fine as well
                good = rel not in manifest or _same(os.path.join(path, rel), manifest[rel])
                (fixed if good else left).append(f"Restored {rel}" if good else rel)
    return fixed, left
