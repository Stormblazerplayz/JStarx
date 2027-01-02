"""JStarx auto-repair.

quick   every boot: verify the active layer against its manifest and restore damaged or
        missing files from another slot or the factory copy; restart failed services
deep    quick + read every system file in /nix/store and download damaged ones again: from cache.nixos.org, and
        the ones that only JStarx has from its release on GitHub
mend    the same for the desk alone; the update timer calls it when no copy on the card can replace a damaged file
factory go back to the layer that came on the SD card
shell_failed  called when the desk stopped 3 times in a row: undo a recent update, else factory
"""
import os
import re
import time

from . import board, boot, layers, updater
from .common import BOOT_DIR, log, read_json, run, status, uptime, write_json

REPORT = os.path.join(os.path.dirname(layers.STATE_FILE), "repair-report.json")
STORE = "/nix/store/"
STORE_PATH = re.compile(r"""['"](/nix/store/[0-9a-z]{32}-[^/'"]+)""")
LINKS = STORE + ".links/"  # Nix's second names of files: parts with the same file share it
BAD_LINK = re.compile(r"link '[^']*/\.links/([0-9a-z]+)' was modified")
TO_THE_END = "not all store errors were fixed"  # Nix's last words when it has read everything and something is damaged
MEMORY = "/proc/sys/vm/drop_caches"
SYSTEM = "/nix/var/nix/profiles/system"  # the newest version of the system; the ones before are system-1-link, system-2-link …
CRITICAL_UNITS = ("starxd.service", "starai.service", "NetworkManager.service", "greetd.service")


def _report(state, fixed, problems, mode):
    data = {"state": state, "fixed": fixed, "problems": problems, "mode": mode, "time": time.time(), "uptime": uptime(),
            "boot": read_json(os.path.join(BOOT_DIR, "status.json")),
            "undone": board.read("bad")}  # a new version that did not work here and was taken back ("" if none)
    write_json(REPORT, data)
    status("repair", **data)
    return data


def _count(n):
    return "1 file" if n == 1 else f"{n} files"


def check_layer(fixed, problems):
    cur = layers.ensure_initialized()
    path = layers.slot_path(cur)
    ok, issues = layers.verify(path)
    if cur != "factory" and os.stat(path).st_mode & 0o005 != 0o005:  # a desk that an older version downloaded
        layers.settle(path)
    if ok:
        return
    restored, left = [], issues
    if os.access(path, os.W_OK):  # the desk of an image lies in the protected store; on JetPack it is a plain folder
        restored, left = layers.repair_files(path, issues)
    fixed.extend(restored)
    if left and cur == "factory":
        if not any("the desk" in text for text in problems):  # the deep check has said it already
            problems.append(_count(len(left)) + " of JStarx " + ("is" if len(left) == 1 else "are") + " damaged")
    elif left:
        st = layers.state()
        target = st.get("previous") or "factory"
        if target != "factory" and not layers.verify(layers.slot_path(target))[0]:
            target = "factory"
        layers.set_current(target)
        st["pending"] = False
        layers.save_state(st)
        fixed.append(f"Slot {cur.upper()} was too damaged ({len(left)} file(s)), switched to {target}")


def check_units(fixed, problems):
    r = run(["systemctl", "--failed", "--plain", "--no-legend", "--no-pager"], timeout=20)
    if not r:
        return
    for line in r.stdout.splitlines():
        unit = line.split()[0] if line.split() else ""
        if unit.startswith("●"):
            unit = line.split()[1]
        if unit in CRITICAL_UNITS:
            r2 = run(["systemctl", "restart", unit], timeout=60)
            if r2 and r2.returncode == 0:
                fixed.append(f"Restarted {unit}")
            else:
                problems.append(f"{unit} keeps failing")


def quick(mode="quick", fixed=(), problems=()):
    fixed, problems = list(fixed), list(problems)
    try:
        check_layer(fixed, problems)
    except Exception as e:  # never let repair itself crash the boot
        problems.append(f"layer check error: {e}")
    try:
        check_units(fixed, problems)
    except Exception as e:
        problems.append(f"service check error: {e}")
    log("repair", mode, "fixed:", fixed, "problems:", problems)
    return _report("problems" if problems else "healthy", fixed, problems, mode)


def damaged_parts(text):
    """The parts of the system that "nix-store --verify --check-contents" complains about: changed, gone or unreadable."""
    found = []
    for line in text.splitlines():
        if "was modified" in line or "disappeared, but" in line or line.startswith("error:"):
            part = STORE_PATH.search(line)
            if part and part.group(1) not in found:
                found.append(part.group(1))
    return found


def read_system():
    """Let Nix read every file of the system. Returns the lines with complaints and whether it got to the end, or None.

    Nix does not say which file a worn-out card cannot read any more. With -v it names everything before it reads it, so the
    name is in the line before."""
    def read():
        return run(["nix-store", "--verify", "--check-contents", "-v"], timeout=6 * 3600)
    r = read()
    if r is not None and r.returncode != 0 and "checking store hashes" not in r.stderr and forget_links(unreadable_links()):
        r = read()
    if r is None:
        return None
    lines, part = [], ""
    for line in r.stderr.splitlines():
        if "checking contents of" in line:
            part = (STORE_PATH.search(line) or [None, ""])[1]
        elif part and line.startswith("error:") and not STORE_PATH.search(line):
            lines.append(f"{line} ('{part}')")
        elif line.strip() and not line.startswith(("reading the Nix store", "checking ")):
            lines.append(line)
    forget_links(BAD_LINK.findall(r.stderr))
    return lines, r.returncode == 0 or any(TO_THE_END in line for line in lines)


def unreadable_links():
    try:
        names = os.listdir(LINKS)
    except OSError:
        return []
    bad = []
    for name in names:
        if os.path.islink(LINKS + name):
            continue  # where it points does not matter here
        try:
            with open(LINKS + name, "rb") as f:
                while f.read(1 << 20):
                    pass
        except FileNotFoundError:
            pass  # cleaned up meanwhile
        except OSError:
            bad.append(name)
    return bad


def forget_links(names):
    """Take these second names away. Nothing is lost, the part itself still has the file. But one that cannot be read ends
    Nix's check before it looks at the parts and keeps a repair from working, and through a damaged one the next version of
    the system would get the same damaged file."""
    if names:
        log("repair: second names of damaged files:", *names)
        # The store is write-protected. Like Nix itself: only this one program sees it without the protection, for a moment.
        r = run(["unshare", "--mount", "sh", "-c", 'mount -o remount,rw,bind "$0" 2>/dev/null; cd "$0/.links" && rm -f -- "$@"',
                 STORE.rstrip("/"), *names], timeout=300)
        if r is None or r.returncode != 0:
            log("repair: they could not be taken away:", r.stderr.strip()[-300:] if r else "")
    return bool(names)


def replace(part, where, folder):
    """Put a fresh copy of a part in its place. It does not share its files with other parts: those can be damaged too, and
    one that cannot be read would end the repair."""
    return run(["nix-store", "--repair-path", part, "--option", where, "file://" + folder, "--option", "require-sigs", "false",
                "--option", "auto-optimise-store", "false", "--option", "max-jobs", "0", "--option", "builders", ""], timeout=3600)


def not_kept(parts):
    """The ones of these parts that the card gives back in another way than they were written."""
    os.sync()
    try:
        with open(MEMORY, "w") as f:
            f.write("1")  # files that are still in memory say nothing about the card
    except OSError as e:
        log("repair: reading from memory, not from the card:", e)

    def good(some):
        r = run(["nix-store", "--verify-path", *some], timeout=6 * 3600)
        return r is not None and r.returncode == 0
    return [] if good(parts) else [part for part in parts if not good([part])]


def read_back(parts, folder):
    """For updates: read the new parts once more, before anything starts from them. A worn-out card takes files without a
    word and loses them. And parts with the same file share it, for which Nix compares only the sizes: a damaged file of the
    version before can take the place of a good new one. folder: where the update's own parts are."""
    bad = not_kept(parts) if parts else []
    if not bad:
        return
    log("repair: the card did not keep these new parts:", *bad)
    for part in bad:
        replace(part, "extra-substituters", folder)
    if not_kept(bad):
        raise RuntimeError("The card did not keep the new files the way they are. It may be worn out. Nothing was changed")


def in_use(part):
    """False for a part that only older versions of the system have, or nothing at all. An update throws those away some day,
    they never start by themselves, and GitHub has no copy of them any more. So nobody has to hear of it."""
    r = run(["nix-store", "--query", "--roots", part], timeout=900)
    if r is None or r.returncode != 0:
        return True
    starts = {os.path.realpath(link) for link in (SYSTEM, "/run/current-system", "/run/booted-system")}
    starts |= {board.read("next"), board.read("good")}  # what the board starts, or goes back to
    starts.add(os.path.realpath(f"{SYSTEM}-{boot.info()['known_good']}-link"))  # the same on the other image
    for line in r.stdout.splitlines():
        link, _, system = line.partition(" -> ")
        if not re.match(re.escape(SYSTEM) + r"-\d+-link$", link) or system in starts:
            return True
    return False


def fetch_again(parts, fixed, problems):
    """Replace damaged parts of the system with fresh ones."""
    from . import sysupdate

    def names(some):
        short = [part[len(STORE) + 33:].replace("jstarx-layer", "the desk") for part in some]
        return ", ".join(short[:3]) + (" and more" if len(short) > 3 else "")

    left = []
    try:
        with sysupdate.fresh_parts(parts) as folder:
            for part in parts:  # one by one: a part that nobody has must not stop the others
                r = replace(part, "substituters", folder)
                if r is not None and r.returncode == 0:
                    fixed.append(f"Got a new copy of {names([part])}. It is used from the next start")
                else:
                    left.append(part)
                    log("repair: no new copy of", part, (r.stderr.strip().splitlines() or [""])[-1][:300] if r else "")
    except Exception as e:
        log("repair: the download failed:", e)
        problems.append(f"Damaged: {names(parts)}. A new copy could not be downloaded. Is the internet there?")
        return
    if left:
        problems.append(f"Damaged: {names(left)}. GitHub has no copy of this version any more. The next update brings a new one")


def check_system(fixed, problems):
    got = read_system()
    if got is None:
        problems.append("Could not run the system file check")
        return
    lines, finished = got
    damaged = damaged_parts("\n".join(lines))
    parts = [part for part in damaged if in_use(part)]
    log("repair: damaged:", *parts, "- and in older versions only:", *(part for part in damaged if part not in parts))
    if parts:
        fetch_again(parts, fixed, problems)
    unclear = [line for line in lines if line.startswith("error:") and not STORE_PATH.search(line)]
    if unclear or not finished:
        log("repair: the check did not go well:", *lines[-5:])
        problems.append("The system file check could not read everything: " + (unclear or ["it was stopped"])[-1][:150])


def deep():
    fixed, problems = [], []
    try:
        check_system(fixed, problems)
    except Exception as e:
        problems.append(f"system check error: {e}")
    return quick("deep", fixed, problems)


def mend():
    """Called when the internet is there. Returns None when the desk's own files are all right."""
    factory_copy = os.path.realpath(layers.FACTORY)
    if not factory_copy.startswith(STORE) or layers.verify(factory_copy)[0]:
        return None
    fixed, problems = [], []
    fetch_again(["/".join(factory_copy.split("/")[:4])], fixed, problems)
    return quick("quick", fixed, [] if fixed else problems)


def factory():
    layers.set_current("factory")
    st = layers.state()
    st["pending"] = False
    layers.save_state(st)
    fixed, problems = ["Reset the desktop and apps to the factory version"], []
    check_layer(fixed, problems)
    return _report("problems" if problems else "healthy", fixed, problems, "factory")


def shell_failed():
    """The desk stopped several times in a row."""
    if board.undo():  # JStarx is a part of the system here, so the whole system goes back: that takes a restart
        run(["systemctl", "--no-block", "reboot"], timeout=30)
        return _report("healthy", ["Went back to the version before, because the newest one kept stopping"], [], "shell")
    st = layers.state()
    if st.get("pending") or (layers.current_slot() not in (None, "factory")):
        reason = "the new version kept crashing" if st.get("pending") else "the desktop kept crashing"
        updater.rollback(reason=reason) if st.get("pending") else factory()
        return _report("healthy", [f"Undid the last change because {reason}"], [], "shell")
    return _report("problems", [], ["The desktop keeps crashing even on the factory version"], "shell")
