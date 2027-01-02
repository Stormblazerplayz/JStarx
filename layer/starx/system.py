"""System information and simple controls (Wi-Fi, sound) for the shell and Settings."""
import glob
import os
import platform
import re
import shutil
import socket
import subprocess
import time

from . import __version__, paths

SYS = os.environ.get("JSTARX_SYSFS", "/sys")


def _read(path, default=""):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return default


def _run(args, timeout=8):
    if not shutil.which(args[0]):
        return None
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=timeout)
        return r
    except (OSError, subprocess.TimeoutExpired):
        return None


def os_release():
    info = {}
    for line in _read("/etc/os-release").splitlines():
        k, _, v = line.partition("=")
        info[k] = v.strip().strip('"')
    return info


CPU_PARTS = {"0xd03": "Cortex-A53", "0xd04": "Cortex-A35", "0xd05": "Cortex-A55", "0xd07": "Cortex-A57",
             "0xd08": "Cortex-A72", "0xd09": "Cortex-A73", "0xd0b": "Cortex-A76", "0xd42": "Cortex-A78AE"}


def cpu_name():
    text = _read("/proc/cpuinfo")
    m = re.search(r"model name\s*:\s*(.+)", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"CPU part\s*:\s*(0x[0-9a-f]+)", text)
    if m:
        return "ARM " + CPU_PARTS.get(m.group(1), m.group(1))
    return platform.processor() or platform.machine()


def model():
    m = _read("/proc/device-tree/model").replace("\x00", "")
    if m:
        return m
    vendor = _read(f"{SYS}/class/dmi/id/sys_vendor")
    product = _read(f"{SYS}/class/dmi/id/product_name")
    return " ".join(x for x in (vendor, product) if x) or "Unknown computer"


def meminfo():
    vals = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        parts = v.split()
        if parts:
            vals[k] = int(parts[0]) * 1024
    total = vals.get("MemTotal", 0)
    avail = vals.get("MemAvailable", 0)
    return {"total": total, "available": avail, "used": max(0, total - avail),
            "swap_total": vals.get("SwapTotal", 0), "swap_used": max(0, vals.get("SwapTotal", 0) - vals.get("SwapFree", 0))}


APP_NAMES = {"firefox": "Firefox", "WebKitWebProces": "JStarx pages", "WebKitNetworkPr": "JStarx pages", "Web Content": "Firefox pages",
             "Isolated Web Co": "Firefox pages", "llama-server": "Spark 1", "labwc": "Windows", "openbox": "Windows", "xcompmgr": "Windows",
             "foot": "Terminal", "xterm": "Terminal", "Xwayland": "The screen", "Xorg": "The screen", "X": "The screen", "Xvfb": "The screen",
             "pipewire": "Sound", "wireplumber": "Sound", "pulseaudio": "Sound", "gimp": "GIMP", "vlc": "VLC", "codium": "VSCodium",
             "thunar": "Files", "starxd": "JStarx system", "starai": "AI Center", "NetworkManager": "Wi-Fi", "systemd": "The system",
             "nix-daemon": "Updates"}


def _app_name(pid):
    comm = _read(f"/proc/{pid}/comm")
    if comm.startswith("python"):
        cmd = _read(f"/proc/{pid}/cmdline").replace("\0", " ")
        if "starx.shell" in cmd:
            return "JStarx desktop"
        if "starx.app" in cmd:
            return "JStarx apps"
        if "starx.starcast" in cmd:
            return "Wireless display"
        if "starxd" in cmd:
            return "JStarx system"
        if "trainer" in cmd or "starai" in cmd:
            return "AI Center"
        return "Python"
    if comm in APP_NAMES:
        return APP_NAMES[comm]
    for key, name in APP_NAMES.items():  # firefox-bin, gimp-2.10, systemd-journal...
        if len(key) > 2 and comm.lower().startswith(key.lower()):
            return name
    return comm or "?"


def memory_details(top=6):
    """RAM, compressed RAM (zram), swap file, and which apps use memory (in RAM and in swap)."""
    m = meminfo()
    vals = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, v = line.partition(":")
        if v.split():
            vals[k] = int(v.split()[0]) * 1024
    zram = {"total": 0, "used": 0, "stored": 0}
    swapfile = {"total": 0, "used": 0}
    for line in _read("/proc/swaps").splitlines()[1:]:
        f = line.split()
        if len(f) < 4:
            continue
        size, used = int(f[2]) * 1024, int(f[3]) * 1024
        target = zram if "zram" in f[0] else swapfile
        target["total"] += size
        target["used"] += used
    mm = _read(f"{SYS}/block/zram0/mm_stat").split()
    if len(mm) >= 3:
        zram["stored"] = int(mm[0])          # app memory kept in zram
        zram["ram_cost"] = int(mm[2])        # real RAM it takes after compression
    apps = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        rss = swap = 0
        for line in _read(f"/proc/{pid}/status").splitlines():
            if line.startswith("VmRSS:"):
                rss = int(line.split()[1]) * 1024
            elif line.startswith("VmSwap:"):
                swap = int(line.split()[1]) * 1024
        if not rss and not swap:
            continue
        name = _app_name(pid)
        a = apps.setdefault(name, {"name": name, "ram": 0, "swap": 0})
        a["ram"] += rss
        a["swap"] += swap
    ranked = sorted(apps.values(), key=lambda a: a["ram"] + a["swap"], reverse=True)[:top]
    return {"ram": {"total": m["total"], "used": m["used"], "available": m["available"], "cache": vals.get("Cached", 0)},
            "zram": zram, "swapfile": swapfile, "usable": m["total"] + swapfile["total"],
            "swap_total": m["swap_total"], "swap_used": m["swap_used"], "apps": ranked}


def disk(path="/"):
    try:
        st = os.statvfs(path)
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        return {"total": total, "free": free, "used": total - free}
    except OSError:
        return {"total": 0, "free": 0, "used": 0}


def home_folders(top=6, seconds=4.0):
    """The biggest folders in the home folder: [{name, bytes}]. Stops counting after a few seconds (slow cards)."""
    end, found = time.monotonic() + seconds, []

    def size(path):
        total, todo = 0, [path]
        while todo and time.monotonic() < end:
            try:
                with os.scandir(todo.pop()) as it:
                    for e in it:
                        try:
                            if e.is_symlink():
                                continue
                            if e.is_dir():
                                todo.append(e.path)
                            else:
                                total += e.stat().st_blocks * 512
                        except OSError:
                            continue
            except OSError:
                continue
        return total

    try:
        names = sorted(os.listdir(paths.HOME))
    except OSError:
        return []
    for name in names:
        full = os.path.join(paths.HOME, name)
        if name.startswith(".") or os.path.islink(full) or not os.path.isdir(full):
            continue
        found.append({"name": name, "bytes": size(full)})
    return sorted((f for f in found if f["bytes"]), key=lambda f: -f["bytes"])[:top]


def zone_countries():
    """{"Europe/Amsterdam": "NL", ...}: every time zone this computer knows, and the country it is in."""
    for base in ("/etc/zoneinfo", "/usr/share/zoneinfo"):
        rows = [line.split("\t") for line in _read(os.path.join(base, "zone.tab")).splitlines() if not line.startswith("#")]
        if rows:
            return {cols[2].strip(): cols[0].strip() for cols in rows if len(cols) > 2 and "/" in cols[2]}
    return {}


def time_zones():
    """{"Europe": ["Amsterdam", ...], ...}: the same zones by part of the world."""
    res = {}
    for zone in zone_countries():
        area, _, city = zone.partition("/")
        res.setdefault(area, []).append(city)
    return {area: sorted(cities) for area, cities in sorted(res.items())}


def time_zone():
    """The time zone in use, like "America/New_York" ("UTC" if nobody chose one)."""
    try:
        real = os.path.realpath("/etc/localtime")
    except OSError:
        real = ""
    name = real.split("/zoneinfo/", 1)[1] if "/zoneinfo/" in real else _read("/etc/timezone")
    return name or "UTC"


def temps():
    """Every heat sensor: [{name, c}]. The power chip of a Jetson always says 100 °C, whatever it really is: left out."""
    out = []
    for zone in sorted(glob.glob(f"{SYS}/class/thermal/thermal_zone*")):
        t, name = _read(os.path.join(zone, "temp")), _read(os.path.join(zone, "type"), os.path.basename(zone))
        if t.lstrip("-").isdigit() and not name.startswith("PMIC"):
            c = int(t) / 1000.0
            if -40 < c < 150:
                out.append({"name": name, "c": round(c, 1)})
    return out


def static_info():
    rel = os_release()
    return {
        "hostname": socket.gethostname(),
        "os": rel.get("PRETTY_NAME", "JStarx OS"),
        "layer": __version__,
        "kernel": platform.release(),
        "arch": platform.machine(),
        "model": model(),
        "cpu": cpu_name(),
        "cores": os.cpu_count() or 1,
        "memory": meminfo()["total"],
        "disk": disk()["total"],
        "board": board(),
    }


def board():
    """Which board to draw: "robot" (the carrier board with motor plugs) or "kit" (NVIDIA's developer kit).

    The image for the robot board keeps its boot files in /boot/jstarx-board; JetPack is used on that board too."""
    forced = os.environ.get("JSTARX_BOARD")
    if forced in ("robot", "kit"):
        return forced
    return "robot" if os.path.isdir("/boot/jstarx-board") or os.path.exists("/etc/nv_tegra_release") else "kit"


USB_KINDS = {"01": "Sound", "08": "USB drive", "0e": "Camera", "e0": "Bluetooth", "02": "Serial port", "0a": "Serial port", "07": "Printer"}


def _usb_kind(path):
    """What a USB device is, from the classes of its interfaces ("" when it does not say)."""
    kinds = []
    for i in sorted(glob.glob(os.path.join(path, os.path.basename(path) + ":*"))):
        cls = _read(os.path.join(i, "bInterfaceClass"))
        if cls == "03":
            kind = {"01": "Keyboard", "02": "Mouse"}.get(_read(os.path.join(i, "bInterfaceProtocol")), "Controller")
        else:
            kind = USB_KINDS.get(cls, "")
        if kind and kind not in kinds:
            kinds.append(kind)
    for first in ("Camera", "USB drive", "Keyboard", "Mouse"):  # a camera with a microphone is a camera
        if first in kinds:
            return first
    return kinds[0] if kinds else ""


def plugged_in(sysfs=None):
    """What is plugged into the board right now: USB things, the network cable, the HDMI screen."""
    sysfs = sysfs or SYS
    usb = []
    for path in sorted(glob.glob(os.path.join(sysfs, "bus/usb/devices/*"))):
        name = os.path.basename(path)
        if ":" in name or name.startswith("usb") or _read(os.path.join(path, "bDeviceClass")) == "09":
            continue  # interfaces, the board's own ports, and hubs (what is in a hub has its own line)
        usb.append({"name": _read(os.path.join(path, "product")) or "USB device", "kind": _usb_kind(path)})
    ethernet = "none"
    for path in glob.glob(os.path.join(sysfs, "class/net/*")):
        if not os.path.exists(os.path.join(path, "device")) or os.path.isdir(os.path.join(path, "wireless")):
            continue  # not a real port, or Wi-Fi
        ethernet = "cable" if _read(os.path.join(path, "carrier")) == "1" else ("empty" if ethernet == "none" else ethernet)
    states = [_read(p) for p in glob.glob(os.path.join(sysfs, "class/drm/card*-HDMI*/status"))]
    return {"usb": usb, "ethernet": ethernet, "hdmi": "connected" in states if states else True}


class CpuMeter:
    """CPU use in percent since the previous call, for the whole chip and for each core (reads /proc/stat)."""

    def __init__(self):
        self.prev = self._sample()
        self.cores = []

    @staticmethod
    def _sample():
        """{"cpu": (total, idle), "cpu0": (total, idle), ...}"""
        out = {}
        for line in _read("/proc/stat").splitlines():
            parts = line.split()
            if not parts or not parts[0].startswith("cpu"):
                break
            nums = [int(x) for x in parts[1:9]]
            if len(nums) >= 4:
                out[parts[0]] = (sum(nums), nums[3] + (nums[4] if len(nums) > 4 else 0))
        return out

    def percent(self):
        cur, prev = self._sample(), self.prev
        self.prev = cur

        def use(name):
            if name not in prev:  # a core that was just switched on
                return 0.0
            dt, di = cur[name][0] - prev[name][0], cur[name][1] - prev[name][1]
            return round(max(0.0, min(100.0, 100.0 * (dt - di) / dt)), 1) if dt > 0 else 0.0

        self.cores = [use(name) for name in cur if name != "cpu"]
        return use("cpu") if "cpu" in cur else 0.0


_cpu = CpuMeter()


def stats():
    t = temps()
    try:
        uptime = float(_read("/proc/uptime", "0").split()[0])
    except (ValueError, IndexError):
        uptime = 0.0
    try:
        load = os.getloadavg()
    except OSError:
        load = (0, 0, 0)
    return {
        "cpu": _cpu.percent(),
        "cores": _cpu.cores,
        "memory": meminfo(),
        "disk": disk(),
        "temps": t,
        "temp": max((x["c"] for x in t), default=None),
        "uptime": uptime,
        "load": [round(x, 2) for x in load],
        "time": time.time(),
    }


# ---------------- networking (NetworkManager) ----------------
def _nm_split(line):
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def _nmcli_wifi(fields, rescan, timeout=8):
    """The networks nmcli knows about. Old versions (JetPack) have no --rescan option."""
    cmd = ["nmcli", "-t", "-f", fields, "device", "wifi", "list"]
    r = _run(cmd + ["--rescan", rescan], timeout=timeout)
    if r is not None and r.returncode == 2:  # 2 = "invalid user input"
        if rescan == "yes":
            _run(["nmcli", "device", "wifi", "rescan"], timeout=timeout)
        r = _run(cmd, timeout=timeout)
    return r


def own_address():
    """This computer's address on the network (None without one). Nothing is sent: connecting a UDP socket only
    asks the kernel which way it would go."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            return None


def net_status():
    r = _run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"])
    devices = []
    if r and r.returncode == 0:
        for line in r.stdout.splitlines():
            p = _nm_split(line)
            if len(p) >= 4 and p[1] in ("wifi", "ethernet"):
                devices.append({"device": p[0], "type": p[1], "state": p[2], "connection": p[3]})
    wifi_on = None
    r2 = _run(["nmcli", "-t", "radio", "wifi"])
    if r2 and r2.returncode == 0:
        wifi_on = r2.stdout.strip() == "enabled"
    signal = None
    ssid = None
    # without "--rescan no" this would make the Wi-Fi card search for networks every time somebody asks
    r3 = _nmcli_wifi("ACTIVE,SSID,SIGNAL", "no") if wifi_on is not False else None
    if r3 and r3.returncode == 0:
        for line in r3.stdout.splitlines():
            p = _nm_split(line)
            if len(p) >= 3 and p[0] == "yes":
                ssid, signal = p[1], int(p[2]) if p[2].isdigit() else None
    if not devices:  # no NetworkManager: fall back to kernel state
        for path in glob.glob(f"{SYS}/class/net/*"):
            name = os.path.basename(path)
            if name == "lo":
                continue
            kind = "wifi" if os.path.isdir(os.path.join(path, "wireless")) else "ethernet"
            state = _read(os.path.join(path, "operstate"))
            devices.append({"device": name, "type": kind, "state": "connected" if state == "up" else state, "connection": ""})
    online = any(d["state"].startswith("connected") for d in devices)
    return {"devices": devices, "wifi_on": wifi_on, "ssid": ssid, "signal": signal, "online": online, "address": own_address()}


def wifi_list(rescan=False):
    """The networks around, the strongest first. When nobody could look for them, this says why (an empty list would mean that
    there are none)."""
    r = _nmcli_wifi("IN-USE,SSID,SIGNAL,SECURITY", "yes" if rescan else "no", timeout=20)
    if r is None:
        raise RuntimeError("The network service does not answer. Wait a moment, then look again")
    if r.returncode != 0:
        why = (r.stderr or r.stdout).strip().splitlines()
        raise RuntimeError("The network service is not running" if r.returncode == 8 else why[-1].replace("Error: ", "").rstrip(".") if why else
                           f"The network service answered with error {r.returncode}")
    nets, seen = [], set()
    for line in r.stdout.splitlines():
        p = _nm_split(line)
        if len(p) >= 4 and p[1] and p[1] not in seen:
            seen.add(p[1])
            nets.append({"active": p[0] == "*", "ssid": p[1], "signal": int(p[2]) if p[2].isdigit() else 0,
                         "secure": bool(p[3] and p[3] != "--")})
    nets.sort(key=lambda n: (not n["active"], -n["signal"]))
    return nets


def wifi_connect(ssid, password=None):
    args = ["nmcli", "device", "wifi", "connect", ssid]
    if password:
        args += ["password", password]
    r = _run(args, timeout=45)
    if r is None:
        return {"ok": False, "message": "NetworkManager is not available"}
    return {"ok": r.returncode == 0, "message": (r.stdout or r.stderr).strip()}


def wifi_radio(on):
    r = _run(["nmcli", "radio", "wifi", "on" if on else "off"])
    return bool(r and r.returncode == 0)


# ---------------- sound (PipeWire + WirePlumber on the SD card image, PulseAudio on JetPack) ----------------
def _pactl_volume():
    r = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
    if not r or r.returncode != 0:
        return None
    m = re.search(r"(\d+)%", r.stdout)
    return int(m.group(1)) if m else None


def _wpctl_volume():
    """{volume, muted} from WirePlumber, or None when it is not the one in charge of the sound."""
    if not shutil.which("wpctl"):
        return None
    r = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if not r or r.returncode != 0:
        return None
    m = re.search(r"Volume:\s*([0-9.]+)", r.stdout)
    return {"volume": round(float(m.group(1)) * 100) if m else 0, "muted": "MUTED" in r.stdout}


def audio_get():
    wp = _wpctl_volume()
    if wp:
        return {"available": True, **wp}
    volume = _pactl_volume() if shutil.which("pactl") else None
    if volume is not None:
        r = _run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"])
        return {"available": True, "volume": volume, "muted": bool(r and "yes" in r.stdout.lower())}
    return {"available": False, "volume": 0, "muted": False}


def audio_set(volume=None, muted=None):
    if _wpctl_volume():
        if volume is not None:
            v = max(0, min(100, int(volume))) / 100.0
            _run(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", f"{v:.2f}"])
        if muted is not None:
            _run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if muted else "0"])
    elif shutil.which("pactl"):
        if volume is not None:
            _run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{max(0, min(100, int(volume)))}%"])
        if muted is not None:
            _run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if muted else "0"])
    return audio_get()


# ---------------- display ----------------
def _xrandr_outputs():
    """Connected screens and their modes, from xrandr (JetPack's X11 session)."""
    r = _run(["xrandr", "--query"])
    if not r or r.returncode != 0:
        return []
    res, cur = [], None
    for line in r.stdout.splitlines():
        if line and not line[0].isspace():  # a screen: "HDMI-0 connected primary 1920x1080+0+0 ..."
            parts = line.split()
            cur = None
            if len(parts) >= 2 and parts[1] == "connected":
                cur = {"name": parts[0], "description": "", "enabled": True, "scale": 1.0, "mode": None, "modes": set()}
                res.append(cur)
        elif cur is not None:  # a mode: "   1920x1080     60.00*+  50.00"
            m = re.match(r"\s+(\d+)x(\d+)\s+(.*)$", line)
            if not m:
                continue
            size = f"{m.group(1)}x{m.group(2)}"
            cur["modes"].add(size)
            for token in m.group(3).split():
                rate = re.match(r"(\d+(?:\.\d+)?)", token)
                if "*" in token and rate:
                    cur["mode"] = f"{size}@{round(float(rate.group(1)))}"
    for o in res:
        o["modes"] = sorted(o["modes"], key=lambda s: -int(s.split("x")[0]) * int(s.split("x")[1]))
    return res


def _xrandr_set(name, mode=None):
    if not mode:
        return False
    r = _run(["xrandr", "--output", name, "--mode", str(mode).split("@")[0]])
    return bool(r and r.returncode == 0)


def _wayland():
    """The Jetson image also has the Wayland tools installed, but its desktop is X11: they only work on Wayland."""
    return bool(os.environ.get("WAYLAND_DISPLAY")) and bool(shutil.which("wlr-randr"))


def outputs():
    if not _wayland():
        return _xrandr_outputs()
    r = _run(["wlr-randr", "--json"])
    if r and r.returncode == 0:
        import json
        try:
            data = json.loads(r.stdout)
            res = []
            for o in data:
                cur = next((m for m in o.get("modes", []) if m.get("current")), None)
                res.append({"name": o.get("name"), "description": o.get("description", ""), "enabled": o.get("enabled", True),
                            "scale": o.get("scale", 1.0),
                            "mode": f"{cur['width']}x{cur['height']}@{round(cur.get('refresh', 60))}" if cur else None,
                            "modes": sorted({f"{m['width']}x{m['height']}" for m in o.get("modes", [])},
                                            key=lambda s: -int(s.split('x')[0]) * int(s.split('x')[1]))})
            return res
        except (ValueError, KeyError, TypeError):
            pass
    return []


def set_output(name, mode=None, scale=None):
    if not _wayland():
        return _xrandr_set(name, mode)
    args = ["wlr-randr", "--output", name]
    if mode:
        args += ["--mode", mode]
    if scale:
        args += ["--scale", str(scale)]
    r = _run(args)
    return bool(r and r.returncode == 0)


def backlight_get():
    for d in glob.glob(f"{SYS}/class/backlight/*"):
        try:
            cur = int(_read(os.path.join(d, "brightness"), "0"))
            mx = int(_read(os.path.join(d, "max_brightness"), "1")) or 1
            return {"available": True, "level": round(cur * 100 / mx)}
        except ValueError:
            continue
    return {"available": False, "level": 100}


def display_can():
    """What can be changed on this desktop: the size of everything, and dimming, need Wayland."""
    return {"scale": _wayland(), "dim": _wayland() and bool(shutil.which("swayidle"))}


def casting_available():
    """Showing the desk on a TV over Wi-Fi. The program for it only gets a picture of a Wayland desktop (the SD card image)."""
    return bool(os.environ.get("WAYLAND_DISPLAY") and shutil.which("gnome-network-displays"))
