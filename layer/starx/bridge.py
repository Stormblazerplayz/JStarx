"""WebKit views + the JS <-> Python bridge used by the shell and all JStarx apps."""
import ctypes
import json
import os
import subprocess
import threading
import traceback

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
try:
    gi.require_version("WebKit2", "4.1")
except ValueError:  # Ubuntu 18.04 (JetPack 4.6.1) only has WebKit2GTK 4.0
    gi.require_version("WebKit2", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, WebKit2  # noqa: E402

from . import paths  # noqa: E402

DEV = os.environ.get("STARX_DEVTOOLS") == "1"


def _js_literal(obj):
    return json.dumps(obj, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def run_js(view, script):
    try:
        view.evaluate_javascript(script, -1, None, None, None, None, None)
    except (AttributeError, TypeError):
        view.run_javascript(script, None, None, None)


def open_external(url):
    """Links to the internet open in Firefox, never inside a shell surface."""
    for cmd in (["firefox", "--new-tab", url], ["xdg-open", url]):
        try:
            subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except OSError:
            continue
    return False


# Hover tips and the lists of choices are drawn by GTK, not by the page: a strip of black tape, and a sheet of paper.
# The list of a <select> is a tree view in a plain frame.
POPUPS = """
tooltip, tooltip.background, .tooltip { background: #14181a; background-image: none; border: none; border-radius: 0; box-shadow: none; }
tooltip label { color: #fbfbf7; font: 600 11.5pt "Barlow Semi Condensed", "DejaVu Sans Condensed", sans-serif; padding: 2px 5px 3px; }
menu, .menu, .context-menu { background: #ffffff; background-image: none; border: 2px solid #14181a; border-radius: 0; padding: 4px; box-shadow: none; }
menu menuitem, .menu menuitem { color: #14181a; background: none; border-radius: 0; padding: 5px 12px 6px; font: 600 12pt "Barlow Semi Condensed", "DejaVu Sans Condensed", sans-serif; }
menu menuitem:hover, .menu menuitem:hover { background: #ffc52e; color: #14181a; }
menu menuitem:disabled, .menu menuitem:disabled { color: #85887f; }
menu menuitem check, menu menuitem radio { color: #14181a; }
menu separator { background: #d6d8cf; min-height: 2px; margin: 4px 0; }
scrolledwindow.frame { background: #ffffff; border: 2px solid #14181a; border-radius: 0; }
treeview.view { background: #ffffff; color: #14181a; font: 600 12pt "Barlow Semi Condensed", "DejaVu Sans Condensed", sans-serif; -GtkTreeView-vertical-separator: 11; -GtkTreeView-horizontal-separator: 18; outline: none; }
treeview.view:selected, treeview.view:selected:focus, treeview.view:hover { background: #ffc52e; color: #14181a; }
scrollbar, scrollbar trough { background: #ebece6; border: none; }
scrollbar slider { background: #14181a; border: none; border-radius: 0; min-width: 7px; margin: 2px; }
"""


def add_fonts():
    """GTK draws title bars, tips and lists: tell fontconfig where the fonts of the layer are (only for this process)."""
    try:
        fc = ctypes.CDLL("libfontconfig.so.1")
        fc.FcConfigAppFontAddDir.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        return bool(fc.FcConfigAppFontAddDir(None, os.path.join(paths.ASSETS, "fonts").encode()))
    except (OSError, AttributeError):
        return False  # the other fonts that the styles name


def style_popups():
    screen = Gdk.Screen.get_default()
    if screen is None:
        return
    # GTK and the web views make letters bigger with the dots per inch that a monitor claims to have. Everything here is sized
    # to the screen already (StarX.fit), and letters that grow alone no longer fit their buttons.
    Gtk.Settings.get_default().set_property("gtk-xft-dpi", 96 * 1024)
    add_fonts()
    css = Gtk.CssProvider()
    css.load_from_data(POPUPS.encode())
    Gtk.StyleContext.add_provider_for_screen(screen, css, Gtk.STYLE_PROVIDER_PRIORITY_USER)


def screen_size():
    """The size of the screen that the desktop is on (None: there is no screen)."""
    display = Gdk.Display.get_default()
    mon = (display.get_primary_monitor() or display.get_monitor(0)) if display else None
    if mon is None:
        return None
    geo = mon.get_geometry()
    return {"width": geo.width, "height": geo.height, "scale": mon.get_scale_factor()}


def watch_screen(changed):
    """Call changed(size) when the screen gets another size: picked in Settings, or another monitor."""
    known = {"size": screen_size(), "timer": None}

    def look():
        known["timer"] = None
        size = screen_size()
        if size and size["width"] > 1 and size["height"] > 1 and size != known["size"]:
            known["size"] = size
            changed(size)
        return False

    def soon(*_a):
        if known["timer"] is None:  # the signals come several at a time
            known["timer"] = GLib.timeout_add(250, look)
    for signal in ("size-changed", "monitors-changed"):
        Gdk.Screen.get_default().connect(signal, soon)


def add_page(win, child):
    """Put a page (or what holds it) into a window, so that WebKit always keeps its finished picture.

    WebKit throws that picture away 2 seconds after each paint, unless the window is the active one. The next change
    then draws the whole page again, the window waits for it, and after half a second it goes on without: the desk was
    empty for a moment whenever the board was busy. So WebKit hears that our windows are active all the time. GTK and
    the pages themselves still follow the real focus."""
    telling = []

    def lost(_win, event):
        Gtk.Window.do_focus_out_event(win, event)  # GTK does its part ...
        return True  # ... and WebKit, which comes after this, never hears of it

    def tell(*_a):
        telling.append(True)
        try:
            win.emit("focus-in-event", Gdk.Event.new(Gdk.EventType.FOCUS_CHANGE))
        finally:
            telling.clear()
    win.connect("focus-out-event", lost)
    win.add(child)  # WebKit connects its own handlers here
    win.connect("focus-in-event", lambda *a: bool(telling))  # what tell() says is for WebKit alone: GTK comes last, and not at all then
    win.connect("map", tell)


class Bridge:
    """Owns the web views of one process and routes calls to an Api object."""

    def __init__(self, api):
        self.api = api
        self.views = []
        self._first = None
        api.bridge = self
        style_popups()

    # ---------- views ----------
    @staticmethod
    def _web_settings():
        s = WebKit2.Settings()
        gpu = os.environ.get("STARX_GPU", "never")
        s.set_property("hardware-acceleration-policy",
                       WebKit2.HardwareAccelerationPolicy.ALWAYS if gpu == "always" else WebKit2.HardwareAccelerationPolicy.NEVER)
        for prop, val in (("allow-file-access-from-file-urls", True), ("allow-universal-access-from-file-urls", True),
                          ("javascript-can-access-clipboard", True), ("enable-developer-extras", DEV),
                          ("enable-write-console-messages-to-stdout", DEV or os.environ.get("STARX_CONSOLE") == "1"),
                          ("enable-webgl", False), ("enable-media-stream", False), ("default-font-family", "Barlow Semi Condensed"),
                          ("enable-back-forward-navigation-gestures", False),
                          # JStarx pages are local: no page cache, prefetching, web audio or DRM (less RAM and CPU)
                          ("enable-page-cache", False), ("enable-dns-prefetching", False), ("enable-webaudio", False),
                          ("enable-encrypted-media", False), ("enable-media-capabilities", False), ("enable-hyperlink-auditing", False)):
            try:
                s.set_property(prop, val)
            except TypeError:
                pass
        s.set_user_agent_with_application_details("JStarx", "3.0")
        return s

    def _tell(self, ucm, context):
        """What a page knows from its first moment on. context: a dict, or a function that makes one."""
        ctx = {
            "web": "file://" + paths.WEB,
            "assets": "file://" + paths.ASSETS,
            "settings": self.api.settings.get(),
            **(context() if callable(context) else context),
        }
        script = "window.STARX_CONTEXT = " + _js_literal(ctx) + ";"
        ucm.remove_all_scripts()
        ucm.add_script(WebKit2.UserScript.new(script, WebKit2.UserContentInjectedFrames.TOP_FRAME,
                                              WebKit2.UserScriptInjectionTime.START, None, None))

    def load(self, view):
        """Show the page from its beginning again, with the settings of now and not of when the view was made."""
        self._tell(view.get_user_content_manager(), view._starx_context)
        colour = view._starx_colour() if callable(view._starx_colour) else view._starx_colour
        rgba = Gdk.RGBA()
        if colour and rgba.parse(colour):
            view.set_background_color(rgba)
        view.load_uri("file://" + os.path.join(paths.WEB, view._starx_page))
        return False

    def make_view(self, page, context, colour=None):
        """colour: what the view shows until the page has drawn itself, else that is white (a colour, or a function)."""
        ucm = WebKit2.UserContentManager()
        ucm.register_script_message_handler("starx")
        ucm.connect("script-message-received::starx", self._on_message)
        # The settings have to be there when the page is made, not after it: a page that shares the web process starts
        # at once, and it would start with the graphics card. Without one (the Jetson board) it then stays empty.
        kwargs = {"user_content_manager": ucm, "settings": self._web_settings()}
        if self._first is None:
            try:  # smallest memory caches: every JStarx page is a local file
                WebKit2.WebContext.get_default().set_cache_model(WebKit2.CacheModel.DOCUMENT_VIEWER)
            except (AttributeError, TypeError):
                pass
        if self._first is not None:
            kwargs["related_view"] = self._first  # share one web process: less memory, faster start
        view = WebKit2.WebView(**kwargs)
        if self._first is None:
            self._first = view
        view.connect("decide-policy", self._on_policy)
        if not DEV:
            view.connect("context-menu", lambda *a: True)
        view.connect("web-process-terminated", self._on_crash)
        view._starx_page, view._starx_context, view._starx_colour = page, context, colour
        self.views.append(view)
        self.load(view)
        return view

    def _on_policy(self, view, decision, kind):
        if kind in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            uri = decision.get_navigation_action().get_request().get_uri() or ""
            if uri.startswith(("http://", "https://")):
                decision.ignore()
                open_external(uri)
                return True
            if kind == WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION:
                decision.ignore()
                return True
        return False

    def _on_crash(self, view, reason):
        # The web view crashed: reload it once things settle (self-repair).
        print(f"[starx] web view for {view._starx_page} stopped ({reason}); reloading", flush=True)
        GLib.timeout_add(800, self.load, view)

    # ---------- messages ----------
    def _on_message(self, _manager, value):
        try:
            jsval = value.get_js_value() if hasattr(value, "get_js_value") else value
            msg = json.loads(jsval.to_string())
        except Exception:
            return
        view = None
        # find the view that owns this content manager
        for v in self.views:
            if v.get_user_content_manager() is _manager:
                view = v
                break
        if view is None:
            return
        self.dispatch(view, msg.get("id"), msg.get("method", ""), msg.get("args") or {})

    def dispatch(self, view, call_id, method, args):
        fn = getattr(self.api, "m_" + method.replace(".", "_"), None)
        if fn is None:
            self.reply(view, call_id, False, f"unknown method {method}")
            return
        if getattr(fn, "threaded", False):
            def work():
                try:
                    res = fn(view=view, **args)
                    GLib.idle_add(self.reply, view, call_id, True, res)
                except Exception as e:  # report to the page, never crash the shell
                    traceback.print_exc()
                    GLib.idle_add(self.reply, view, call_id, False, str(e))
            threading.Thread(target=work, daemon=True).start()
            return
        try:
            self.reply(view, call_id, True, fn(view=view, **args))
        except Exception as e:
            traceback.print_exc()
            self.reply(view, call_id, False, str(e))

    def reply(self, view, call_id, ok, payload):
        if call_id is None:
            return False
        run_js(view, f"StarX.__resolve({int(call_id)}, {'true' if ok else 'false'}, {_js_literal(payload)});")
        return False

    def emit(self, event, data=None, views=None):
        script = f"window.StarX && StarX.__event({_js_literal(event)}, {_js_literal(data)});"
        for v in views or self.views:
            run_js(v, script)
        return False

    def emit_threadsafe(self, event, data=None, views=None):
        GLib.idle_add(self.emit, event, data, views)


def threaded(fn):
    fn.threaded = True
    return fn


class FileWatch:
    """Call back when a file in a folder changes (inotify through Gio, no polling)."""

    def __init__(self, folder, names, callback, delay_ms=150):
        os.makedirs(folder, exist_ok=True)
        self.names = set(names) if names else None
        self.callback = callback
        self.delay = delay_ms
        self._pending = None
        self.monitor = Gio.File.new_for_path(folder).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.monitor.connect("changed", self._changed)

    def _changed(self, _m, f, other, event):
        name = (other or f).get_basename() if event in (Gio.FileMonitorEvent.MOVED_IN, Gio.FileMonitorEvent.RENAMED) else f.get_basename()
        if self.names is not None and name not in self.names and (f.get_basename() not in self.names):
            return
        if self._pending:
            GLib.source_remove(self._pending)
        self._pending = GLib.timeout_add(self.delay, self._fire)

    def _fire(self):
        self._pending = None
        try:
            self.callback()
        except Exception:
            traceback.print_exc()
        return False
