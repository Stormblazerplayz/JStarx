"""The desk and its apps: what the Python behind the pages decides (settings, apps, store, timer, look, system).

Run: python3 -m pytest -q tests
"""
import base64
import json
import os
import re
import time
from unittest import mock

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYER = os.path.join(ROOT, "layer")


def put(path, text):
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    with open(str(path), "w", encoding="utf-8") as f:
        f.write(text if isinstance(text, str) else json.dumps(text))


class Ran:
    """What subprocess.run gives back."""

    def __init__(self, stdout="", returncode=0):
        self.stdout, self.stderr, self.returncode = stdout, "", returncode


# ---------------------------------------------------------------- settings
def test_settings_of_version_2_move_to_the_new_look_without_a_word(starx):
    paths = starx("paths")
    put(paths.SETTINGS_FILE, {"user": {"name": "Storm"}, "appearance": {"wallpaper": "nebula", "accent": "#a855f7", "glass": "full", "bounce": 0.3},
                              "dock": {"size": 60, "pinned": ["firefox"]}, "welcome_done": True})
    s = starx("settings").Settings()
    assert s.get("appearance.mat") == "mat" and s.get("appearance.paper") == "white" and s.get("appearance.marker") == "yellow"
    assert s.get("appearance.bounce") == 0.3 and s.get("dock.size") == 60 and s.get("dock.pinned") == ["firefox"] and s.get("welcome_done")
    assert s.fixes == []  # nothing was broken, so the Repair page has nothing to tell


@pytest.mark.parametrize("path, value", [("appearance.mat", "nebula"), ("appearance.paper", "black"), ("appearance.marker", "purple"),
                                         ("appearance.text_size", 3), ("dock.size", 200), ("island.dnd", "yes"), ("dock.pinned", "firefox")])
def test_a_choice_that_does_not_exist_is_refused(starx, path, value):
    s = starx("settings").Settings()
    before = s.get()
    with pytest.raises(ValueError):
        s.set(path, value)
    assert s.get() == before


def test_the_rail_of_an_old_desk_gets_its_new_tool_unless_somebody_chose_the_tools(starx):
    settings, paths = starx("settings"), starx("paths")
    all_tools = settings.DEFAULTS["dock"]["pinned"]
    old, mine = ["firefox", "spark", "claude", "store", "settings"], ["claude", "snake"]
    for look, pinned, want in (({"wallpaper": "nebula"}, old, all_tools), ({"wallpaper": "nebula"}, mine, mine), ({"mat": "slate"}, old, old),
                               ("broken", old, old), ({"wallpaper": "nebula"}, "broken", all_tools)):
        put(paths.SETTINGS_FILE, {"appearance": look, "dock": {"pinned": pinned}})
        assert settings.Settings().get("dock.pinned") == want, (look, pinned)
    put(paths.SETTINGS_FILE, "[1, 2]")
    assert settings.Settings().get("dock.pinned") == all_tools


def test_resetting_the_settings_also_tells_the_updater(starx, monkeypatch):
    api = starx("api").Api()
    asked = []
    monkeypatch.setattr(starx("daemon"), "starxd", lambda op, **args: asked.append((op, args)))
    api.m_settings_set("updates.auto", False)
    api.m_settings_set("updates.branch", "test")
    api.m_settings_reset()
    assert asked == [("update_config", {"auto": True, "branch": "main"})]


# ---------------------------------------------------------------- apps
def test_an_unknown_picture_becomes_the_cardboard_box(starx):
    apps = starx("apps")
    assert apps.icon_url("no-such-icon").endswith("/web/icons/box.svg")
    assert apps.icon_url("globe").endswith("/web/icons/globe.svg")
    assert apps.icon_url("/usr/share/x.png") == "file:///usr/share/x.png"


def test_every_builtin_app_has_its_picture_and_its_page(starx):
    for app in starx("apps").all_apps():
        assert os.path.exists(app["icon"][7:]) and not app["icon"].endswith("/box.svg"), app["id"]
        assert app["kind"] != "web" or os.path.exists(app["entry"]), app["id"]


def test_recent_apps_are_kept_newest_first_and_only_once(starx):
    apps = starx("apps")
    for name in [f"app{n}" for n in range(14)] + ["app5"]:
        apps.remember(name)
    ids = [r["id"] for r in apps.recent()]
    assert ids[:3] == ["app5", "app13", "app12"] and len(ids) == 12 and len(set(ids)) == 12
    put(apps.RECENT_FILE, '[{"id": 1}]')
    assert apps.recent() == []  # a damaged list is an empty one


def test_a_page_of_settings_travels_to_the_app(starx, monkeypatch):
    apps = starx("apps")
    started = []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda argv, **kw: started.append(argv))
    monkeypatch.setenv("STARX_APP_BIN", "starx-app")
    api = starx("api").Api()
    monkeypatch.setattr(starx("wm"), "windows", lambda: [])
    api.m_apps_launch("settings", "wifi")
    api.m_apps_launch("terminal", "wifi")
    assert started[0] == ["starx-app", "settings", "wifi"]
    assert "wifi" not in started[1]  # only the pages of JStarx have pages
    with pytest.raises(ValueError, match="no app called"):
        api.m_apps_launch("no-such-app")
    assert len(started) == 2


def test_other_programs_do_not_get_our_python(starx, monkeypatch):
    """GIMP's plug-ins found the gi and cairo of our Python first and stopped: "No module named _cairo"."""
    apps, paths, started = starx("apps"), starx("paths"), []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda argv, env, **kw: started.append((argv[0], env.get("PYTHONPATH"))))
    monkeypatch.setenv("STARX_APP_BIN", "starx-app")
    ready = "/nix/store/0123456789abcdefghijklmnopqrstuv-starx-python-ready"
    for ours in (f"{ready}:{paths.LAYER}", f"{ready}:{paths.LAYER}:/home/maker/robot:/opt/ros"):
        monkeypatch.setenv("PYTHONPATH", ours)
        for name in ("terminal", "settings"):
            assert apps.launch(apps.find(name)) is True
    monkeypatch.delenv("PYTHONPATH")
    assert apps.launch(apps.find("terminal")) is True
    assert [path for name, path in started if name == "starx-app"] == [f"{ready}:{paths.LAYER}", f"{ready}:{paths.LAYER}:/home/maker/robot:/opt/ros"]
    assert [path for name, path in started if name != "starx-app"] == [None, "/home/maker/robot:/opt/ros", None]  # the person's own stays


def test_an_open_app_comes_to_the_front_instead_of_starting_twice(starx, monkeypatch):
    wm, apps = starx("wm"), starx("apps")
    started, shown = [], []
    monkeypatch.setattr(apps.subprocess, "Popen", lambda argv, **kw: started.append(argv))
    monkeypatch.setattr(wm, "windows", lambda: [{"app_id": "os.jstarx.settings", "title": "Settings"}])
    monkeypatch.setattr(wm, "focus", lambda app_id: shown.append(app_id) or True)
    api = starx("api").Api()
    assert api.m_apps_launch("settings") == {"focused": True} and not started
    assert api.m_apps_launch("settings", "updates") == {"started": True}  # the second start hands the page over
    assert started[0][1:] == ["settings", "updates"] and shown == ["os.jstarx.settings"] * 2


@pytest.mark.parametrize("wayland, installed, terminal", [("wayland-0", ["foot", "xterm"], "foot"), (None, ["foot", "xterm"], "xterm"),
                                                          ("wayland-0", ["xterm"], "xterm")])
def test_the_terminal_that_works_on_this_desktop_is_used(starx, monkeypatch, wayland, installed, terminal):
    apps = starx("apps")
    monkeypatch.setattr(apps.shutil, "which", lambda name: "/bin/" + name if name in installed else None)
    if wayland:
        monkeypatch.setenv("WAYLAND_DISPLAY", wayland)
    rec = apps.find("terminal")
    assert rec["exec"][0] == terminal and rec["app_id"] == terminal
    assert apps.terminal_command(["python3"])[-2:] == ["-e", "python3"]
    put(apps.NIX_APPS_FILE, [{"id": "py", "name": "Python", "exec": ["foot", "-e", "python3"], "app_id": "foot"}])
    py = apps.find("py")
    assert py["exec"][0] == terminal and py["exec"][-2:] == ["-e", "python3"] and py["app_id"] == terminal


def test_your_own_foot_ini_comes_first(starx, monkeypatch):
    apps, paths = starx("apps"), starx("paths")
    assert apps._foot() == ["foot", "-c", os.path.join(LAYER, "assets", "foot.ini")]
    put(os.path.join(paths.HOME, ".config", "foot", "foot.ini"), "font=monospace")
    assert apps._foot() == ["foot"]


def test_both_terminals_have_the_same_colours(starx):
    apps = starx("apps")
    with open(os.path.join(LAYER, "assets", "foot.ini"), encoding="utf-8") as f:
        foot = dict(re.findall(r"^(\w+)\s*=\s*([0-9a-f]{6})\s*$", f.read(), re.M))
    names = [f"regular{n}" for n in range(8)] + [f"bright{n}" for n in range(8)]
    assert [foot[n] for n in names] == list(apps.TERM_COLOURS)
    xterm = apps.XTERM
    assert xterm[xterm.index("-bg") + 1] == "#" + foot["background"] and xterm[xterm.index("-fg") + 1] == "#" + foot["foreground"]


# ---------------------------------------------------------------- the store
@pytest.fixture
def store(starx, monkeypatch):
    starx("paths").ensure_user_dirs()
    s = starx("store")
    monkeypatch.setattr(s, "_fetch", lambda url, timeout=30: (_ for _ in ()).throw(OSError("offline")))
    return s


def test_an_older_list_from_github_never_replaces_the_one_of_this_version(store):
    here = store.bundled()[0]
    for version, wins in (("2.0.1", False), (here["version"], False), ("99.0.0", True)):
        put(store.ONLINE_CATALOG, {"version": version, "apps": [{"id": "from-github"}]})
        assert (store.newest()["apps"][0]["id"] == "from-github") is wins, version
    put(store.ONLINE_CATALOG, "{ broken")
    assert store.newest() == here


def test_apps_that_this_nix_does_not_have_are_not_offered(store, monkeypatch):
    monkeypatch.setattr(store.shutil, "which", lambda name: "/bin/nix")
    found = {}
    for version in ("22.05", "26.05"):
        monkeypatch.setattr(store.system, "os_release", lambda v=version: {"VERSION_ID": v})
        found[version] = {a["id"] for a in store.catalog()["apps"] if a["works"]}
    assert "claude-code" in found["26.05"] and "claude-code" not in found["22.05"]
    assert "data-kit" in found["22.05"] and "data-kit" not in found["26.05"] and {"notes", "paint", "calc", "clock"} <= found["22.05"] & found["26.05"]
    monkeypatch.setattr(store.shutil, "which", lambda name: None)  # JetPack has no Nix
    assert {a["id"] for a in store.catalog()["apps"] if a["works"]} == {"notes", "paint", "calc", "clock"}
    with pytest.raises(RuntimeError):
        store.install_nix(store.entry("gimp"), lambda *a: None)


def test_store_apps_follow_the_version_of_the_desk(store, starx):
    paths, apps, base = starx("paths"), starx("apps"), store.bundled()[1]
    assert store.install(store.entry("notes"), base, "main", "x/y", lambda *a: None)["ok"]
    mine, shown = os.path.join(paths.USER_APPS, "notes"), lambda: next(a for a in store.catalog()["apps"] if a["id"] == "notes")
    assert shown()["update"] is False and apps.find("notes")["entry"].startswith(mine)
    with open(os.path.join(mine, "app.json")) as f:
        info = json.load(f)
    put(os.path.join(mine, "app.json"), dict(info, version="1.0.0"))  # JStarx got a new look since then: its own copy is used
    assert apps.find("notes")["entry"].startswith(base) and shown()["update"] is False


@pytest.mark.parametrize("elements", [
    [{"attrPath": "legacyPackages.aarch64-linux.gimp", "storePaths": ["/nix/store/a-gimp"]}],                  # Nix 2.8, on the board
    {"gimp": {"attrPath": "legacyPackages.aarch64-linux.gimp", "storePaths": ["/nix/store/a-gimp"]}}])         # newer ones
def test_removing_a_nix_app_names_its_path_and_forgets_the_history(store, starx, monkeypatch, elements):
    put(os.path.join(starx("paths").HOME, ".nix-profile", "manifest.json"), {"elements": elements})
    put(store.NIX_APPS_FILE, [{"id": "gimp", "name": "GIMP", "exec": "gimp", "nix": "gimp"}])
    ran = []
    monkeypatch.setattr(store.shutil, "which", lambda name: "/bin/nix")
    monkeypatch.setattr(store.subprocess, "run", lambda cmd, **kw: ran.append(cmd[cmd.index("profile") + 1:]))
    store.uninstall("gimp")
    assert ran == [["remove", "/nix/store/a-gimp"], ["wipe-history"]]
    assert store._nix_records() == []


def test_removing_an_app_closes_its_window_but_never_the_terminal(store, starx, monkeypatch):
    """Everything that runs in the Terminal is called "foot", so its window cannot be told from your own Terminal."""
    paths, api, wm = starx("paths"), starx("api"), starx("wm")
    desk, closed = api.Api(), []
    monkeypatch.setattr(wm, "close_all", closed.append)
    store.install(store.entry("notes"), store.bundled()[1], "main", "x/y", lambda *a: None)
    put(store.NIX_APPS_FILE, [{"id": "gimp", "name": "GIMP", "exec": "gimp", "app_id": "gimp"},
                              {"id": "python-kit", "name": "Kit", "exec": "foot python3", "app_id": "foot", "terminal": True}])
    for app in ("notes", "gimp", "python-kit"):
        desk.m_store_uninstall(app)
    assert closed == ["os.jstarx.notes", "gimp"]
    assert not os.path.exists(os.path.join(paths.USER_APPS, "notes")) and store._nix_records() == []


def test_every_window_of_a_removed_app_is_asked_to_close(starx, monkeypatch):
    wm, calls = starx("wm"), []
    monkeypatch.setattr(wm, "_ok", lambda args, timeout=2: calls.append(args) or True)
    monkeypatch.setattr(wm, "_on_wayland", lambda: False)
    monkeypatch.setattr(wm, "_x11_windows", lambda: [{"id": "0x1", "app_id": "gimp", "title": "Layers"}, {"id": "0x2", "app_id": "vlc", "title": "VLC"},
                                                     {"id": "0x3", "app_id": "gimp", "title": "GIMP"}])
    wm.close_all("gimp")
    assert calls == [["wmctrl", "-i", "-c", "0x1"], ["wmctrl", "-i", "-c", "0x3"]]


def test_the_steps_of_an_install_are_told_in_plain_words(store):
    line = "copying path '/nix/store/0123456789abcdfghijklmnpqrsvwxyz-gimp-2.10.30' from 'https://cache.nixos.org'..."
    assert store._step(line, 3) == "Downloading gimp-2.10.30 (3 so far)"
    assert store._step("building '/nix/store/x-user-environment.drv'...", 0) == "Putting it together"
    assert store._step("warning: something", 0) is None


# ---------------------------------------------------------------- the timer
def test_a_timer_runs_pauses_and_ends(starx, monkeypatch):
    timer = starx("timer")
    now = [1000.0]
    monkeypatch.setattr(timer, "uptime", lambda: now[0])
    assert timer.get()["state"] == "off"
    timer.put("running", 300, 300, "Tea")
    now[0] += 100
    t = timer.get()
    assert (t["state"], t["left"], t["total"], t["label"]) == ("running", 200, 300, "Tea")
    timer.put("paused", t["left"], t["total"], "Tea")
    now[0] += 5000
    assert timer.get()["left"] == 200  # a paused timer waits
    for bad in (("running", 0), ("singing", 5)):
        with pytest.raises(ValueError):
            timer.put(*bad)
    assert timer.put("running", 10 ** 9)["left"] <= timer.LONGEST
    put(timer._path(), "rubbish")
    assert timer.get()["state"] == "off"


def test_the_length_of_a_timer_in_words(starx):
    words = starx("timer").words
    assert [words(s) for s in (120, 5400, 90, 1, 3600, 3661)] == [
        "2 minutes", "1 hour and 30 minutes", "1 minute and 30 seconds", "1 second", "1 hour", "1 hour and 1 minute"]


# ---------------------------------------------------------------- what the system says
def test_the_power_chip_of_a_jetson_is_not_a_thermometer(starx, tmp_path):
    zones = tmp_path / "sys" / "class" / "thermal"
    for n, (name, temp) in enumerate([("CPU-therm", "47500"), ("PMIC-Die", "100000"), ("GPU-therm", "45000"), ("broken", "")]):
        put(zones / f"thermal_zone{n}" / "type", name)
        put(zones / f"thermal_zone{n}" / "temp", temp)
    system = starx("system")
    assert system.temps() == [{"name": "CPU-therm", "c": 47.5}, {"name": "GPU-therm", "c": 45.0}]
    assert system.stats()["temp"] == 47.5


def test_the_work_of_each_core(starx, monkeypatch):
    system = starx("system")
    text = ["cpu  100 0 0 100 0 0 0 0\ncpu0 50 0 0 50 0 0 0 0\ncpu1 50 0 0 50 0 0 0 0\nintr 1\n"]
    monkeypatch.setattr(system, "_read", lambda path, default="": text[0])
    meter = system.CpuMeter()
    text[0] = "cpu  190 0 0 210 0 0 0 0\ncpu0 130 0 0 70 0 0 0 0\ncpu1 60 0 0 140 0 0 0 0\ncpu2 9 0 0 9 0 0 0 0\nintr 1\n"
    assert meter.percent() == 45.0 and meter.cores == [80.0, 10.0, 0.0]  # cpu2 was just switched on


def test_what_is_plugged_into_the_board(starx, tmp_path):
    sysfs = tmp_path / "sys"
    usb = sysfs / "bus" / "usb" / "devices"
    for dev, files in {"usb1": {"bDeviceClass": "09"}, "1-2": {"bDeviceClass": "09", "product": "Hub"}, "1-2.1": {"bDeviceClass": "00", "product": "Cheap Cam"},
                       "1-2.1:1.0": {"bInterfaceClass": "0e"}, "1-2.2": {"bDeviceClass": "00", "product": "K380"},
                       "1-2.3": {"bDeviceClass": "00"}}.items():
        for name, value in files.items():
            put(usb / dev / name, value)
    put(usb / "1-2.1" / "1-2.1:1.0" / "bInterfaceClass", "0e")
    put(usb / "1-2.1" / "1-2.1:1.1" / "bInterfaceClass", "01")  # its microphone
    put(usb / "1-2.2" / "1-2.2:1.0" / "bInterfaceClass", "03")
    put(usb / "1-2.2" / "1-2.2:1.0" / "bInterfaceProtocol", "01")
    (sysfs / "class" / "net" / "eth0" / "device").mkdir(parents=True)
    put(sysfs / "class" / "net" / "eth0" / "carrier", "1")
    (sysfs / "class" / "net" / "lo").mkdir()
    found = starx("system").plugged_in(str(sysfs))
    assert found["usb"] == [{"name": "Cheap Cam", "kind": "Camera"}, {"name": "K380", "kind": "Keyboard"}, {"name": "USB device", "kind": ""}]
    assert found["ethernet"] == "cable" and found["hdmi"] is True
    put(sysfs / "class" / "net" / "eth0" / "carrier", "0")
    assert starx("system").plugged_in(str(sysfs))["ethernet"] == "empty"


def test_asking_about_the_network_does_not_make_the_wifi_card_search(starx, monkeypatch):
    system = starx("system")
    asked = []

    def nmcli(args, timeout=8):
        asked.append(args)
        if "list" in args:
            return Ran("yes:Workshop:78\n") if "ACTIVE,SSID,SIGNAL" in args else Ran("*:Workshop:78:WPA2\n:Ro\\:bot:40:--\n")
        if args[-2:] == ["radio", "wifi"]:
            return Ran("enabled\n")
        return Ran("wlan0:wifi:connected:Workshop\n")
    monkeypatch.setattr(system, "_run", nmcli)
    st = system.net_status()
    assert st["ssid"] == "Workshop" and st["signal"] == 78 and st["online"]
    assert all(a[a.index("--rescan") + 1] == "no" for a in asked if "list" in a) and any("list" in a for a in asked)
    assert system.wifi_list() == [{"active": True, "ssid": "Workshop", "signal": 78, "secure": True},
                                  {"active": False, "ssid": "Ro:bot", "signal": 40, "secure": False}]
    system.wifi_list(rescan=True)
    assert asked[-1][asked[-1].index("--rescan") + 1] == "yes"


def test_an_old_nmcli_is_asked_without_the_option_it_does_not_know(starx, monkeypatch):
    system = starx("system")
    asked = []
    monkeypatch.setattr(system, "_run", lambda args, timeout=8: (asked.append(args), Ran("", 2) if "--rescan" in args else Ran("*:Home:50:WPA2\n"))[1])
    assert system.wifi_list()[0]["ssid"] == "Home"
    assert ["nmcli", "device", "wifi", "rescan"] not in asked


@pytest.mark.parametrize("wireplumber, pulse, want", [(0, 0, "wpctl"), (1, 0, "pactl"), (1, 1, None)])
def test_the_sound_program_that_is_in_charge_is_used(starx, monkeypatch, wireplumber, pulse, want):
    system = starx("system")
    ran = []

    def run(args, timeout=8):
        ran.append(args)
        if args[0] == "wpctl":
            return Ran("Volume: 0.40", wireplumber)
        return Ran("Mute: no" if "get-sink-mute" in args else "Volume: front-left: 26214 /  40% / -24 dB", pulse)
    monkeypatch.setattr(system.shutil, "which", lambda name: "/bin/" + name)  # the board has both programs installed
    monkeypatch.setattr(system, "_run", run)
    assert system.audio_get() == ({"available": True, "volume": 40, "muted": False} if want else {"available": False, "volume": 0, "muted": False})
    ran.clear()
    system.audio_set(volume=250)
    changed = [a for a in ran if "set" in a[1]]
    assert [a[0] for a in changed] == ([want] if want else ["pactl"])
    assert changed[0][-1] in ("1.00", "100%")  # never louder than full


def test_time_zones_come_with_their_countries(starx, monkeypatch):
    system = starx("system")
    monkeypatch.setattr(system, "_read", lambda path, default="": "#comment\nNL\t+5222+00454\tEurope/Amsterdam\nUS\t+404251-0740023\tAmerica/New_York\tEastern\n")
    assert system.zone_countries() == {"Europe/Amsterdam": "NL", "America/New_York": "US"}
    assert system.time_zones() == {"America": ["New_York"], "Europe": ["Amsterdam"]}


def test_the_biggest_folders_at_home(starx):
    home = starx("paths").HOME
    put(os.path.join(home, "Pictures", "a", "big.bin"), "x" * 200000)
    put(os.path.join(home, "Music", "small.bin"), "x" * 9000)
    put(os.path.join(home, ".cache", "hidden"), "x" * 500000)
    os.makedirs(os.path.join(home, "Empty"))
    os.symlink("/usr", os.path.join(home, "Link"))
    assert [f["name"] for f in starx("system").home_folders()] == ["Pictures", "Music"]


def test_what_a_desktop_can_change_about_the_screen(starx, monkeypatch):
    system = starx("system")
    monkeypatch.setattr(system.shutil, "which", lambda name: "/bin/" + name)  # the board has the Wayland tools too
    assert system.display_can() == {"scale": False, "dim": False}
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert system.display_can() == {"scale": True, "dim": True}


def test_settings_only_offers_what_this_system_has(starx, monkeypatch, tmp_path):
    api = starx("api").Api()
    monkeypatch.setenv("JSTARX_PLATFORM", "jetpack")
    assert api.m_system_get()["autologin"] is None  # lightdm decides there, and nobody asks JStarx
    assert api.m_repair_status()["system"] is False and api.m_update_system_status() == {"state": "unsupported"}
    monkeypatch.setenv("JSTARX_PLATFORM", "nixos")
    put(tmp_path / "run" / "sysupdate.json", {"state": "ready"})
    assert api.m_repair_status()["system"] is True and api.m_update_system_status()["state"] == "ready"
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert api.m_system_get()["autologin"] is True
    put(tmp_path / "state" / "flags" / "no-autologin", "")
    assert api.m_system_get()["autologin"] is False
    assert api.m_repair_status()["with_system"] is False  # here the desk is apart from the system, so it can be reset
    monkeypatch.setenv("JSTARX_LAYER_FIXED", "1")
    assert api.m_repair_status()["with_system"] is True


def test_settings_says_when_a_new_name_counts(starx, monkeypatch, tmp_path):
    api = starx("api")
    monkeypatch.setattr(api.socket, "gethostname", lambda: "jstarx")
    assert [api.Api().m_system_get()[k] for k in ("hostname", "hostname_now")] == ["jstarx", "jstarx"]
    put(tmp_path / "state" / "hostname", "Robo\n")
    assert [api.Api().m_system_get()[k] for k in ("hostname", "hostname_now")] == ["Robo", "jstarx"]


def test_settings_shows_the_switch_of_the_boot_screen_where_there_is_one(starx, tmp_path):
    api = starx("api").Api()
    assert api.m_system_get()["boot_screen"] is None  # the other systems show it in their own way
    for note, on in (("trying 1-2-3", True), ("works", True), ("again", True), ("without 1-2-3", False), ("off", False)):
        put(tmp_path / "state" / "boot-screen", note + "\n")
        assert api.m_system_get()["boot_screen"] is on, note


# ---------------------------------------------------------------- Spark
def test_talks_are_kept_and_the_old_chat_becomes_one(starx):
    paths = starx("paths")
    put(os.path.join(paths.DATA, "appdata", "spark.json"), {"chat": [{"role": "user", "content": "from version 2"}]})
    api = starx("api").Api()
    assert api.m_spark_talks()[0]["messages"][0]["content"] == "from version 2"
    for n in range(45):
        api.m_spark_keep({"id": f"t{n}", "time": 2e9 + n, "messages": [{"role": "user", "content": str(n)}] * 70})
    talks = api.m_spark_talks()
    assert len(talks) == 40 and talks[0]["id"] == "t44" and len(talks[0]["messages"]) == 60
    api.m_spark_keep({"id": "t44", "messages": []})  # an empty talk is thrown away
    assert api.m_spark_talks()[0]["id"] == "t43"


def test_the_heat_at_which_jobs_pause_reaches_the_service(starx, monkeypatch):
    asked = []
    monkeypatch.setattr(starx("daemon"), "starai", lambda op, **args: asked.append((op, args["id"], args["action"], args["value"])))
    starx("api").Api().m_ai_action("*", "thermal", 70)
    assert asked == [("action", "*", "thermal", 70)]


def test_pictures_get_tidy_names_and_never_replace_each_other(starx):
    api = starx("api").Api()
    png = "data:image/png;base64," + base64.b64encode(b"picture").decode()
    names = [os.path.basename(api.m_files_save_image(n, png)) for n in ("My  robot / car", "My robot car", "../../etc/passwd", "???")]
    assert names == ["My robot car.png", "My robot car 2.png", "etcpasswd.png", "My drawing.png"]
    with pytest.raises(ValueError):
        api.m_files_save_image("x", "data:text/html;base64,AAAA")


# ---------------------------------------------------------------- look of other programs
def test_the_theme_follows_the_paper_and_leaves_your_own_alone(starx, monkeypatch):
    look, home = starx("look"), starx("paths").HOME
    told = []
    monkeypatch.setattr(look, "_tell_window_manager", lambda: told.append(1))
    link = os.path.join(home, ".themes", "JStarx")
    assert look.apply("white") and os.readlink(link) == os.path.join(LAYER, "assets", "themes", "JStarx")
    assert not look.apply("white")  # nothing to do the second time
    assert look.apply("night") and os.readlink(link).endswith("/JStarx-night") and len(told) == 2
    os.remove(link)
    os.symlink("/gone/layer/assets/themes/JStarx", link)  # made by an older layer that is not there any more
    assert look.apply("white") and os.readlink(link).startswith(LAYER)
    os.remove(link)
    os.symlink("/home/me/my-theme", link)
    assert not look.apply("night") and os.readlink(link) == "/home/me/my-theme"
    assert os.path.realpath(os.path.join(home, ".local", "share", "fonts", "jstarx")) == os.path.join(LAYER, "assets", "fonts")


def test_firefox_gets_its_bar_in_the_profile_it_opens(starx):
    look, home = starx("look"), starx("paths").HOME
    folder = look.firefox()  # never ran here: it gets a profile of ours
    assert folder.endswith("/.mozilla/firefox/jstarx.default")
    assert sorted(os.listdir(folder)) == ["chrome", "user.js"]
    put(os.path.join(home, ".mozilla", "firefox", "profiles.ini"), "[Profile0]\nName=old\nIsRelative=1\nPath=old.one\n\n[Profile1]\nName=me\nIsRelative=1\nPath=mine.default\nDefault=1\n")
    folder = look.firefox()
    assert folder.endswith("/mine.default") and os.listdir(folder) == ["chrome"]  # your own profile keeps its own user.js


# ---------------------------------------------------------------- the shell
@pytest.fixture
def shell(starx, monkeypatch):
    """The shell without its windows."""
    module = starx("shell")
    sh = object.__new__(module.Shell)
    sh.screen = {"width": 1920, "height": 1080, "scale": 1}
    sh.api = module.ShellApi(sh)
    sh.ready_views, sh.overlay_panel, sh.status_cache = set(), None, {}
    sh.rail = sh._rail()
    sh.said = []
    monkeypatch.setattr(sh, "notify", lambda summary, body="", **kw: sh.said.append((summary, [k for k, _ in kw.get("actions", ())])), raising=False)
    sh.module = module
    return sh


@pytest.mark.parametrize("size, rail", [((1920, 1080), 82), ((1280, 720), 64), ((3840, 2160), 139), ((1024, 600), 64)])
def test_the_rail_is_as_wide_as_its_page_says(shell, size, rail):
    shell.screen = {"width": size[0], "height": size[1]}
    assert shell._rail()["w"] == rail and shell._rail()["zone"] == rail
    shell.api.settings.set("dock.autohide", True)
    assert shell._rail()["zone"] == 0 and shell._rail()["w"] == rail  # hidden, it takes no room from the windows


def test_the_rail_keeps_windows_clear_and_cards_open_beside_it(shell, monkeypatch):
    module = shell.module
    surface = object.__new__(module.Surface)
    surface.shell, surface.struts_told = shell, [0] * 12
    told = []
    monkeypatch.setattr(module.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(module.subprocess, "run", lambda args, **kw: told.append((args[args.index("-set") + 1], args[-1])))
    monkeypatch.setattr(surface, "_xid", lambda: 7, raising=False)
    surface.name, surface.anchors, surface.exclusive_px = "rail", [module.Edge.LEFT, module.Edge.TOP, module.Edge.BOTTOM], 82
    assert surface.struts() == [82, 0, 0, 0, 0, 1079, 0, 0, 0, 0, 0, 0]
    surface._update_struts()
    surface._update_struts()  # told once, not again and again
    assert told == [("_NET_WM_STRUT_PARTIAL", "82, 0, 0, 0, 0, 1079, 0, 0, 0, 0, 0, 0"), ("_NET_WM_STRUT", "82, 0, 0, 0")]
    for name, left in (("rail", 0), ("desktop", 0), ("overlay", 82), ("island", 82)):
        surface.name = name
        assert surface._left() == left, name
    shell.api.settings.set("dock.autohide", True)
    shell.rail = shell._rail()
    for name, left in (("overlay", 82), ("island", 0)):  # a hidden rail comes back for as long as a card is open
        surface.name = name
        assert surface._left() == left, name


def test_the_rail_page_uses_the_same_scale(shell):
    with open(os.path.join(LAYER, "web", "common", "starx.js"), encoding="utf-8") as f:
        js = f.read()
    low, high = re.search(r"const fit = Math\.max\(([\d.]+), Math\.min\(([\d.]+), Math\.min\(scr\.width / 1920, scr\.height / 1080\)", js).groups()
    shell.screen = {"width": 100, "height": 100}
    assert shell._rail()["fit"] == float(low)
    shell.screen = {"width": 99999, "height": 99999}
    assert shell._rail()["fit"] == float(high)


def test_the_first_colour_of_the_desk_is_the_colour_of_its_mat(shell, starx):
    with open(os.path.join(LAYER, "web", "common", "art.js"), encoding="utf-8") as f:
        art = f.read()
    for mat, colour in shell.module.MATS.items():
        drawing = re.search(r"\n    %s\(c, o\) \{(.*?)\n    \}," % mat, art, re.S).group(1)
        first = re.search(r"#[0-9a-f]{6}", drawing if mat != "plywood" else drawing[drawing.index("tones"):]).group(0)
        assert first == colour, mat
    assert list(shell.module.MATS) and set(shell.module.MATS) == set(starx("settings").CHOICES["appearance.mat"])


def test_the_desk_reports_its_health_until_it_is_there_and_was_heard(shell, monkeypatch):
    threads = []
    monkeypatch.setattr(shell.module.threading, "Thread", lambda target, daemon: type("T", (), {"start": lambda self: threads.append(target)})())
    shell.ready_views = {1, 2}
    assert shell._report_health() is True and not threads  # ask again in 20 seconds
    shell.ready_views = {1, 2, 3}
    assert shell._report_health() is False and len(threads) == 1
    with open(shell.module.paths.HEALTH_FILE) as f:
        assert json.load(f)["healthy"] is True
    answers = [shell.module.daemon.DaemonError("still starting"), {"ok": True}]
    naps = []

    def starxd(op, timeout):
        assert op == "session_healthy"
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(shell.module.daemon, "starxd", starxd)
    monkeypatch.setattr(shell.module.time, "sleep", naps.append)
    threads[0]()
    assert answers == [] and naps == [20]


class Window:
    """A window with signals as GTK has them: what was connected first hears it first, until one says True; the window itself comes last."""

    def __init__(self):
        self.handlers, self.webkit, self.gtk = [], [], []

    def connect(self, signal, fn):
        self.handlers.append((signal, fn))

    def add(self, _page):  # here WebKit connects itself
        self.connect("focus-in-event", lambda *a: self.webkit.append("active"))
        self.connect("focus-out-event", lambda *a: self.webkit.append("asleep"))

    def emit(self, signal, event=None):
        if not any(fn(self, event) for name, fn in list(self.handlers) if name == signal):
            self.gtk.append(signal)


def test_a_page_keeps_its_picture_when_its_window_is_not_in_front(starx):
    """WebKit throws it away two seconds after it hears that the window is asleep, and then the desk was empty for a moment."""
    bridge, win = starx("bridge"), Window()
    lost = bridge.Gtk.Window.do_focus_out_event
    bridge.add_page(win, "page")
    win.emit("map")
    assert win.webkit == ["active"] and win.gtk == ["map"]  # told to WebKit alone: GTK must not believe that the window has the keyboard
    win.emit("focus-in-event", "real")
    assert win.gtk == ["map", "focus-in-event"]
    win.emit("focus-out-event", "real")
    assert "asleep" not in win.webkit
    lost.assert_called_once_with(win, "real")  # but GTK and the page know it


def test_a_card_goes_without_a_black_blink(starx, monkeypatch):
    module = starx("shell")
    glib, later = module.GLib, {}
    monkeypatch.setattr(module.Gdk.WindowState, "ICONIFIED", 2)
    monkeypatch.setattr(glib, "timeout_add", lambda ms, fn: later.update({len(later) + 1: fn}) or len(later))
    monkeypatch.setattr(glib, "idle_add", lambda fn: later.update({len(later) + 1: fn}) or len(later))
    monkeypatch.setattr(glib, "source_remove", lambda n: later.update({n: None}))
    card = object.__new__(module.Surface)
    card.win, card.name, card.leaving, done = mock.MagicMock(), "overlay", None, []
    monkeypatch.setattr(card, "set_shape", lambda rects: done.append(rects), raising=False)
    monkeypatch.setattr(module, "LAYER_SHELL", False)
    card.go()
    card.go()
    frame = card.win.get_window.return_value
    frame.iconify.assert_called_once_with()  # openbox takes it away first ...
    card._on_state(None, mock.Mock(new_window_state=1))  # (something else has changed)
    card.win.hide.assert_not_called()
    card._on_state(None, mock.Mock(new_window_state=3))
    assert [n for n, fn in later.items() if fn] == [2] and later[2]() is False
    card.win.hide.assert_called_once_with()  # ... and then it really goes, or Alt+Tab would offer it
    card.go()
    card.come()  # opened again before openbox was done
    frame.deiconify.assert_called_once_with()
    assert done == [[]] and not any(fn for n, fn in later.items() if n > 2) and card.leaving is None
    assert card.win.hide.call_count == 1 and card.win.show_all.call_count == 1
    monkeypatch.setattr(module, "LAYER_SHELL", True)  # Wayland has no such window behind it
    card.go()
    assert card.win.hide.call_count == 2 and frame.iconify.call_count == 2


def test_a_card_that_opens_while_another_one_closes_stays_open(shell, monkeypatch):
    now, told = [100.0], []
    monkeypatch.setattr(shell.module.time, "monotonic", lambda: now[0])
    overlay = mock.MagicMock()
    shell.surfaces, shell.ready_views = {"overlay": overlay, "island": mock.MagicMock()}, {id(overlay.view)}
    shell.overlay_turn, shell.overlay_since, shell.bridge = 0, 0.0, mock.MagicMock()
    shell.bridge.emit.side_effect = lambda what, data=None, views=None: told.append((what, (data or {}).get("turn")))
    shell.toggle_overlay("start")
    assert shell.overlay_panel == "start" and ("overlay-open", 1) in told
    now[0] += .2
    shell.toggle_overlay("start")  # the second click of a double click
    assert ("overlay-close-request", None) not in told
    now[0] += .5
    shell.toggle_overlay("start")
    assert ("overlay-close-request", None) in told and shell.overlay_panel == "start"  # the page puts it away first
    shell.toggle_overlay("control")
    assert ("overlay-open", 2) in told
    shell.api.m_shell_close(turn=1)  # now Start says that it is away
    assert shell.overlay_panel == "control" and not overlay.go.called
    shell.api.m_shell_close(turn=2)
    assert shell.overlay_panel is None and overlay.go.call_count == 1
    shell.toggle_overlay("power")
    shell.api.m_shell_close()  # the rail brings a window to the front: whatever is open goes
    assert shell.overlay_panel is None
    with open(os.path.join(LAYER, "web", "shell", "overlay.js"), encoding="utf-8") as f:
        js = f.read()
    assert "opened = d.turn;" in js and js.count("S.send('shell.close', { turn: which })") == 2 == js.count("S.send('shell.close'")
    assert re.search(r"await grow\(panel, true\);\s*if \(mine !== turn\) return;", js)


def test_a_version_that_was_taken_back_is_told_once(shell, tmp_path):
    shell._tell_undone()
    assert shell.said == []
    put(tmp_path / "run" / "repair.json", {"undone": "/nix/store/new-one"})
    shell._tell_undone()
    shell._tell_undone()
    assert shell.said == [("JStarx went back one version", ["open:settings/updates"])]
    put(tmp_path / "run" / "repair.json", {"undone": "/nix/store/even-newer"})
    shell._tell_undone()
    assert len(shell.said) == 2


def test_the_buttons_of_our_own_messages_do_something(shell, monkeypatch):
    timer = shell.module.timer
    done = []
    monkeypatch.setattr(shell.api, "m_session_action", lambda what: done.append(what))
    monkeypatch.setattr(shell.api, "m_apps_launch", lambda *a: done.append(a))

    class Notes:
        history = [{"id": n, "own": True} for n in range(9)] + [{"id": 50}]
        closed, invoked = [], []

        def close(self, nid):
            self.closed.append(nid)

        def invoke(self, nid, key):
            self.invoked.append((nid, key))
    shell.notes = Notes()
    act = shell.api.m_notifications_action
    act(1, "restart"), act(2, "open:settings/repair"), act(3, "open:ai"), act(50, "reply")
    assert done == ["reboot", ("settings", "repair"), ("ai",)] and Notes.invoked == [(50, "reply")] and Notes.closed == [1, 2, 3]
    timer.put("over", 0, 300, "Tea")
    act(4, "timer:again")
    assert timer.get()["state"] == "running" and 299 < timer.get()["left"] <= 300
    act(5, "timer:stop")
    assert timer.get()["state"] == "running"  # a new timer runs already: the old message does not stop it
    timer.put("over", 0, 300, "Tea")
    act(6, "timer:stop")
    assert timer.get()["state"] == "off"


def test_the_desk_notes_that_somebody_could_see_it(shell):
    note = os.path.join(shell.module.paths.DATA, "seen")
    for _ in range(4):
        shell.api.m_shell_seen()
    assert not os.path.exists(note)
    shell.api.m_shell_seen()
    with open(note) as f, open("/proc/sys/kernel/random/boot_id") as g:
        assert f.read() == g.read()


def test_a_new_home_gets_its_folders_once(starx, monkeypatch, tmp_path):
    """Files said "0 items" on a new Jetson. A folder that somebody threw away does not come back."""
    home = tmp_path / "home"
    shown = lambda: sorted(f for f in os.listdir(str(home)) if not f.startswith("."))
    monkeypatch.setenv("JSTARX_PLATFORM", "jetpack")
    paths = starx("paths")
    paths.ensure_user_dirs()
    assert shown() == []  # Ubuntu has its own, in the language of the person
    monkeypatch.setenv("JSTARX_PLATFORM", "nixos")
    (home / "Downloads").write_text("a file with that name")
    paths.ensure_user_dirs()  # no crash, and another try at the next start
    (home / "Downloads").unlink()
    paths.ensure_user_dirs()
    assert shown() == ["Documents", "Downloads", "Pictures"]
    (home / "Documents").rmdir()
    paths.ensure_user_dirs()
    assert shown() == ["Downloads", "Pictures"]


def test_the_title_bars_hear_where_the_island_is(shell):
    shell._island_shape = None
    shell.island_moved({"x": 192, "y": 7, "w": 236, "h": 38})
    with open(os.path.join(shell.module.paths.RUNTIME, "island.json")) as f:
        shape = json.load(f)
    assert shape == {"x": 82 + (1920 - 82 - 620) // 2 + 192, "y": 7, "w": 236, "h": 38}


# ---------------------------------------------------------------- casting to a TV
def test_the_casting_helper_ends_with_its_desktop(starx, monkeypatch, short):
    """After logging out it would stay for ever, and the next desktop starts one of its own."""
    starcast = starx("starcast")
    door = os.path.join(short, "wayland-0")
    put(door, "the first desktop")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setattr(starcast, "physical_display_connected", lambda: True)
    naps = []

    def sleep(seconds):
        naps.append(seconds)
        if len(naps) == 3:  # logged out, and in again: the same name, another desktop
            os.rename(door, door + ".old")
            put(door, "the second desktop")
        assert len(naps) < 9
    monkeypatch.setattr(starcast.time, "sleep", sleep)
    starcast.run()
    assert len(naps) == 3


# ---------------------------------------------------------------- web views
def test_a_page_knows_the_newest_settings_from_its_first_moment(starx):
    bridge, settings = starx("bridge"), starx("settings").Settings()

    class FakeApi:
        pass
    api = FakeApi()
    api.settings = settings
    b = bridge.Bridge(api)
    # a monitor that claims 200 dots per inch would make letters grow out of their buttons
    bridge.Gtk.Settings.get_default.return_value.set_property.assert_any_call("gtk-xft-dpi", 96 * 1024)
    bridge.WebKit2.WebView.side_effect = lambda **kw: mock.MagicMock()  # every view is another one
    view = b.make_view("shell/rail.html", lambda: {"surface": "rail"}, "#c99b62")
    kwargs = bridge.WebKit2.WebView.call_args[1]
    # given when the view is made: given later, a page that shares the web process stays empty without a graphics card
    assert kwargs["settings"] is bridge.WebKit2.Settings.return_value and "user_content_manager" in kwargs
    policy = [c for c in bridge.WebKit2.Settings.return_value.set_property.call_args_list if c[0][0] == "hardware-acceleration-policy"]
    assert policy[0][0][1] is bridge.WebKit2.HardwareAccelerationPolicy.NEVER
    b.make_view("shell/island.html", {})
    assert bridge.WebKit2.WebView.call_args[1]["related_view"] is view
    view.get_user_content_manager.return_value = ucm = bridge.WebKit2.UserContentManager.return_value
    settings.set("appearance.paper", "night")
    ucm.remove_all_scripts.reset_mock()
    b.load(view)
    script = bridge.WebKit2.UserScript.new.call_args[0][0]
    assert ucm.remove_all_scripts.called and '"paper": "night"' in script and '"surface": "rail"' in script


# ---------------------------------------------------------------- a computer without a battery for its clock
@pytest.fixture
def clocks(starx, monkeypatch):
    """Two clocks: the time of day, which jumps when the Jetson finds the internet, and the seconds since its start."""
    now = {"day": 1000.0, "up": 20.0}
    monkeypatch.setattr(time, "time", lambda: now["day"])
    monkeypatch.setattr(time, "clock_gettime", lambda clock: now["up"])

    def later(seconds, jump=0):
        now["up"] += seconds
        now["day"] += seconds + jump
    now["later"] = later
    return now


def test_messages_keep_their_age_when_the_clock_jumps(starx, clocks):
    notify = starx("notify")
    notes = object.__new__(notify.NotificationServer)
    notes.history, notes.next_id, notes.conn, notes.on_notify, notes.on_close = [], 1, None, lambda n: None, lambda n: None
    notes.add({"summary": "Right after the start"})
    clocks["later"](60, jump=50_000_000)
    notes.add({"summary": "Online"})
    clocks["later"](30)
    assert [round(clocks["day"] - n["time"]) for n in notes.listed()] == [90, 30]
    assert notes.listed()[0]["summary"] == "Right after the start"


def test_the_check_at_the_start_keeps_its_age_when_the_clock_jumps(starx, clocks, tmp_path):
    api = starx("api").Api()
    put(tmp_path / "run" / "repair.json", {"state": "healthy", "time": clocks["day"], "uptime": clocks["up"]})
    clocks["later"](120, jump=50_000_000)
    assert round(clocks["day"] - api.m_repair_status()["time"]) == 120
    put(tmp_path / "run" / "repair.json", {"state": "healthy", "time": 77})  # written by an older system
    assert api.m_repair_status()["time"] == 77


def test_the_timer_counts_from_the_start_of_the_computer(starx):
    assert abs(starx("timer").uptime() - time.clock_gettime(time.CLOCK_BOOTTIME)) < 1
