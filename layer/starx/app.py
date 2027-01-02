"""Window host for JStarx web apps (Settings, Star Store, AI Center, Spark, games, store apps).

Run with:  python3 -m starx.app <app-id> [page]
Each app is its own process and its own single-instance GTK application. Starting it again shows the
window that is open, on the page that was asked for (Settings: "wifi", "updates"...).
"""
import json
import os
import signal
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

try:  # the title bar is drawn with cairo (see _draw_header): GTK must know how to pass cairo contexts
    gi.require_foreign("cairo")
except ImportError:
    pass

from . import apps, paths, store  # noqa: E402
from .api import Api, _notify_shell  # noqa: E402
from .bridge import Bridge, FileWatch, add_fonts, add_page, screen_size, threaded, watch_screen  # noqa: E402

SIZES = {"settings": (1100, 740), "store": (1060, 740), "ai": (1120, 760), "spark": (760, 820),
         "snake": (980, 760), "dodge": (980, 760), "breaker": (980, 760)}

BAR, TAB, CUT = 40, 58, 14  # the title bar, how far its tab reaches down around the island, and its slanted sides

# The same colours as web/common/theme.css: bar = the cardboard folder, idle = a window that is not in front
PAPERS = {
    "white": {"ink": "#14181a", "paper": "#fbfbf7", "text": "#14181a", "bar": "#ecd3a0", "idle": "#e3e5dd", "muted": "#5d5a4c", "tape": "#14181a"},
    "night": {"ink": "#090c0d", "paper": "#262d30", "text": "#f4f5ef", "bar": "#3b372d", "idle": "#313a3d", "muted": "#b9b4a4", "tape": "#090c0d"},
}

CSS = """
window.starx-app, window.starx-app .starx-cover { background: %(paper)s; }
window.starx-app decoration { border-radius: 0; box-shadow: 0 0 0 2px %(ink)s, 7px 7px 0 2px rgba(6,20,18,.42); margin: 12px; }
/* openbox has no see-through shadows: an ink line around the window, and a lip of cardboard under it to grab with the mouse.
   Left, right and bottom line, then the lip: plain blocks. (One gradient with hard stops is drawn wrong at some heights.) */
window.starx-app.solid-csd decoration { background: %(ink)s; border: none; box-shadow: none; margin: 3px 3px 12px; padding: 0;
  background-size: 2px 100%%, 2px 100%%, 100%% 2px, 100%% 10px; background-position: 0 0, 100%% 0, 0 100%%, 0 100%%; background-repeat: no-repeat;
  background-image: linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(bar)s, %(bar)s); }
window.starx-app.solid-csd decoration:backdrop {
  background-image: linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(ink)s, %(ink)s), linear-gradient(%(idle)s, %(idle)s); }
/* GTK lets the title bar reach over the frame by a pixel */
window.starx-app.solid-csd headerbar:dir(ltr), window.starx-app.solid-csd headerbar:dir(rtl) { margin: 0; }
window.starx-app.maximized decoration, window.starx-app.fullscreen decoration { background-image: none; box-shadow: none; margin: 0; }
window.starx-app headerbar { background: none; background-image: none; border: none; border-radius: 0; box-shadow: none;
  min-height: %(bar_h)dpx; padding: 0 8px; }
window.starx-app headerbar .starx-title { font: 600 12.5pt "Barlow Semi Condensed", "DejaVu Sans Condensed", sans-serif;
  background: %(tape)s; color: #fbfbf7; padding: 0 12px 2px; min-height: 26px; }
window.starx-app headerbar .starx-sub { font: 600 12pt "Barlow Semi Condensed", "DejaVu Sans Condensed", sans-serif; color: %(muted)s; }
window.starx-app headerbar button.titlebutton { background: %(paper)s; background-image: none; color: %(text)s; border: 2px solid %(ink)s;
  border-radius: 0; box-shadow: none; min-width: 26px; min-height: 22px; margin: 0 0 0 6px; padding: 0; -gtk-icon-shadow: none; }
window.starx-app headerbar button.titlebutton:hover { background: #ffc52e; color: #14181a; }
window.starx-app headerbar button.titlebutton.close:hover { background: #d6402b; color: #ffffff; }
"""


def _rgb(colour):
    return [int(colour[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]


class AppApi(Api):
    def __init__(self, app_id, host):
        super().__init__(role="app", app_id=app_id)
        self.host = host
        self.installing = []  # what the Star Store is putting on the card right now

    def m_window_close(self, view=None):
        self.host.win.close()
        return True

    def m_window_minimize(self, view=None):
        self.host.win.iconify()
        return True

    def m_window_title(self, title, view=None):
        self.host.sub_label.set_text(str(title)[:80])
        return True

    def m_window_fullscreen(self, on=None, view=None):
        on = (not self.host.fullscreen) if on is None else bool(on)
        (self.host.win.fullscreen if on else self.host.win.unfullscreen)()
        self.host.fullscreen = on
        return on

    def m_app_info(self, view=None):
        return self.host.rec

    def m_app_drawn(self, view=None):
        """The page can be seen now (starx.js says so)."""
        self.host.uncover()
        return True

    def m_app_saved(self, view=None):
        """Everything is saved, the window can go (starx.js says so after "closing")."""
        self.host.end()
        return True

    @threaded
    def m_store_install(self, id, view=None):
        """An installation goes on when the window of the store is closed. Then a message tells how it ended."""
        rec, how = next((a["name"] for a in store.newest().get("apps", []) if a["id"] == id), id), "is installed"
        self.installing.append(id)
        try:
            return super().m_store_install(id)
        except Exception as e:
            how = f"could not be installed: {e}"
            raise
        finally:
            self.installing.remove(id)
            if self.host.closing:
                _notify_shell("notify " + json.dumps({"app": "Star Store", "summary": rec, "body": f"It {how}", "icon": "store"}))
            GLib.timeout_add(100, self.host.end)

    def m_shell_open(self, panel, data=None, view=None):
        _notify_shell(panel)
        return True


class AppHost:
    def __init__(self, app, rec, page=None):
        self.app, self.rec = app, rec
        self.fullscreen, self.tab, self.pulled = False, None, None
        self.closing, self.patience = False, None
        self.api = AppApi(rec["id"], self)
        self.bridge = Bridge(self.api)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        win = Gtk.ApplicationWindow(application=app)
        self.win = win
        win.get_style_context().add_class("starx-app")
        win.set_default_size(*SIZES.get(rec["id"], (1000, 720)))
        win.set_title(rec["name"])
        icon = self._icon_pixbuf(rec, 128)
        if icon:
            win.set_icon(icon)
        # The name is on the left and the buttons are on the right: the middle belongs to the island. In a
        # full window the bar has a tab that reaches down around it: a small drawing on top of the page.
        header = Gtk.HeaderBar(show_close_button=True)
        header.set_decoration_layout(":minimize,maximize,close")
        small = self._icon_pixbuf(rec, 26)
        if small:
            header.pack_start(Gtk.Image.new_from_pixbuf(small))
        self.title_label = Gtk.Label(label=rec["name"], xalign=0, valign=Gtk.Align.CENTER)
        self.title_label.get_style_context().add_class("starx-title")
        self.sub_label = Gtk.Label(label="", xalign=0)
        self.sub_label.get_style_context().add_class("starx-sub")
        header.pack_start(self.title_label)
        header.pack_start(self.sub_label)
        header.set_custom_title(Gtk.Box())
        header.connect("draw", self._draw_header)
        self.pull = Gtk.GestureDrag.new(win)  # a title bar gets no mouse events itself
        self.pull.connect("drag-begin", self._pull_begin)
        self.pull.connect("drag-update", self._pull_down)
        win.connect("button-press-event", self._double_click)
        win.connect("window-state-event", lambda *a: self._frame_changed())
        win.connect("notify::is-active", lambda *a: self._frame_changed())
        win.connect("delete-event", self._closing)
        win.set_titlebar(header)
        self.header = header
        self._paper_changed()
        self.island_w = 236
        os.makedirs(paths.RUNTIME, exist_ok=True)
        self._island_watch = FileWatch(paths.RUNTIME, ["island.json"], self._island_changed)
        self._island_changed()

        ctx = {"surface": "app", "app": {k: v for k, v in rec.items() if k != "exec"}, "role": "app", "page": page}
        self.view = self.bridge.make_view(os.path.relpath(rec["entry"], paths.WEB), lambda: dict(ctx, screen=screen_size()), lambda: self.paper["paper"])
        watch_screen(lambda size: self.bridge.emit("screen", {"screen": size}))
        self.tab = Gtk.DrawingArea(halign=Gtk.Align.CENTER, valign=Gtk.Align.START, no_show_all=True)
        self.tab.connect("draw", self._draw_tab)
        sheet = Gtk.Overlay()
        sheet.add(self.view)
        # An empty page looks broken, and the board needs some seconds to draw one: until then, the app's picture.
        self.cover = Gtk.EventBox()
        self.cover.get_style_context().add_class("starx-cover")
        picture = self._icon_pixbuf(rec, 160)
        self.cover.add(Gtk.Image.new_from_pixbuf(picture) if picture else Gtk.Label(label=rec["name"]))
        sheet.add_overlay(self.cover)
        GLib.timeout_add_seconds(20, self.uncover)
        sheet.add_overlay(self.tab)
        sheet.set_overlay_pass_through(self.tab, True)
        add_page(win, sheet)
        win.connect("key-press-event", self._on_key)
        win.show_all()
        self._watch = FileWatch(paths.CONFIG, ["settings.json"], self._settings_changed)

    def uncover(self):
        if self.cover:
            self.cover.destroy()
            self.cover = None
        return False

    def show(self, page=None):
        """The app was started again: bring its window to the front (and go to a page)."""
        self._stop_waiting()
        self.closing = False
        self.win.present()
        if page:
            self.bridge.emit("open-page", page)

    # ---------------------------------------------------------------- title bar
    def _paper_changed(self):
        self.paper = PAPERS.get(self.api.settings.get("appearance.paper"), PAPERS["white"])
        self.css.load_from_data((CSS % dict(self.paper, bar_h=BAR)).encode())
        self._frame_changed()

    def _closing(self, *_a):
        """The window goes at once, and the program when its page has saved what was typed or drawn last: a big drawing
        takes the board some seconds. A page that does not answer gets ten."""
        if not self.closing:
            self.closing = True
            self.win.hide()
            self.patience = GLib.timeout_add_seconds(10, self._no_answer)
            self.bridge.emit("closing")
        return True

    def _no_answer(self):
        self.patience = None
        self.end()
        return False

    def _stop_waiting(self):
        if self.patience:
            GLib.source_remove(self.patience)
            self.patience = None

    def end(self):
        """The window is closed and everything is saved: that is the end, unless something is still being installed."""
        if self.closing and not self.api.installing:
            self._stop_waiting()
            self.win.destroy()
        return False

    def _on_full_bar(self, y):
        """openbox cannot move a full window, so here it first becomes a small one when it is pulled down by its bar.
        labwc does that itself."""
        return y < self.header.get_allocated_height() and self._full() and "X11" in type(self.win.get_display()).__name__

    def _pull_begin(self, gesture, _x, y):
        # claimed at once: else GTK starts a move too, and openbox would stick to the full size
        gesture.set_state(Gtk.EventSequenceState.CLAIMED if self._on_full_bar(y) else Gtk.EventSequenceState.DENIED)

    def _double_click(self, _win, event):
        """GTK does this itself, but not for a press that was claimed."""
        if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS and event.button == Gdk.BUTTON_PRIMARY and self._on_full_bar(event.y):
            self.win.unmaximize()

    def _pull_down(self, gesture, dx, dy):
        if not self.pulled and self.win.drag_check_threshold(0, 0, int(dx), int(dy)):
            self.pulled = (gesture.get_start_point()[1] / max(1, self.win.get_allocated_width()), Gtk.get_current_event_time())
            self.win.unmaximize()
            GLib.timeout_add(60, self._pulled_down, [0])

    def _pulled_down(self, tries):
        """Once the window is small: put its bar under the mouse, as far along as it was on the long bar, and go on moving."""
        tries[0] += 1
        if self._full() and tries[0] < 20:  # openbox needs a moment to make it small
            return True
        (at, time), self.pulled = self.pulled, None
        mouse = self.win.get_display().get_default_seat().get_pointer()
        _window, _x, _y, held = self.win.get_window().get_device_position(mouse)
        _screen, x, y = mouse.get_position()
        if not self._full() and held & Gdk.ModifierType.BUTTON1_MASK:
            self.win.move(int(x - at * self.win.get_size()[0]), max(0, int(y - self.header.get_allocated_height() / 2)))
            self.win.begin_move_drag(Gdk.BUTTON_PRIMARY, x, y, time)
        return False

    def _island_changed(self):
        try:
            with open(os.path.join(paths.RUNTIME, "island.json")) as f:
                w = int(json.load(f).get("w") or 236)
        except (OSError, ValueError, TypeError, AttributeError):
            return
        if 120 <= w <= 600 and w != self.island_w:
            self.island_w = w
            self._frame_changed()

    def _full(self):
        """Is this a full window, with the island hanging over its bar?"""
        state = self.win.get_window().get_state() if self.win.get_window() else 0
        return bool(state & Gdk.WindowState.MAXIMIZED) and not state & Gdk.WindowState.FULLSCREEN

    def _frame_changed(self):
        self.header.queue_draw()
        if self.tab:
            self.tab.set_size_request(self.island_w + 24 + 2 * CUT, TAB - BAR)
            self.tab.set_visible(self._full())
            self.tab.queue_draw()

    def _bar_colour(self):
        return _rgb(self.paper["bar" if self.win.is_active() else "idle"])

    def _draw_header(self, widget, cr):
        """A strip of cardboard with an ink line under it. In a full window the line stops where the tab begins."""
        W, H = float(widget.get_allocated_width()), float(widget.get_allocated_height())
        cr.set_source_rgb(*self._bar_colour())
        cr.paint()
        cr.set_source_rgb(*_rgb(self.paper["ink"]))
        gap = self.island_w + 24 + 2 * CUT if self._full() else 0
        for x, w in ((0, (W - gap) / 2), ((W + gap) / 2, (W - gap) / 2)) if gap else ((0, W),):
            cr.rectangle(x, H - 2, w, 2)
        cr.fill()
        return False  # GTK draws the name and the buttons on top

    def _draw_tab(self, widget, cr):
        """The rest of the tab, over the top edge of the page."""
        W, H = float(widget.get_allocated_width()), float(widget.get_allocated_height())
        line = ((0, -1), (CUT, H - 1), (W - CUT, H - 1), (W, -1))
        for fill in (True, False):
            cr.move_to(*line[0])
            for x, y in line[1:]:
                cr.line_to(x, y)
            if fill:
                cr.close_path()
                cr.set_source_rgb(*self._bar_colour())
                cr.fill()
            else:
                cr.set_source_rgb(*_rgb(self.paper["ink"]))
                cr.set_line_width(2)
                cr.stroke()
        return True

    @staticmethod
    def _icon_pixbuf(rec, size):
        icon = (rec.get("icon") or "").replace("file://", "")
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_size(icon, size, size) if icon else None
        except GLib.Error:
            return None

    # ---------------------------------------------------------------- settings and keys
    def _settings_changed(self):
        self.api.settings.data = self.api.settings.load()
        self._paper_changed()
        self.bridge.emit("settings-changed", self.api.settings.get())

    def _on_key(self, _w, event):
        if event.keyval == Gdk.KEY_F11:
            self.api.m_window_fullscreen()
            return True
        if event.keyval in (Gdk.KEY_w, Gdk.KEY_q) and event.state & Gdk.ModifierType.CONTROL_MASK:
            self.win.close()
            return True
        return False


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if len(sys.argv) < 2:
        print("usage: python3 -m starx.app <app-id> [page]", file=sys.stderr)
        sys.exit(2)
    rec = apps.find(sys.argv[1])
    if not rec or rec["kind"] != "web":
        print(f"no JStarx web app called {sys.argv[1]}", file=sys.stderr)
        sys.exit(1)
    add_fonts()
    GLib.set_prgname(rec["app_id"])
    Gdk.set_program_class("JStarxApp")  # X11 window class: "<app id>.JStarxApp" (read by wm.py)
    GLib.set_application_name(rec["name"])
    app = Gtk.Application(application_id=rec["app_id"], flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    state = {}

    def started(a, command_line):
        args = command_line.get_arguments()[1:]
        page = args[0] if args else None
        if "host" in state:
            state["host"].show(page)
        else:
            state["host"] = AppHost(a, rec, page)
        return 0

    app.connect("command-line", started)
    sys.exit(app.run([sys.argv[0]] + sys.argv[2:3]))


if __name__ == "__main__":
    main()
