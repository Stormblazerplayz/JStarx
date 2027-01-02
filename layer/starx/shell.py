"""StarShell main process: the desk, the tool rail on the left, the island at the top, and the overlay
(every tool, start, controls, Spark, power, welcome). Run with:  python3 -m starx.shell
"""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

# gtk-layer-shell places the panels on Wayland (the JStarx SD card image). JetPack's X11 session
# has no layer shell: the same panels are normal X11 windows with panel hints (see Surface).
try:
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import GtkLayerShell  # noqa: E402
    if hasattr(GtkLayerShell, "is_supported"):
        LAYER_SHELL = bool(GtkLayerShell.is_supported())
    else:  # an old gtk-layer-shell: a Wayland session has it
        LAYER_SHELL = bool(os.environ.get("WAYLAND_DISPLAY"))
except (ValueError, ImportError):
    GtkLayerShell = None
    LAYER_SHELL = False

try:
    gi.require_version("GdkX11", "3.0")
    from gi.repository import GdkX11  # noqa: E402
except (ValueError, ImportError):
    GdkX11 = None

try:
    import cairo  # noqa: E402
    gi.require_foreign("cairo")
except Exception:  # input regions are optional
    cairo = None

from . import apps, daemon, look, paths, system, timer, wm  # noqa: E402
from .api import Api  # noqa: E402
from .bridge import Bridge, FileWatch, add_page, screen_size, threaded, watch_screen  # noqa: E402
from .notify import NotificationServer  # noqa: E402

if LAYER_SHELL:
    Edge, Layer, KB = GtkLayerShell.Edge, GtkLayerShell.Layer, GtkLayerShell.KeyboardMode
else:  # the same names as gtk-layer-shell, for the X11 fallback
    class Edge:
        TOP, BOTTOM, LEFT, RIGHT = "top", "bottom", "left", "right"

    class Layer:
        BACKGROUND, BOTTOM, TOP, OVERLAY = 0, 1, 2, 3

    class KB:
        NONE, EXCLUSIVE, ON_DEMAND = 0, 1, 2


# The island's window is as big as its biggest message; only the strip of tape in it is really there (its shape)
ISLAND_W, ISLAND_H = 620, 200
ISLAND_TAPE = ((ISLAND_W - 236) // 2, 7, 236, 38)
MATS = {"mat": "#1d5850", "blueprint": "#1d4b85", "plywood": "#d8ac71", "graph": "#f4f5ee", "slate": "#1f2528"}  # as in web/common/art.js


def _read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


class Surface:
    """One panel of the desktop: a borderless window with one web page in it.

    A panel can have a shape: a few rectangles that are really there. The island is as long as its tape,
    the rail has room for a name or a menu beside it, and a card in the overlay floats over the open
    windows. On X11 the window itself is cut to the shape (cheap: nothing to blend). On Wayland, and for
    the overlay, the window is see-through and only the shape gets painted. The page is always opaque:
    WebKit is not reliable when it has to be see-through itself."""

    def __init__(self, shell, name, page, layer, anchors, size=None, exclusive=0, keyboard=KB.NONE, shape=None, visible=True):
        self.shell, self.name = shell, name
        self.size, self.anchors, self.exclusive_px, self.keyboard = size, anchors, exclusive, keyboard
        self.shape = [tuple(r) for r in shape] if shape is not None else None
        self.place_at = None
        self.struts_told = [0] * 12
        self.leaving = None
        win = Gtk.Window(title=f"starx-{name}")
        self.win = win
        # the see-through visual has to be chosen before the window becomes a layer surface
        self.painted_shape = False
        if shape is not None and cairo is not None and (LAYER_SHELL or name == "overlay"):
            visual = win.get_screen().get_rgba_visual()
            if visual is not None:
                win.set_visual(visual)
                win.set_app_paintable(True)  # nothing is painted outside the page, so it stays see-through
                self.painted_shape = True
        if LAYER_SHELL:
            GtkLayerShell.init_for_window(win)
            GtkLayerShell.set_namespace(win, f"starx-{name}")
            GtkLayerShell.set_layer(win, layer)
            for edge in anchors:
                GtkLayerShell.set_anchor(win, edge, True)
            GtkLayerShell.set_exclusive_zone(win, exclusive)
            GtkLayerShell.set_keyboard_mode(win, keyboard)
            if name == "overlay":
                GtkLayerShell.set_margin(win, Edge.LEFT, self._left())
        else:
            self._x11_hints(win, name, anchors, size, shell.screen)
        if size:
            win.set_size_request(*size)
        self._look = None
        self.first_look()
        self.view = shell.bridge.make_view(page, lambda: {"surface": name, "screen": shell.screen, "rail": shell.rail, "role": "shell"}, self._colour)
        add_page(win, self.view)
        if shape is not None:  # the window is bigger than what one sees of it, so the page cannot know when the mouse leaves
            self.view.connect("enter-notify-event", self._mouse, "mouse-came")
            self.view.connect("leave-notify-event", self._mouse, "mouse-left")
        if self.painted_shape:
            self.view.connect("draw", self._clip_view)
        win.connect("realize", lambda *a: self._on_realize())
        win.connect("map-event", lambda *a: self._on_map())
        win.connect("window-state-event", self._on_state)
        win.connect("size-allocate", lambda w, alloc: self.place(alloc.width, alloc.height))
        if visible:
            win.show_all()

    def _mouse(self, _view, event, what):
        if event.detail != Gdk.NotifyType.INFERIOR:
            self.shell.bridge.emit(what, None, [self.view])
        return False

    def _colour(self):
        if self.name == "overlay":  # nothing of it shows before its page says where the card is
            return None
        return {"rail": "#c99b62", "island": "#14181a"}.get(self.name) or MATS.get(self.shell.api.settings.get("appearance.mat"), MATS["mat"])

    def first_look(self):
        """What the window shows for the moment until its page is drawn (the board needs a few seconds for it)."""
        look = self._colour()
        if self.painted_shape or not look:
            return
        if self.name == "desktop" and look == MATS["mat"]:
            look += f" url('file://{paths.ASSETS}/mat.png') repeat"  # the same mat as on the boot screen
        if self._look is None:
            self._look = Gtk.CssProvider()
            self.win.get_style_context().add_provider(self._look, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self._look.load_from_data(("window { background: %s; }" % look).encode())

    def _left(self):
        """The island and the overlay live beside the rail; the desk goes under it. (A rail that hides itself
        comes back for as long as a card is open.)"""
        return self.shell.rail[{"island": "zone", "overlay": "w"}[self.name]] if self.name in ("island", "overlay") else 0

    def place(self, w=None, h=None):
        """X11: put the window where it belongs (on Wayland the compositor does it from the anchors)."""
        if LAYER_SHELL:
            return
        W, H, left = self.shell.screen["width"], self.shell.screen["height"], self._left()
        w = w or self.win.get_allocated_width()
        h = h or self.win.get_allocated_height()
        x = left if Edge.LEFT in self.anchors else (W - w if Edge.RIGHT in self.anchors else left + (W - left - w) // 2)
        y = 0 if Edge.TOP in self.anchors else (H - h if Edge.BOTTOM in self.anchors else (H - h) // 2)
        if (x, y, w, h) != self.place_at:
            self.place_at = (x, y, w, h)
            self.win.move(x, y)
            self._update_struts()

    # ---------------------------------------------------------------- X11 (the board, JetPack): panels are normal windows
    def _x11_hints(self, win, name, anchors, size, screen):
        """Make a window act as a panel under an X11 window manager (openbox)."""
        win.set_decorated(False)
        # (not the desk: openbox gives the keyboard to it when the last window closes, but only if this is off)
        win.set_skip_taskbar_hint(name != "desktop")
        win.set_skip_pager_hint(True)
        W, H = screen["width"], screen["height"]
        if name == "desktop":
            win.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
            win.set_default_size(W, H)
        elif name == "overlay":  # beside the rail, takes the keyboard, above every window
            win.set_type_hint(Gdk.WindowTypeHint.NORMAL)
            win.set_keep_above(True)
            win.set_default_size(W - self._left(), H)
            win.move(self._left(), 0)
        else:  # rail and island: panels above the windows
            win.set_type_hint(Gdk.WindowTypeHint.DOCK)
            win.set_keep_above(True)
            win.set_default_size(*(size or (W, H)))

    def _on_map(self):
        self.place_at = None  # the window manager may have put it somewhere else
        self.place()
        return self.repaint()

    def _on_realize(self):
        self._apply_shape()
        if not LAYER_SHELL:
            self._update_struts()

    def _xid(self):
        gdk_win = self.win.get_window()
        if gdk_win is None or GdkX11 is None:
            return None
        return GdkX11.X11Window.get_xid(gdk_win)

    def struts(self):
        """Screen space this panel keeps free (EWMH): left, right, top, bottom, then the start and end of each."""
        W, H = self.shell.screen["width"], self.shell.screen["height"]
        px = max(0, int(self.exclusive_px or 0))
        out = [0] * 12
        if px and Edge.LEFT in self.anchors:
            out[0], out[4], out[5] = px, 0, H - 1
        elif px and Edge.BOTTOM in self.anchors:
            out[3], out[10], out[11] = px, 0, W - 1
        elif px and Edge.TOP in self.anchors:
            out[2], out[8], out[9] = px, 0, W - 1
        return out

    def _update_struts(self):
        """A panel that takes screen space (the rail) keeps maximized windows clear of it."""
        if LAYER_SHELL or not shutil.which("xprop"):
            return
        xid, values = self._xid(), self.struts()
        if not xid or values == self.struts_told:
            return
        self.struts_told = values
        try:
            for prop, vals in (("_NET_WM_STRUT_PARTIAL", values), ("_NET_WM_STRUT", values[:4])):
                subprocess.run(["xprop", "-id", str(xid), "-f", prop, "32c", "-set", prop, ", ".join(str(v) for v in vals)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=True)
        except (OSError, subprocess.SubprocessError):  # a slow card, right after the start: try again, else windows lie over the rail
            self.struts_told = None
            GLib.timeout_add_seconds(10, lambda: (self._update_struts(), False)[1])

    def focus(self):
        """X11 panels do not take the keyboard by themselves: give it to the overlay when it opens."""
        if not LAYER_SHELL and self.keyboard != KB.NONE and self.win.get_visible():
            self.win.present()

    def come(self):
        """Show a window that was away. Nothing of it shows before its page says where the card is."""
        if self.leaving or not self.win.get_visible():
            self.set_shape([])
        if self.leaving:  # openbox is just putting it away: take that back (focus() does the rest)
            GLib.source_remove(self.leaving)
            self.leaving = None
            self.win.get_window().deiconify()
        self.win.show_all()

    def go(self):
        """Take the window away. X11: openbox keeps a black window behind every see-through one. When ours went by itself,
        that one showed until openbox noticed: the whole screen blinked. So openbox minimizes the window first, because then
        its own frame goes first. After that the window goes for good: Alt+Tab also offers minimized ones."""
        if LAYER_SHELL or not self.win.get_visible():
            self.win.hide()
        elif not self.leaving:
            self.win.get_window().iconify()
            self.leaving = GLib.timeout_add(700, self._gone)  # in case that openbox says nothing

    def _on_state(self, _win, event):
        if self.leaving and event.new_window_state & Gdk.WindowState.ICONIFIED:
            GLib.source_remove(self.leaving)
            self.leaving = GLib.idle_add(self._gone)
        return False

    def _gone(self):
        self.leaving = None
        self.win.hide()
        return False

    def to_top(self):
        """X11: above the other panels (on Wayland their layers decide)."""
        if not LAYER_SHELL and self.win.get_window() is not None:
            self.win.get_window().raise_()
        return False

    # ---------------------------------------------------------------- shape
    def _clip_view(self, _view, cr):
        """Runs before the page is painted: only the shape gets painted."""
        if self.shape is not None:
            for x, y, w, h in self.shape or [(0, 0, 0, 0)]:
                cr.rectangle(x, y, w, h)
            cr.clip()
        return False

    def set_shape(self, rects):
        """rects: [{x, y, w, h}], [] for nothing yet, None for the whole window."""
        shape = None if rects is None else [(int(round(r["x"])), int(round(r["y"])), max(1, int(round(r["w"]))), max(1, int(round(r["h"]))))
                                            for r in rects]
        if shape != self.shape:
            self.shape = shape
            self._apply_shape()

    def _apply_shape(self):
        if cairo is None:
            return
        region = cairo.Region([cairo.RectangleInt(*r) for r in self.shape]) if self.shape else None
        if self.name != "overlay":  # a click beside a card in the overlay closes it; elsewhere it reaches the window below
            self.win.input_shape_combine_region(region)
        if self.painted_shape:
            self.win.queue_draw()
        elif not LAYER_SHELL and self.name != "overlay":
            self.win.shape_combine_region(region)

    def repaint(self):
        from .bridge import run_js
        for delay in (80, 400):
            GLib.timeout_add(delay, lambda: (run_js(self.view, "window.StarX && StarX.repaint()"), False)[1])
        return False

    def resize(self, w, h):
        self.size = (int(w), int(h))
        self.win.set_size_request(*self.size)
        self.win.resize(*self.size)

    def exclusive(self, px):
        self.exclusive_px = int(px)
        if LAYER_SHELL:
            GtkLayerShell.set_exclusive_zone(self.win, self.exclusive_px)
        else:
            self._update_struts()

    def follow(self):
        """The rail got wider, narrower or hides itself, or the screen has another size: go along with it."""
        if LAYER_SHELL:
            if self.name == "overlay":
                GtkLayerShell.set_margin(self.win, Edge.LEFT, self._left())
            return
        if self.name in ("desktop", "overlay"):
            self.win.resize(self.shell.screen["width"] - self._left(), self.shell.screen["height"])
        self.place()


class ShellApi(Api):
    def __init__(self, shell):
        super().__init__(role="shell")
        self.shell = shell
        self.clicks = 0

    # panels in the overlay
    def m_shell_open(self, panel, data=None, view=None):
        self.shell.toggle_overlay(panel, data)
        return True

    def m_shell_close(self, turn=None, view=None):
        """turn: which card the page has put away. When another one was opened in that moment, it stays."""
        if turn in (None, self.shell.overlay_turn):
            self.shell.close_overlay()
        return True

    def m_shell_shape(self, rects=None, rest=False, view=None):
        """A page says which parts of its window are really there. rest: this is how the island looks most of the time."""
        s = self.shell.surface_of(view)
        if s:
            s.set_shape(rects)
            if s.name == "island" and rest and rects:
                self.shell.island_moved(rects[0])
        return True

    def m_shell_ping(self, view=None):
        """There and back: when the answer arrives, everything that the page painted before has reached its window."""
        return True

    def m_shell_hush(self, view=None):
        """Take away the hint ("Browse the web.") that is on the screen or about to come."""
        if view is not None:
            view.set_has_tooltip(False)
        return True

    def m_shell_state(self, view=None):
        return self.shell.state()

    def m_shell_ready(self, view=None):
        self.shell.surface_ready(view)
        return True

    def m_shell_seen(self, view=None):
        """Somebody clicked a button. After a few of them, note the number of this start of the computer: the
        next start then knows that the desktop was visible (os-22/boot-screen.sh reads the note)."""
        self.clicks += 1
        if self.clicks == 5:
            try:
                with open("/proc/sys/kernel/random/boot_id") as f, open(os.path.join(paths.DATA, "seen"), "w") as out:
                    out.write(f.read())
            except OSError as e:
                print("could not note that the desktop is visible:", e)

    # windows
    def m_windows_list(self, view=None):
        return self.shell.windows

    def m_windows_focus(self, app_id, view=None):
        return wm.focus(app_id)

    def m_windows_close(self, app_id, view=None):
        return wm.close(app_id)

    def m_apps_launch(self, id, page=None, view=None):
        res = super().m_apps_launch(id, page)
        self.shell.watch_launch(id)
        if self.shell.overlay_panel:  # started from the rail while a card is open
            self.shell.ask_overlay_to_close()
        return res

    @threaded
    def m_audio_set(self, volume=None, muted=None, view=None):
        res = system.audio_set(volume, muted)
        self.bridge.emit_threadsafe("audio", res)  # the desk shows the volume too
        return res

    # notifications
    def m_notifications_list(self, view=None):
        return self.shell.notes.listed()

    def m_notifications_dismiss(self, id, view=None):
        self.shell.notes.close(int(id))
        return True

    def m_notifications_action(self, id, key, view=None):
        note = next((n for n in self.shell.notes.history if n["id"] == int(id)), None)
        if note and note.get("own"):  # one of our own messages: the button does something here
            self.shell.notes.close(int(id))
            if key == "restart":
                return self.m_session_action("reboot")
            if key.startswith("open:"):
                return self.m_apps_launch(*key[5:].split("/", 1))
            if key.startswith("timer:"):
                t = timer.get()
                if t["state"] == "over":  # not when a new timer is running already
                    timer.put("running" if key == "timer:again" else "off", t["total"], t["total"], t["label"])
            return True
        self.shell.notes.invoke(int(id), key)
        return True

    def m_notifications_clear(self, view=None):
        self.shell.notes.clear()
        return True


class Shell:
    PANELS = ("launchpad", "start", "control", "spark", "power", "welcome")

    def __init__(self):
        self.screen = screen_size()
        if self.screen is None:
            print("StarShell needs a screen", file=sys.stderr)
            sys.exit(1)
        self.api = ShellApi(self)
        self.bridge = Bridge(self.api)
        self.windows = []
        self.idle = False
        self.ready_views = set()
        self.launching = {}
        self.status_cache = {}
        self.started = time.time()
        self.overlay_panel = None
        self._pending_overlay = None
        self.overlay_turn, self.overlay_since = 0, 0.0  # how many cards were opened, and when the last one
        self._island_shape = None
        self.rail = self._rail()

        self.notes = NotificationServer(self._on_note, lambda nid: self.bridge.emit("notification-closed", nid))

        H = self.screen["height"]
        everywhere = [Edge.TOP, Edge.BOTTOM, Edge.LEFT, Edge.RIGHT]
        self.surfaces = {
            "desktop": Surface(self, "desktop", "shell/desktop.html", Layer.BACKGROUND, everywhere, exclusive=-1, keyboard=KB.ON_DEMAND),
            # the rail: a board of tools along the left edge, with room beside it for a name or a menu
            "rail": Surface(self, "rail", "shell/rail.html", Layer.TOP, [Edge.LEFT, Edge.TOP, Edge.BOTTOM], size=(self._rail_width(), H),
                            exclusive=self.rail["zone"], shape=[(0, 0, self.rail["w"], H)]),
            # the island floats over the windows: it reserves no space, and their title bars step around it
            "island": Surface(self, "island", "shell/island.html", Layer.TOP, [Edge.TOP], size=(ISLAND_W, ISLAND_H), shape=[ISLAND_TAPE]),
            "overlay": Surface(self, "overlay", "shell/overlay.html", Layer.OVERLAY, everywhere, exclusive=-1, keyboard=KB.EXCLUSIVE,
                               shape=[], visible=False),
        }
        self.surfaces["overlay"].win.realize()
        watch_screen(self._screen_changed)

        self._watches = [
            FileWatch(paths.CONFIG, ["settings.json"], self._settings_changed),
            FileWatch(paths.USER_APPS, None, lambda: self.bridge.emit("apps-changed")),
            FileWatch(paths.DATA, ["nix-apps.json"], lambda: self.bridge.emit("apps-changed")),
        ]
        self._watches.append(FileWatch(paths.RUNTIME, ["cast.json"], self._status_changed, delay_ms=300))
        self._watches.append(FileWatch(paths.RUNTIME, [timer.NAME], self._timer_changed, delay_ms=40))
        self._timer_end = None
        self._timer_changed()
        if os.path.isdir(paths.RUN_SYSTEM):
            self._watches.append(FileWatch(paths.RUN_SYSTEM, None, self._status_changed, delay_ms=300))
        self._status_changed(initial=True)
        self._paper_changed()

        self.net = {}
        self._watch_network()

        self._start_socket()
        self.idle_proc = None
        self.idle_cfg = None
        self._start_idle()
        if os.environ.get("STARX_SAFE_MODE") == "1":
            GLib.timeout_add(3000, lambda: (self.notify("Safe mode", "JStarx had a problem and is repairing itself.", icon="shield",
                                                        actions=[("open:settings/repair", "See what happened")]), False)[1])
        GLib.timeout_add_seconds(3, self._poll_windows)
        GLib.timeout_add_seconds(20, self._report_health)
        GLib.timeout_add(2500, self._maybe_welcome)
        GLib.timeout_add(7000, self._tell_undone)

    # ---------------------------------------------------------------- the rail
    def _rail(self):
        """How wide the rail is (w), how much room windows leave for it (zone), and the scale of this screen (fit).

        The same rule as StarX.fit in web/common/starx.js: 1 on a 1920x1080 screen, less on a smaller one."""
        fit = max(0.78, min(1.7, min(self.screen["width"] / 1920.0, self.screen["height"] / 1080.0)))
        w = int(round((int(self.api.settings.get("dock.size")) + 28) * fit))
        return {"w": w, "zone": 0 if self.api.settings.get("dock.autohide") else w, "fit": round(fit, 3)}

    def _rail_width(self):
        return self.rail["w"] + int(round(320 * self.rail["fit"]))  # room for a name or a menu beside the tools

    def _place_all(self):
        """The rail or the screen has another size: every panel goes to its new place."""
        self.rail = self._rail()
        self.surfaces["rail"].resize(self._rail_width(), self.screen["height"])
        self.surfaces["rail"].exclusive(self.rail["zone"])
        for s in self.surfaces.values():
            s.follow()

    def _screen_changed(self, size):
        self.screen = size
        self._place_all()
        self.bridge.emit("screen", {"screen": size, "rail": self.rail})

    def surface_of(self, view):
        return next((s for s in self.surfaces.values() if s.view is view), None)

    # ---------------------------------------------------------------- resting
    def _start_idle(self):
        """Screen power saving: after a while the shell rests and the screen turns off."""
        dim = int(self.api.settings.get("power.dim_min"))
        off = int(self.api.settings.get("power.screen_off_min"))
        if (dim, off) == self.idle_cfg and (self.idle_proc is None or self.idle_proc.poll() is None):
            return
        self.idle_cfg = (dim, off)
        if self.idle_proc and self.idle_proc.poll() is None:
            self.idle_proc.terminate()
        self.idle_proc = None
        # swayidle only works on Wayland, and can be installed without being useful (the Jetson board image)
        if not LAYER_SHELL or not shutil.which("swayidle"):
            self._x11_screen_off(off)
            return
        ctl = shutil.which("starx-ctl") or "starx-ctl"
        args = ["swayidle", "-w"]
        if dim:
            args += ["timeout", str(dim * 60), f"{ctl} idle on", "resume", f"{ctl} idle off"]
        if off:
            args += ["timeout", str(off * 60), "wlopm --off '*'", "resume", "wlopm --on '*'"]
        if len(args) > 2:
            self.idle_proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _x11_screen_off(self, minutes):
        """X11: turn the screen off after a number of minutes without input (never if 0)."""
        if LAYER_SHELL or not shutil.which("xset"):
            return
        if minutes:
            cmds = [["xset", "s", "off"], ["xset", "+dpms"], ["xset", "dpms", "0", "0", str(int(minutes) * 60)]]
        else:
            cmds = [["xset", "s", "off"], ["xset", "-dpms"]]
        for cmd in cmds:
            try:
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                return

    def _maybe_welcome(self):
        if not self.api.settings.get("welcome_done") and os.environ.get("STARX_NO_WELCOME") != "1":
            self.open_overlay("welcome")
        elif not self.overlay_panel and not wm.windows():
            self.surfaces["desktop"].focus()  # so that typing finds a tool right from the start
        return False

    # ---------------------------------------------------------------- settings
    def _settings_changed(self):
        self.api.settings.data = self.api.settings.load()
        self._start_idle()
        if self._rail() != self.rail:
            self._place_all()
            self.bridge.emit("rail", self.rail)
        self._paper_changed()
        self.surfaces["desktop"].first_look()
        self.bridge.emit("settings-changed", self.api.settings.get())

    def _paper_changed(self):
        """Window borders and GTK programs follow the paper chosen in Settings."""
        threading.Thread(target=look.apply, args=(self.api.settings.get("appearance.paper"),), daemon=True).start()

    # ---------------------------------------------------------------- overlay
    def open_overlay(self, panel, data=None):
        ov = self.surfaces["overlay"]
        if panel not in self.PANELS:
            return
        if id(ov.view) not in self.ready_views:
            # the overlay page is still loading (slow start): open the panel as soon as it is ready
            self._pending_overlay = (panel, data)
            return
        self.overlay_panel = panel
        self.overlay_turn += 1
        self.overlay_since = time.monotonic()
        ov.come()
        ov.place()
        ov.focus()
        ov.repaint()
        self.bridge.emit("overlay-open", {"panel": panel, "data": data, "turn": self.overlay_turn}, [ov.view])
        self.bridge.emit("overlay-state", {"panel": panel})
        for delay in (60, 300):  # the island stays on top: its messages must not hide behind a card
            GLib.timeout_add(delay, self.surfaces["island"].to_top)

    def close_overlay(self):
        self._pending_overlay = None
        self.overlay_panel = None
        self.surfaces["overlay"].go()
        self.bridge.emit("overlay-state", {"panel": None})

    def ask_overlay_to_close(self):
        """Let the page put its card away (it calls shell.close when that is done)."""
        self.bridge.emit("overlay-close-request", None, [self.surfaces["overlay"].view])

    def toggle_overlay(self, panel, data=None):
        if self.overlay_panel != panel or (isinstance(data, dict) and data.get("q")):
            self.open_overlay(panel, data)
        elif time.monotonic() - self.overlay_since > .4:  # the second click of a double click is no wish to close it again
            self.ask_overlay_to_close()

    # ---------------------------------------------------------------- notifications
    def _on_note(self, note):
        if self.api.settings.get("island.dnd") and note.get("urgency", 1) < 2:
            self.bridge.emit("notification-silent", note)
            return
        self.bridge.emit("notification", note)

    def notify(self, summary, body="", app="JStarx", icon="jstarx", actions=(), urgent=False):
        """One of our own messages. actions: [(key, label)], handled in ShellApi.m_notifications_action.
        An urgent one stays until somebody clicks it, and also comes while messages are off."""
        return self.notes.add({"app": app, "summary": summary, "body": body, "icon": icon, "urgency": 2 if urgent else 1, "own": True,
                               "actions": [{"key": k, "label": label} for k, label in actions]})

    # ---------------------------------------------------------------- the timer
    def _timer_changed(self):
        t = timer.get()
        if self._timer_end:
            GLib.source_remove(self._timer_end)
            self._timer_end = None
        if t["state"] == "running":
            self._timer_end = GLib.timeout_add(max(1, int(t["left"] * 1000) + 15), self._timer_over)
        self.bridge.emit("timer", t)

    def _timer_over(self):
        self._timer_end = None
        t = timer.get()
        if t["state"] == "running" and t["left"] > 0.05:  # it got more time a moment ago
            self._timer_changed()
        elif t["state"] == "running":
            timer.put("over", 0, t["total"], t["label"])
            self.notify(t["label"] or "Time is up", f"Your timer of {timer.words(t['total'])} is over.", app="Star Clock", icon="clock",
                        actions=[("timer:stop", "Stop"), ("timer:again", "Once more")], urgent=True)
        return False

    # ---------------------------------------------------------------- system status files
    def _status_changed(self, initial=False):
        changed = {}
        for name in ("ai", "update", "sysupdate", "repair", "power", "spark", "cast"):
            st = _read_json(os.path.join(paths.RUNTIME, "cast.json")) if name == "cast" else daemon.status(name)
            if st != self.status_cache.get(name):
                old = self.status_cache.get(name)
                self.status_cache[name] = st
                changed[name] = st
                if not initial:
                    self._status_note(name, old or {}, st)
        if changed:
            self.bridge.emit("status", changed)

    def _tell_undone(self):
        """A new version of the system that did not work was taken back while starting: say so, once."""
        undone, told = daemon.status("repair").get("undone"), os.path.join(paths.DATA, "undone")
        try:
            with open(told) as f:
                before = f.read().strip()
        except OSError:
            before = ""
        if undone and undone != before:
            self.notify("JStarx went back one version", "The newest one did not work here. Your files are all still there.", icon="shield",
                        actions=[("open:settings/updates", "See more")])
            try:
                with open(told, "w") as f:
                    f.write(undone)
            except OSError as e:
                print("could not note that the message was shown:", e)
        return False

    def _status_note(self, name, old, new):
        def became(state):
            return new.get("state") == state and old.get("state") != state

        if name == "update" and became("updated"):
            self.notify("JStarx updated", f"This is version {new.get('version', '?')}. Open your apps again to use it.", icon="refresh")
        elif name == "update" and became("rolled-back"):
            self.notify("Update undone", "The new version had a problem, so JStarx went back to the one that works.", icon="shield")
        elif name == "sysupdate" and became("ready"):
            self.notify("Update installed", "Restart the Jetson to finish it.", icon="refresh",
                        actions=[("restart", "Restart now"), ("later", "Later")])
        elif name == "repair" and new.get("time") != old.get("time") and new.get("fixed"):
            n = len(new["fixed"])
            self.notify("JStarx repaired itself", f"{n} problem{'' if n == 1 else 's'} fixed.", icon="shield",
                        actions=[("open:settings/repair", "See what")])
        elif name == "ai":
            before = {j["id"]: j.get("state") for j in old.get("jobs", [])}
            for j in new.get("jobs", []):
                words = {"finished": "AI job finished", "failed": "AI job stopped with an error"}.get(j.get("state"))
                if words and before.get(j["id"], j["state"]) != j["state"]:  # (not for old jobs, when the list appears after a start)
                    self.notify(words, j.get("name", "Job"), app="AI Center", icon="chip", actions=[("open:ai", "Open AI Center")])
        elif name == "cast" and became("casting"):
            self.notify("Showing JStarx on " + new.get("device", "a wireless display"), "No screen was plugged in, so JStarx found one on Wi-Fi.",
                        app="StarCast", icon="display")
        elif name == "spark" and became("ready"):
            self.notify("Spark 1 is ready", "Your assistant's model is installed. Say hi!", app="Spark", icon="sparkle",
                        actions=[("open:spark", "Say hi")])

    # ---------------------------------------------------------------- network
    def _watch_network(self):
        """One look at the network for all pages: when NetworkManager says something changed, and once a minute."""
        self._net_busy = False
        self._net_timer = None
        try:
            self._system_bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self._system_bus.signal_subscribe("org.freedesktop.NetworkManager", "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                              "/org/freedesktop/NetworkManager", None, Gio.DBusSignalFlags.NONE, lambda *a: self._net_soon())
        except GLib.Error:
            pass  # no system bus (a test run): the clock below is enough
        GLib.timeout_add_seconds(60, lambda: (None if self.idle else self._net_refresh(), True)[1])
        self._net_refresh()

    def _net_soon(self):
        if self._net_timer is None:  # several changes come together: look once
            self._net_timer = GLib.timeout_add(700, self._net_refresh)

    def _net_refresh(self):
        self._net_timer = None
        if self._net_busy:
            return False
        self._net_busy = True

        def look():
            try:
                st = system.net_status()
            except Exception:
                st = {}
            GLib.idle_add(self._net_done, st)
        threading.Thread(target=look, daemon=True).start()
        return False

    def _net_done(self, st):
        self._net_busy = False
        if st != self.net:
            self.net = st
            self.bridge.emit("net", st)
        return False

    # ---------------------------------------------------------------- windows
    def _poll_windows(self):
        if not self.idle:
            self._refresh_windows()
        return True

    def _refresh_windows(self):
        wins = wm.windows()
        if wins != self.windows:
            self.windows = wins
            self.bridge.emit("windows", wins)
            open_ids = {w["app_id"] for w in wins}
            for aid, rec_app_id in list(self.launching.items()):
                if rec_app_id in open_ids:
                    self.launching.pop(aid, None)
                    self.bridge.emit("launched", aid)
        return False

    def watch_launch(self, app_id):
        rec = apps.find(app_id)
        if not rec:
            return
        self.launching[app_id] = rec["app_id"]
        self.bridge.emit("launching", app_id)
        deadline = time.time() + 10

        def fast():
            self._refresh_windows()
            if app_id not in self.launching:
                return False
            if time.time() > deadline or rec["app_id"] in {w["app_id"] for w in self.windows}:
                self.launching.pop(app_id, None)
                self.bridge.emit("launched", app_id)
                return False
            return True
        GLib.timeout_add(500, fast)

    # ---------------------------------------------------------------- the island
    def island_moved(self, r):
        """Tell app windows how wide the strip of tape is, so their title bars can step around it."""
        shape = {"x": self.rail["zone"] + round((self.screen["width"] - self.rail["zone"] - ISLAND_W) / 2 + float(r["x"])),
                 "y": round(float(r["y"])), "w": round(float(r["w"])), "h": round(float(r["h"]))}
        if shape == self._island_shape:
            return
        self._island_shape = shape
        try:
            from .settings import atomic_write_json
            atomic_write_json(os.path.join(paths.RUNTIME, "island.json"), shape)
        except OSError:
            pass

    # ---------------------------------------------------------------- health (used by auto-repair)
    def surface_ready(self, view):
        self.ready_views.add(id(view))
        ov = getattr(self, "surfaces", {}).get("overlay")
        if ov is None or view is not ov.view:
            return
        if self._pending_overlay:
            panel, data = self._pending_overlay
            self._pending_overlay = None
            self.open_overlay(panel, data)
        elif self.overlay_panel:  # a new page after a crash: the card went with the old one, so its window has to go too
            self.close_overlay()

    def _report_health(self):
        """Tell the system that the desk is there. Repair and updates wait for it, so ask again until it is."""
        healthy = len(self.ready_views) >= 3
        state = {"healthy": healthy, "pid": os.getpid(), "time": time.time(), "surfaces": len(self.ready_views)}
        try:
            os.makedirs(paths.RUNTIME, exist_ok=True)
            with open(paths.HEALTH_FILE, "w") as f:
                json.dump(state, f)
        except OSError:
            pass
        if healthy:
            threading.Thread(target=self._tell_healthy, daemon=True).start()
        return not healthy

    def _tell_healthy(self):
        """In a thread of its own: writing it down can take a slow card a while, and the desk must not wait for that."""
        while True:
            try:
                return daemon.starxd("session_healthy", timeout=60)
            except daemon.DaemonError:
                time.sleep(20)

    def state(self):
        return {"screen": self.screen, "rail": self.rail, "windows": self.windows, "notifications": self.notes.listed(),
                "status": self.status_cache, "overlay": self.overlay_panel, "idle": self.idle, "net": self.net}

    # ---------------------------------------------------------------- control socket (starx-ctl)
    def _start_socket(self):
        """Without it the keys for Start and the volume do nothing, but everything else works: no reason to have no desk."""
        try:
            os.makedirs(paths.RUNTIME, exist_ok=True)
            if os.path.lexists(paths.SHELL_SOCKET):
                os.unlink(paths.SHELL_SOCKET)
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.bind(paths.SHELL_SOCKET)
            os.chmod(paths.SHELL_SOCKET, 0o600)
            self.sock.listen(8)
        except OSError as e:
            print("control socket:", repr(e), flush=True)
            GLib.timeout_add_seconds(20, self._start_socket)
            return False
        self.sock.setblocking(False)
        GLib.io_add_watch(self.sock.fileno(), GLib.IO_IN, self._accept)
        return False

    def _accept(self, *_):
        try:
            conn, _ = self.sock.accept()
            with conn:
                conn.settimeout(2)
                data = conn.recv(65536).decode("utf-8", "replace").strip()
                conn.sendall((json.dumps(self.command(data)) + "\n").encode())
        except Exception as e:  # never stop listening because of one odd message: the keys of the desktop come this way too
            print("control socket:", repr(e))
        return True

    def command(self, line):
        cmd, _, arg = line.partition(" ")
        if cmd in self.PANELS:
            self.toggle_overlay(cmd, arg or None)
        elif cmd == "close":
            self.ask_overlay_to_close()
        elif cmd == "osd":
            self.bridge.emit("osd", {"kind": arg})  # the island shows it, the desk updates its number
        elif cmd == "apps-changed":
            self.bridge.emit("apps-changed")
        elif cmd == "reload":
            for s in self.surfaces.values():
                self.bridge.load(s.view)
        elif cmd == "idle":
            self.idle = arg.strip() == "on"
            self.bridge.emit("idle", self.idle)
            if not self.idle:
                self._net_refresh()
        elif cmd == "notify":
            try:
                n = json.loads(arg)
                text = {k: str(n.get(k, other)) for k, other in (("summary", ""), ("body", ""), ("app", "JStarx"), ("icon", "jstarx"))}
            except (ValueError, AttributeError):
                return {"ok": False, "error": "a message looks like this: {\"summary\": \"Hello\"}"}
            self.notify(urgent=bool(n.get("urgent")), **text)
        elif cmd == "health":
            return {"ok": True, "healthy": len(self.ready_views) >= 3, "uptime": time.time() - self.started}
        elif cmd == "state":
            return {"ok": True, "overlay": self.overlay_panel, "pending": (self._pending_overlay or [None])[0],
                    "surfaces": len(self.ready_views), "idle": self.idle, "layer": os.environ.get("JSTARX_LAYER"),
                    "safe_mode": os.environ.get("STARX_SAFE_MODE") == "1"}
        elif cmd == "js" and os.environ.get("STARX_TEST") == "1":
            surface, _, code = arg.partition(" ")
            s = self.surfaces.get(surface)
            if not s:
                return {"ok": False, "error": "no such surface"}
            from .bridge import run_js
            run_js(s.view, code)
        elif cmd == "launch":  # "launch settings", or one page of it: "launch settings wifi"
            app_id, _, page = arg.strip().partition(" ")
            try:
                self.api.m_apps_launch(app_id, page.strip() or None)
            except Exception as e:
                return {"ok": False, "error": str(e)}
        else:
            return {"ok": False, "error": f"unknown command {cmd}"}
        return {"ok": True}


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    Shell()
    Gtk.main()


if __name__ == "__main__":
    main()
