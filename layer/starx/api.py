"""Methods the web UI can call (StarX.call('group.name', {...}) -> Api.m_group_name)."""
import http.client
import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import apps, daemon, paths, system, timer, wm
from .bridge import open_external, threaded
from .settings import Settings, load_home, read_kept, save_home, write_kept

REPO = os.environ.get("JSTARX_REPO", "Stormblazerplayz/JStarx")


class Api:
    def __init__(self, role="app", app_id=None):
        paths.ensure_user_dirs()
        self.role = role
        self.app_id = app_id
        self.settings = Settings()
        self.bridge = None
        self._spark_streams = {}

    # ------------------------------------------------------------------ settings
    def m_settings_get(self, view=None):
        return self.settings.get()

    def m_settings_set(self, path, value, view=None):
        return self.settings.set(path, value)

    @threaded
    def m_settings_reset(self, view=None):
        data = self.settings.reset()
        try:  # the system service keeps its own copy of these two
            daemon.starxd("update_config", auto=self.settings.get("updates.auto"), branch=self.settings.get("updates.branch"))
        except daemon.DaemonError:
            pass
        return data

    def m_settings_fixes(self, view=None):
        return self.settings.fixes

    # ------------------------------------------------------------------ apps
    def m_apps_list(self, view=None):
        return apps.all_apps()

    def m_apps_launch(self, id, page=None, view=None):
        """Start an app, or show it if it is open. `page` opens a JStarx app at one place (Settings: "wifi")."""
        rec = apps.find(id)
        if not rec:
            raise ValueError(f"no app called {id}")
        apps.remember(id)
        page = str(page) if page and rec["kind"] == "web" else None
        is_open = rec["app_id"] in {w["app_id"] for w in wm.windows()}
        if is_open and not page and wm.focus(rec["app_id"]):
            return {"focused": True}
        res = apps.launch(rec, page)  # an app that is open gets the page through its second start
        if res is not True:
            raise RuntimeError(f"could not start {rec['name']}: {res}")
        if is_open:
            wm.focus(rec["app_id"])
        return {"started": True}

    def m_apps_recent(self, view=None):
        known = {a["id"] for a in apps.all_apps()}
        return [r for r in apps.recent() if r["id"] in known]

    def m_home_get(self, view=None):
        return load_home()

    def m_home_set(self, layout, view=None):
        save_home(layout)
        return True

    def m_home_reset(self, view=None):
        from .settings import DEFAULT_HOME
        save_home(DEFAULT_HOME)
        _notify_shell("reload")
        return True

    def m_open_url(self, url, view=None):
        if not str(url).startswith(("http://", "https://")):
            raise ValueError("only web links can be opened")
        return open_external(url)

    # ------------------------------------------------------------------ system
    def m_system_info(self, view=None):
        info = system.static_info()
        info["update"] = daemon.status("update")
        return info

    def m_system_stats(self, view=None):
        return system.stats()

    def m_system_plugged(self, view=None):
        return system.plugged_in()

    @threaded
    def m_net_status(self, view=None):
        return system.net_status()

    @threaded
    def m_net_wifi_list(self, rescan=False, view=None):
        return system.wifi_list(rescan)

    @threaded
    def m_net_wifi_connect(self, ssid, password=None, view=None):
        return system.wifi_connect(ssid, password)

    @threaded
    def m_net_wifi_radio(self, on, view=None):
        return system.wifi_radio(bool(on))

    @threaded
    def m_audio_get(self, view=None):
        return system.audio_get()

    @threaded
    def m_audio_set(self, volume=None, muted=None, view=None):
        return system.audio_set(volume, muted)

    @threaded
    def m_display_get(self, view=None):
        return {"outputs": system.outputs(), "backlight": system.backlight_get(), "casting": system.casting_available(),
                "cast_status": daemon.status("cast"), "can": system.display_can()}

    @threaded
    def m_display_set(self, name, mode=None, scale=None, view=None):
        return system.set_output(name, mode, scale)

    def m_display_cast(self, view=None):
        """Open the wireless display picker (Miracast and Chromecast)."""
        if not system.casting_available():
            raise RuntimeError("This version of JStarx can only show its picture over a cable")
        subprocess.Popen(["gnome-network-displays"], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    # ------------------------------------------------------------------ power + session
    @threaded
    def m_power_get(self, view=None):
        try:
            return daemon.starxd("power_get")
        except daemon.DaemonError:
            gov = system._read(f"{system.SYS}/devices/system/cpu/cpu0/cpufreq/scaling_governor")
            return {"profile": "balanced", "governor": gov or "unknown", "ai_247": False, "service": False}

    @threaded
    def m_power_set(self, profile, view=None):
        return daemon.starxd("power_set", profile=profile)

    @threaded
    def m_power_fan(self, mode, view=None):
        return daemon.starxd("fan_set", mode="max" if mode == "max" else "auto")

    @threaded
    def m_power_ai247(self, on, view=None):
        return daemon.starxd("ai247_set", on=bool(on))

    def m_session_action(self, action, view=None):
        cmds = {
            "reboot": ["systemctl", "reboot"],
            "poweroff": ["systemctl", "poweroff"],
            "logout": wm.logout_command(),
        }
        if action not in cmds:
            raise ValueError("unknown action")

        def work():
            wm.close_own_apps(self.app_id)  # they save what was typed or drawn last
            subprocess.Popen(cmds[action], start_new_session=True)
        threading.Thread(target=work, daemon=True).start()
        return True

    # ------------------------------------------------------------------ updates + repair (root services)
    def m_update_status(self, view=None):
        st = daemon.status("update")
        st["current"] = self._layer_version() or st.get("current") or {}  # the version this window runs from
        # the Jetson board image brings JStarx along inside the whole system: there is only one update to install
        st["with_system"] = os.environ.get("JSTARX_LAYER_FIXED") == "1"
        return st

    @staticmethod
    def _layer_version():
        try:
            with open(os.path.join(paths.LAYER, "layer.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    @threaded
    def m_update_check(self, view=None):
        return daemon.starxd("update_check", timeout=90)

    @threaded
    def m_update_apply(self, view=None):
        return daemon.starxd("update_apply", timeout=600)

    @threaded
    def m_update_rollback(self, view=None):
        return daemon.starxd("update_rollback", timeout=120)

    @threaded
    def m_update_config(self, auto=None, branch=None, view=None):
        if auto is not None:
            self.settings.set("updates.auto", bool(auto))
        if branch:
            self.settings.set("updates.branch", str(branch))
        return daemon.starxd("update_config", auto=self.settings.get("updates.auto"), branch=self.settings.get("updates.branch"))

    def m_repair_status(self, view=None):
        st = daemon.status("repair")
        st["settings_fixes"] = self.settings.fixes
        st["system"] = paths.has_system()
        st["with_system"] = os.environ.get("JSTARX_LAYER_FIXED") == "1"
        if st.get("uptime") is not None:  # at the start, when it checks, the clock of a Jetson can still be wrong
            st["time"] = timer.when(st["uptime"])
        return st

    @threaded
    def m_repair_run(self, mode="quick", view=None):
        self.settings.data = self.settings.load()  # re-check (and fix) the user's settings too
        res = daemon.starxd("repair_run", mode=mode, timeout=1800)
        if isinstance(res, dict):
            res["settings_fixes"] = self.settings.fixes
        return res

    @threaded
    def m_update_system_check(self, view=None):
        return daemon.starxd("system_update_check", timeout=60)

    @threaded
    def m_update_system_apply(self, view=None):
        return daemon.starxd("system_update_apply", timeout=30)

    def m_update_system_status(self, view=None):
        return daemon.status("sysupdate") if paths.has_system() else {"state": "unsupported"}

    @threaded
    def m_memory_info(self, view=None):
        return system.memory_details()

    @threaded
    def m_memory_free(self, view=None):
        return daemon.starxd("memory_free", timeout=120)

    @threaded
    def m_memory_saver(self, on=None, view=None):
        return daemon.starxd("memory_saver", on=on, timeout=20)

    @threaded
    def m_storage_folders(self, view=None):
        return system.home_folders()

    def m_system_zones(self, view=None):
        return {"now": system.time_zone(), "zones": system.time_zones(), "countries": system.zone_countries()}

    @threaded
    def m_storage_clean(self, view=None):
        return daemon.starxd("storage_clean", timeout=1800)

    def m_system_get(self, view=None):
        """The switches that starxd keeps as files, and who is signed in. autologin: None where JStarx does not decide
        about the log-in: that is greetd's job, which only the Wayland image uses. hostname: the name that was picked; it
        counts from the next start on, until then the computer is still called hostname_now. boot_screen: None where the
        system cannot switch it (os-22/boot-screen.sh writes the note)."""
        def note(name):
            try:
                with open(os.path.join(paths.STATE_SYSTEM, name)) as f:
                    return f.readline().strip()
            except OSError:
                return ""
        flags, now, screen = os.path.join(paths.STATE_SYSTEM, "flags"), socket.gethostname(), note("boot-screen").split(" ")[0]
        login = not os.path.exists(os.path.join(flags, "no-autologin")) if os.environ.get("WAYLAND_DISPLAY") else None
        return {"autologin": login, "ssh": os.path.exists(os.path.join(flags, "ssh")),
                "user": os.environ.get("USER") or os.path.basename(paths.HOME), "hostname": note("hostname") or now, "hostname_now": now,
                "boot_screen": screen not in ("off", "without") if screen else None}

    @threaded
    def m_system_set(self, key, value, view=None):
        if key not in ("timezone", "hostname", "autologin", "ssh", "boot_screen"):
            raise ValueError("unknown system setting")
        return daemon.starxd("system_set", key=key, value=value)

    @threaded
    def m_system_password(self, old, new, view=None):
        return daemon.starxd("password_set", timeout=60, old=old, new=new)

    # ------------------------------------------------------------------ per-app storage (notes, high scores...)
    def _appdata_path(self):
        safe = "".join(c for c in (self.app_id or "shell") if c.isalnum() or c in "-_")
        return os.path.join(paths.DATA, "appdata", f"{safe}.json")

    def m_appdata_get(self, key=None, view=None):
        data = read_kept(self._appdata_path())
        data = data if isinstance(data, dict) else {}
        return data.get(key) if key else data

    def m_appdata_set(self, key, value, view=None):
        data = self.m_appdata_get()
        data[str(key)] = value
        blob = json.dumps(data)
        if len(blob) > 5_000_000:
            raise ValueError("this app's saved data is too big (5 MB limit)")
        write_kept(self._appdata_path(), data)
        return True

    def m_clipboard_copy(self, text, view=None):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gdk, Gtk
        board = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        board.set_text(str(text), -1)
        board.store()  # stays there when the window is closed
        return True

    def m_files_save_image(self, name, data_url, view=None):
        import base64
        import re
        m = re.match(r"^data:image/png;base64,(.+)$", data_url or "")
        if not m:
            raise ValueError("not a PNG image")
        folder = os.path.join(paths.HOME, "Pictures")
        os.makedirs(folder, exist_ok=True)
        safe = " ".join("".join(c for c in name if c.isalnum() or c in " -_")[:60].split()) or "My drawing"
        path = os.path.join(folder, f"{safe}.png")
        n = 1
        while os.path.exists(path):
            n += 1
            path = os.path.join(folder, f"{safe} {n}.png")
        with open(path, "wb") as f:
            f.write(base64.b64decode(m.group(1)))
        return path

    # ------------------------------------------------------------------ the timer: Star Clock sets it, the island shows it
    def m_timer_get(self, view=None):
        return timer.get()

    def m_timer_set(self, state, left=0, total=0, label="", view=None):
        return timer.put(state, left, total, label)

    # ------------------------------------------------------------------ Star Store
    @threaded
    def m_store_catalog(self, refresh=False, view=None):
        """Every app of the store. `refresh` looks on GitHub first; `online` tells whether that worked."""
        from . import store
        online = store.refresh(REPO, self.settings.get("updates.branch")) if refresh else None
        return dict(store.catalog(), online=online)

    @threaded
    def m_store_install(self, id, view=None):
        from . import store
        progress = lambda text, pct=None: self.bridge.emit_threadsafe("store-progress", {"id": id, "text": text, "pct": pct})
        result = store.install(store.entry(id), store.bundled()[1], self.settings.get("updates.branch"), REPO, progress)
        self.bridge.emit_threadsafe("apps-changed", None)
        _notify_shell("apps-changed")
        return result

    @threaded
    def m_store_uninstall(self, id, view=None):
        from . import store
        gone = apps.find(id)
        result = store.uninstall(id)
        # its window goes too (politely: the app can still save), but never the window of another app with the same name:
        # everything that runs in the Terminal is called "foot"
        if gone and not any(a["app_id"] == gone["app_id"] for a in apps.all_apps()):
            wm.close_all(gone["app_id"])
        _notify_shell("apps-changed")
        return result

    # ------------------------------------------------------------------ AI (StarAI daemon)
    @threaded
    def m_ai_status(self, view=None):
        try:
            return daemon.starai("status")
        except daemon.DaemonError as e:
            st = daemon.status("ai")
            st.setdefault("jobs", [])
            st["offline"] = str(e)
            return st

    @threaded
    def m_ai_templates(self, view=None):
        return daemon.starai("templates")

    @threaded
    def m_ai_create(self, job, view=None):
        return daemon.starai("create", job=job)

    @threaded
    def m_ai_action(self, id, action, value=None, view=None):
        """pause, resume, stop or delete one job, or ("*", "thermal", value) for the heat at which jobs pause."""
        return daemon.starai("action", id=id, action=action, value=value, timeout=90)

    @threaded
    def m_ai_log(self, id, lines=200, view=None):
        return daemon.starai("log", id=id, lines=lines)

    # ------------------------------------------------------------------ Spark 1
    @threaded
    def m_spark_status(self, view=None):
        st = daemon.status("spark")
        try:
            with _LOCAL.open(paths.SPARK_URL + "/health", timeout=2) as r:
                st["engine"] = json.load(r).get("status", "ok")
        except Exception:
            st["engine"] = "offline"
            if not paths.has_system():  # JetPack has no engine for it
                st["state"] = "unsupported"
        return st

    @threaded
    def m_spark_download(self, url=None, view=None):
        return daemon.starxd("spark_download", url=url or self.settings.get("spark.model_url"), timeout=30)

    @threaded
    def m_spark_import(self, path, view=None):
        return daemon.starxd("spark_import", path=path, timeout=600)

    @threaded
    def m_spark_service(self, action, view=None):
        return daemon.starxd("spark_service", action=action, threads=self.settings.get("spark.threads"),
                             ctx=self.settings.get("spark.ctx"), fast=bool(self.settings.get("spark.fast")))

    # Talks are kept in one file, so the quick card and Spark's own window show the same ones.
    def _talks(self):
        path = os.path.join(paths.DATA, "appdata", "spark.json")
        data = read_kept(path)
        data = data if isinstance(data, dict) else {}
        if "talks" not in data:  # up to version 2 there was one long chat
            old = data.pop("chat", None)
            data["talks"] = [{"id": "first", "time": os.path.getmtime(path), "messages": old}] if old else []
        return path, data

    def m_spark_talks(self, view=None):
        """Every saved talk, the newest first: [{id, time, messages}]."""
        return sorted(self._talks()[1]["talks"], key=lambda t: t.get("time") or 0, reverse=True)

    def m_spark_keep(self, talk, view=None):
        """Save one talk. A talk without messages is thrown away."""
        path, data = self._talks()
        rest = [t for t in data["talks"] if t.get("id") != talk["id"]]
        words = [dict({"role": "assistant" if m.get("role") == "assistant" else "user", "content": str(m.get("content") or "")},
                      **({"cut": str(m["cut"])} if m.get("cut") else {})) for m in (talk.get("messages") or [])[-60:]]
        if words:
            rest.append({"id": str(talk["id"]), "time": talk.get("time") or time.time(), "messages": words})
        rest.sort(key=lambda t: t.get("time") or 0, reverse=True)
        data["talks"] = rest[:40]
        write_kept(path, data)
        return True

    def m_spark_chat(self, messages, view=None):
        """Stream an answer from Spark 1: 'spark-token' events, then one 'spark-done' that tells how it ended. When the last
        message is an answer that was cut off, Spark goes on with it.
          more   the answer is as long as one may be, but there is more to say
          broke  the engine went away in the middle of it
          error  there is no answer, and this is why
          away   there is no answer because the engine is not there: what its status file says"""
        req = f"r{int(time.time() * 1000)}"
        stop = threading.Event()
        self._spark_streams[req] = stop
        persona, ctx, said = self.settings.get("spark.personality"), int(self.settings.get("spark.ctx") or 2048), []

        def word(text):
            said.append(text)
            self.bridge.emit_threadsafe("spark-token", {"req": req, "text": text}, [view])

        def work():
            done, end = {"req": req, "error": None}, None
            try:
                end = ask_spark(messages, persona, ctx, stop, word)
            except urllib.error.HTTPError as e:
                if e.code != 503:  # (503: it is there, but still loads its model)
                    done["error"] = f"Spark 1 had a problem (error {e.code}). Try again in a moment."
            except (OSError, http.client.HTTPException):
                pass  # nobody answers, or not any more
            except Exception as e:
                done["error"] = str(e)
            if said:
                done.update(error=None, more=end == "length", broke=end is None and not stop.is_set())
            elif end is None and not done["error"] and not stop.is_set():
                done["away"] = daemon.status("spark")
            self.bridge.emit_threadsafe("spark-done", done, [view])
            self._spark_streams.pop(req, None)

        threading.Thread(target=work, daemon=True).start()
        return {"req": req}

    def m_spark_stop(self, req, view=None):
        ev = self._spark_streams.get(req)
        if ev:
            ev.set()
        return True


# requests to services on this Jetson never go through a proxy
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))

GAP = "\n[...]\n"  # what stands where something was left out


def fit_talk(messages, room):
    """The newest messages that fit into the model's memory (`room` in letters). Begins with a question. Of a message that
    is too long by itself the middle is left out: what somebody wants to know is at its beginning or at its end."""
    keep, room = [], max(400, room)
    for m in reversed(list(messages)):
        text = str(m.get("content") or "")
        if keep and len(text) > room:
            break
        if len(text) > room:
            half = (room - len(GAP)) // 2
            text = text[:half] + GAP + text[-half:]
        room -= len(text)
        keep.insert(0, {"role": "assistant" if m.get("role") == "assistant" else "user", "content": text})
    while len(keep) > 1 and keep[0]["role"] == "assistant":
        keep.pop(0)
    return keep


def ask_spark(messages, persona, ctx, stop, word):
    """Hand every piece of Spark's answer to word(). Returns how it ended: "stop" (that was all, or somebody pressed Stop),
    "length" (it may not get longer), or None (it broke off). Letters are only a guess at how much fits into its memory:
    when it is too much (code, other languages), less of the talk is sent."""
    longest = min(512, ctx // 3)
    room = (ctx - longest) * 3 - len(persona)
    for _try in range(4):
        talk = fit_talk(messages, room)
        body = {"messages": [{"role": "system", "content": persona}] + talk, "stream": True, "temperature": 0.7, "max_tokens": longest}
        try:
            return _spark_stream(body, stop, word)
        except urllib.error.HTTPError as e:
            try:
                why = json.loads(e.read().decode("utf-8", "replace"))["error"]
                much, fits = int(why["n_prompt_tokens"]), int(why["n_ctx"])
            except (ValueError, KeyError, TypeError, OSError):
                raise e
            letters = len(persona) + sum(len(m["content"]) for m in talk)
            room = int(letters * .85 * (fits - min(longest, fits // 3)) / max(1, much)) - len(persona)
    raise RuntimeError("This is more than Spark can remember. Settings, Spark lets it remember more.")


def _spark_stream(body, stop, word):
    """One question to Spark's engine (llama-server), see ask_spark()."""
    end = None
    rq = urllib.request.Request(paths.SPARK_URL + "/v1/chat/completions", data=json.dumps(body).encode(),
                                headers={"Content-Type": "application/json"})
    with _LOCAL.open(rq, timeout=300) as r:
        for raw in r:
            if stop.is_set():
                return "stop"
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
                if obj.get("error"):
                    e = obj["error"]
                    raise RuntimeError("Spark 1 had a problem: " + str(e.get("message", e) if isinstance(e, dict) else e)[:200])
                choice = (obj.get("choices") or [{}])[0]
                text = (choice.get("delta") or {}).get("content")
                end = choice.get("finish_reason") or end
            except (ValueError, AttributeError, TypeError, IndexError):
                continue  # not for us
            if text:
                word(text)
    return end


def _notify_shell(command):
    """Tell the running shell something changed (installed apps, settings...)."""
    import socket
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(2)
        s.connect(paths.SHELL_SOCKET)
        s.sendall((command + "\n").encode())
        s.close()
    except OSError:
        pass


def which(cmd):
    return shutil.which(cmd) is not None
