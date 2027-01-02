#!/usr/bin/env python3
"""Make the look of everything that JStarx does not draw with its own pages:

  layer/assets/themes/JStarx         white paper: programs made with GTK, the window borders of openbox
                                     (the board, JetPack) and labwc (the 26.05 image)
  layer/assets/themes/JStarx-night   the same on night paper
  layer/assets/firefox/userChrome.css, layer/assets/claude/userChrome.css, layer/assets/foot.ini

The colours are read from layer/web/common/theme.css, so there is one palette. layer/starx/look.py picks the
theme that belongs to the paper chosen in Settings.
Usage: python3 tools/make_look.py
"""
import os
import re
import urllib.parse

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ASSETS = os.path.join(ROOT, "layer", "assets")
FONT = "Barlow Semi Condensed"
BUTTON = 24  # the buttons of openbox: as high as its title text allows (see themerc)


def palettes():
    """The colours of theme.css: {"white": {...}, "night": {...}}."""
    with open(os.path.join(ROOT, "layer", "web", "common", "theme.css"), encoding="utf-8") as f:
        css = f.read()

    def block(selector):
        body = re.search(re.escape(selector) + r"\s*\{(.*?)\n\}", css, re.S).group(1)
        return dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", re.sub(r"/\*.*?\*/", "", body, flags=re.S)))

    white = block(":root")
    night = dict(white, **block(':root[data-paper="night"]'))
    white.update(idle="#e3e5dd", folder_2="#dcbf87", hover=white["paper-2"], off="#85887f", glyph="#14181a", box="#14181a")
    night.update(idle="#313a3d", folder_2="#2c2921", hover="#3a4447", off="#76807f", glyph="#f4f5ef", box="#8d9896")
    night["paper-3"] = "#475255"  # programs cannot mix see-through colours the way a page can
    return {"white": {k.replace("-", "_"): v for k, v in white.items()}, "night": {k.replace("-", "_"): v for k, v in night.items()}}


# ---------------------------------------------------------------------- programs made with GTK 3
GTK = """/* JStarx: %(about)s (made by tools/make_look.py). The shapes of GTK's own theme, in paper, ink and cardboard. */
@import url("resource:///org/gtk/libgtk/theme/Adwaita/%(base)s");

@define-color theme_bg_color %(paper)s;
@define-color theme_fg_color %(text)s;
@define-color theme_base_color %(field)s;
@define-color theme_text_color %(text)s;
@define-color theme_selected_bg_color %(yellow)s;
@define-color theme_selected_fg_color #14181a;
@define-color theme_unfocused_bg_color %(paper)s;
@define-color theme_unfocused_fg_color %(text)s;
@define-color theme_unfocused_base_color %(field)s;
@define-color theme_unfocused_text_color %(text)s;
@define-color theme_unfocused_selected_bg_color %(yellow)s;
@define-color theme_unfocused_selected_fg_color #14181a;
@define-color insensitive_bg_color %(paper_2)s;
@define-color insensitive_fg_color %(off)s;
@define-color insensitive_base_color %(paper_2)s;
@define-color borders %(line)s;
@define-color unfocused_borders %(line)s;
@define-color warning_color %(bad_text)s;
@define-color error_color %(red)s;
@define-color success_color %(good_text)s;

* { outline-color: %(blue)s; outline-style: solid; outline-width: 2px; -gtk-outline-radius: 0; text-shadow: none; -gtk-icon-shadow: none; }
window, .background, dialog, messagedialog, assistant { background-color: %(paper)s; color: %(text)s; }
.view, .view text, textview text, iconview, iconview text, treeview.view,
.view:backdrop, .view text:backdrop, textview text:backdrop, iconview:backdrop, iconview text:backdrop, treeview.view:backdrop { background-color: %(field)s; color: %(text)s; }
.dim-label, label.dim-label { color: %(muted)s; opacity: 1; }
*:link, button.link > label { color: %(link)s; }

/* the frame of programs that draw their own title bar: cardboard, an ink line, a hard shadow */
decoration, decoration:backdrop { border-radius: 0; box-shadow: 0 0 0 2px %(line)s, 7px 7px 0 2px %(shade)s; margin: 12px; }
.solid-csd decoration, .solid-csd decoration:backdrop { background: %(line)s; border: none; box-shadow: none; margin: 3px; padding: 0; }
window.background.solid-csd:not(.dialog):not(.maximized):not(.fullscreen) > decoration { /* the lip, as openbox draws it: see layer/starx/app.py */
  margin-bottom: 12px; background-size: 2px 100%%, 2px 100%%, 100%% 2px, 100%% 10px; background-position: 0 0, 100%% 0, 0 100%%, 0 100%%; background-repeat: no-repeat;
  background-image: linear-gradient(%(line)s, %(line)s), linear-gradient(%(line)s, %(line)s), linear-gradient(%(line)s, %(line)s), linear-gradient(%(folder)s, %(folder)s);
}
window.background.solid-csd:not(.dialog):not(.maximized):not(.fullscreen) > decoration:backdrop {
  background-image: linear-gradient(%(line)s, %(line)s), linear-gradient(%(line)s, %(line)s), linear-gradient(%(line)s, %(line)s), linear-gradient(%(idle)s, %(idle)s);
}
.solid-csd headerbar:dir(ltr), .solid-csd headerbar:dir(rtl), .solid-csd headerbar:backdrop:dir(ltr), .solid-csd headerbar:backdrop:dir(rtl),
.solid-csd .titlebar:dir(ltr):not(headerbar), .solid-csd .titlebar:dir(rtl):not(headerbar) { margin: 0; } /* not over the frame */
.maximized decoration, .fullscreen decoration, .tiled decoration, .maximized decoration:backdrop, .fullscreen decoration:backdrop { box-shadow: none; margin: 0; }
.popup decoration, tooltip decoration, .csd.popup decoration { box-shadow: none; margin: 0; }
messagedialog .titlebar, messagedialog.csd .titlebar { background: %(folder)s; border-radius: 0; }
messagedialog.csd.background { border-radius: 0; }
messagedialog.csd decoration { border-radius: 0; box-shadow: 0 0 0 2px %(line)s, 7px 7px 0 2px %(shade)s; }
messagedialog.solid-csd decoration, messagedialog.csd.solid-csd decoration { box-shadow: none; }
messagedialog.csd .dialog-action-area button, messagedialog.csd .dialog-action-area button:first-child, messagedialog.csd .dialog-action-area button:last-child {
  margin: 10px 6px 12px; padding: 7px 14px; border: 2px solid %(line)s; border-radius: 0; -gtk-outline-radius: 0;
}
messagedialog .dialog-action-area { padding: 0 6px; }
headerbar, .titlebar:not(headerbar), headerbar:backdrop, .titlebar:not(headerbar):backdrop {
  min-height: 46px; padding: 0 8px; background: %(folder)s; background-image: none; color: %(text)s;
  border: none; border-bottom: 2px solid %(line)s; border-radius: 0; box-shadow: none;
}
headerbar:backdrop, .titlebar:not(headerbar):backdrop { background: %(idle)s; }
headerbar .title, .titlebar .title { font-weight: 700; color: %(text)s; }
headerbar .subtitle { color: %(muted)s; }
headerbar button.titlebutton, .titlebar button.titlebutton, headerbar button.titlebutton:backdrop, .titlebar button.titlebutton:backdrop {
  min-width: 26px; min-height: 22px; margin: 0 0 0 6px; padding: 0; background: %(paper)s; color: %(text)s; border: 2px solid %(line)s; border-radius: 0; box-shadow: none;
}
headerbar button.titlebutton:hover, .titlebar button.titlebutton:hover { background: %(yellow)s; color: #14181a; }
headerbar button.titlebutton.close:hover, .titlebar button.titlebutton.close:hover { background: %(red)s; color: #ffffff; }

/* every rule of GTK's own theme that makes a round corner */
.view:selected:focus,
iconview:selected:focus,
.view:selected,
iconview:selected,
.view text:selected:focus,
iconview text:selected:focus,
textview text:selected:focus,
.view text:selected,
iconview text:selected,
textview text:selected,
spinbutton:not(.vertical),
entry,
button.titlebutton,
notebook > header > tabs > arrow,
button,
button.osd,
.linked:not(.vertical) > combobox:first-child > box > button.combo,
combobox.linked button:nth-child(2):dir(rtl),
filechooser .path-bar.linked > button:dir(rtl):last-child,
filechooser .path-bar.linked > button:dir(ltr):first-child,
.linked:not(.vertical) > spinbutton:first-child:not(.vertical),
.linked:not(.vertical) > entry:first-child,
.inline-toolbar button:first-child,
.linked > button:first-child,
toolbar.inline-toolbar toolbutton:first-child > button.flat,
.linked:not(.vertical) > combobox:last-child > box > button.combo,
combobox.linked button:nth-child(2):dir(ltr),
filechooser .path-bar.linked > button:dir(rtl):first-child,
filechooser .path-bar.linked > button:dir(ltr):last-child,
.linked:not(.vertical) > spinbutton:last-child:not(.vertical),
.linked:not(.vertical) > entry:last-child,
.inline-toolbar button:last-child,
.linked > button:last-child,
toolbar.inline-toolbar toolbutton:last-child > button.flat,
.linked:not(.vertical) > combobox:only-child > box > button.combo,
filechooser .path-bar.linked > button:only-child,
.linked:not(.vertical) > spinbutton:only-child:not(.vertical),
.linked:not(.vertical) > entry:only-child,
.inline-toolbar button:only-child,
.linked > button:only-child,
toolbar.inline-toolbar toolbutton:only-child > button.flat,
.linked.vertical > combobox:first-child > box > button.combo,
.linked.vertical > spinbutton:first-child:not(.vertical),
.linked.vertical > entry:first-child,
.linked.vertical > button:first-child,
.linked.vertical > combobox:last-child > box > button.combo,
.linked.vertical > spinbutton:last-child:not(.vertical),
.linked.vertical > entry:last-child,
.linked.vertical > button:last-child,
.linked.vertical > combobox:only-child > box > button.combo,
.linked.vertical > spinbutton:only-child:not(.vertical),
.linked.vertical > entry:only-child,
.linked.vertical > button:only-child,
modelbutton.flat,
.menuitem.button.flat,
spinbutton:not(.vertical) button:dir(ltr):last-child,
spinbutton:not(.vertical) button:dir(rtl):first-child,
.osd spinbutton:not(.vertical) button:dir(ltr):last-child,
.osd spinbutton:not(.vertical) button:dir(rtl):first-child,
spinbutton.vertical button.up,
spinbutton.vertical button.down,
toolbar.osd,
.inline-toolbar,
.background .titlebar:backdrop,
.background .titlebar,
window separator:first-child + headerbar:backdrop,
window separator:first-child + headerbar,
window headerbar:first-child:backdrop,
window headerbar:first-child,
window headerbar:last-child:backdrop,
window headerbar:last-child,
window stack headerbar:first-child:backdrop,
window stack headerbar:first-child,
window stack headerbar:last-child:backdrop,
window stack headerbar:last-child,
.csd menu,
.csd .menu,
.csd .context-menu,
menu > arrow.top,
.menu > arrow.top,
.context-menu > arrow.top,
menu > arrow.bottom,
.menu > arrow.bottom,
.context-menu > arrow.bottom,
.csd popover.background,
popover.background,
scrollbar slider,
switch,
check,
progressbar trough,
scale fill,
scale trough,
progressbar progress,
scale highlight,
scale.fine-tune fill,
scale.fine-tune highlight,
scale.fine-tune trough,
progressbar progress.left,
progressbar progress.right,
progressbar progress.top,
progressbar progress.bottom,
levelbar trough,
levelbar block,
.app-notification,
.app-notification.frame,
calendar:selected,
messagedialog .titlebar,
messagedialog.csd.background,
messagedialog.csd .dialog-action-area button:first-child,
messagedialog.csd .dialog-action-area button:last-child,
tooltip,
colorswatch.top,
colorswatch.top overlay,
colorswatch.bottom,
colorswatch.bottom overlay,
colorswatch.left,
colorswatch:first-child:not(.top),
colorswatch.left overlay,
colorswatch:first-child:not(.top) overlay,
colorswatch.right,
colorswatch:last-child:not(.bottom),
colorswatch.right overlay,
colorswatch:last-child:not(.bottom) overlay,
colorswatch#add-color-button,
colorswatch#add-color-button:only-child,
colorswatch#editor-color-sample,
colorswatch#editor-color-sample overlay,
colorchooser .popover.osd,
.osd .scale-popup button.flat,
.scale-popup button:hover,
decoration,
.csd.popup decoration,
tooltip.csd decoration,
messagedialog.csd decoration,
button.titlebutton:not(.appmenu),
.keycap,
popover.emoji-picker .emoji :hover {
  border-radius: 0; -gtk-outline-radius: 0;
}

/* buttons */
button, button:backdrop, button.flat, headerbar button, headerbar button:backdrop {
  background: %(paper)s; background-image: none; color: %(text)s; border: 2px solid %(line)s; border-radius: 0; box-shadow: none; font-weight: 600; transition: none;
}
button:hover, button.flat:hover, headerbar button:hover { background: %(hover)s; color: %(text)s; }
button:active, button:checked, button.flat:checked, headerbar button:active, headerbar button:checked, button:checked:backdrop, headerbar button:checked:backdrop,
headerbar stackswitcher button:checked, headerbar stackswitcher button:checked:backdrop, .titlebar:not(headerbar) stackswitcher button:checked, .titlebar:not(headerbar) stackswitcher button:checked:backdrop,
headerbar button.toggle:checked, headerbar button.toggle:checked:backdrop, .titlebar:not(headerbar) button.toggle:checked, .titlebar:not(headerbar) button.toggle:checked:backdrop { background: %(yellow)s; color: #14181a; border-color: %(line)s; }
button:disabled, button:disabled:backdrop, headerbar button:disabled { background: %(paper_2)s; color: %(off)s; border-color: %(off)s; }
button.flat, button.flat:backdrop, button.flat:disabled, .toolbar button, toolbar button { background: none; border-color: transparent; }
button.flat:hover, .toolbar button:hover, toolbar button:hover { background: %(hover)s; border-color: %(line)s; }
button.suggested-action, button.suggested-action:backdrop, headerbar button.suggested-action { background: %(yellow)s; color: #14181a; }
button.suggested-action:hover { background: #ffd765; color: #14181a; }
button.destructive-action, button.destructive-action:backdrop, headerbar button.destructive-action { background: %(red)s; color: #ffffff; }
button.destructive-action:hover { background: #b93321; color: #ffffff; }
button.suggested-action label, button.destructive-action label, button:checked label { color: inherit; }
button.link, button.link:hover, button.link:backdrop { background: none; border-color: transparent; color: %(link)s; }
.linked > button:not(:first-child), .linked > entry:not(:first-child), .linked > combobox:not(:first-child) > box > button.combo { border-left-width: 0; }
.linked.vertical > button:not(:first-child), .linked.vertical > entry:not(:first-child) { border-left-width: 2px; border-top-width: 0; }

/* text fields */
entry, spinbutton:not(.vertical), entry:backdrop, spinbutton:not(.vertical):backdrop {
  min-height: 30px; background: %(field)s; background-image: none; color: %(text)s; border: 2px solid %(line)s; border-radius: 0; box-shadow: none; caret-color: %(text)s;
}
entry:focus, spinbutton:not(.vertical):focus { border-color: %(line)s; box-shadow: inset 0 -4px 0 %(yellow)s; }
entry:disabled, spinbutton:not(.vertical):disabled { background: %(paper_2)s; color: %(off)s; border-color: %(off)s; }
entry image { color: %(muted)s; }
entry progress { border-color: %(blue)s; }
spinbutton:not(.vertical) entry, spinbutton:not(.vertical) entry:focus { background: none; border: none; box-shadow: none; }
spinbutton:not(.vertical) button, spinbutton:not(.vertical) button:backdrop { background: none; color: %(text)s; border: none; border-left: 2px solid %(line)s; }
spinbutton:not(.vertical) button:hover { background: %(yellow)s; color: #14181a; }

/* boxes to tick, switches, sliders, bars */
check, radio, check:backdrop, radio:backdrop { min-width: 14px; min-height: 14px; background: %(field)s; background-image: none; color: #14181a; border: 2px solid %(box)s; box-shadow: none; }
check { border-radius: 0; }
check:hover, radio:hover { background: %(hover)s; }
check:checked, radio:checked, check:indeterminate, radio:indeterminate, check:checked:backdrop, radio:checked:backdrop { background: %(yellow)s; color: #14181a; border-color: %(box)s; }
check:disabled, radio:disabled { background: %(paper_2)s; color: %(off)s; border-color: %(off)s; }
menu menuitem check, menu menuitem radio, .menu menuitem check { background: none; border: none; color: %(text)s; }
switch, switch:backdrop { background: %(paper_3)s; background-image: none; border: 2px solid %(line)s; border-radius: 0; color: transparent; box-shadow: none; font-size: 1px; }
switch:checked, switch:checked:backdrop { background: %(green)s; }
switch:disabled { background: %(paper_2)s; border-color: %(off)s; }
switch slider, switch slider:backdrop { min-width: 20px; min-height: 18px; margin: 2px; background: %(glyph)s; background-image: none; border: none; border-radius: 0; box-shadow: none; }
scale trough, scale trough:backdrop, progressbar trough, levelbar trough { background: %(paper_3)s; background-image: none; border: none; border-radius: 0; box-shadow: none; }
scale highlight, scale highlight:backdrop { background: %(blue)s; background-image: none; border: none; border-radius: 0; }
scale.horizontal trough, scale.horizontal highlight { min-height: 8px; }
scale.vertical trough, scale.vertical highlight { min-width: 8px; }
scale slider, scale slider:backdrop, scale slider:hover, scale slider:active { min-width: 11px; min-height: 22px; margin: -8px; background: %(glyph)s; background-image: none; border: 2px solid %(paper)s; border-radius: 0; box-shadow: none; }
scale.vertical slider, scale.vertical slider:backdrop { min-width: 22px; min-height: 11px; }
scale.horizontal.marks-before:not(.marks-after) slider, scale.horizontal.marks-after:not(.marks-before) slider, scale.horizontal.marks-before:not(.marks-after) slider:backdrop, scale.horizontal.marks-after:not(.marks-before) slider:backdrop,
scale.horizontal.marks-before:not(.marks-after) slider:hover, scale.horizontal.marks-after:not(.marks-before) slider:hover, scale.horizontal.marks-before:not(.marks-after) slider:active, scale.horizontal.marks-after:not(.marks-before) slider:active {
  min-width: 11px; min-height: 22px; margin: -8px; background: %(glyph)s; background-image: none; border: 2px solid %(paper)s; border-radius: 0; box-shadow: none;
}
scale.vertical.marks-before:not(.marks-after) slider, scale.vertical.marks-after:not(.marks-before) slider, scale.vertical.marks-before:not(.marks-after) slider:backdrop, scale.vertical.marks-after:not(.marks-before) slider:backdrop,
scale.vertical.marks-before:not(.marks-after) slider:hover, scale.vertical.marks-after:not(.marks-before) slider:hover, scale.vertical.marks-before:not(.marks-after) slider:active, scale.vertical.marks-after:not(.marks-before) slider:active {
  min-width: 22px; min-height: 11px; margin: -8px; background: %(glyph)s; background-image: none; border: 2px solid %(paper)s; border-radius: 0; box-shadow: none;
}
scale marks mark indicator { color: %(muted)s; }
progressbar trough, levelbar trough { border: 2px solid %(line)s; background: %(field)s; }
progressbar.horizontal trough, progressbar.horizontal progress { min-height: 10px; }
progressbar progress, progressbar progress:backdrop, levelbar block.filled, levelbar block.filled:backdrop { background: %(blue)s; background-image: none; border: none; border-radius: 0; box-shadow: none; }

/* lists, folders with tabs, bars to scroll with */
selection, *:selected, *:selected:focus, *:selected:backdrop, .view:selected, .view:selected:focus, .view:selected:backdrop, textview text selection, entry selection, label selection,
treeview.view:selected, treeview.view:selected:focus, treeview.view:selected:backdrop, row:selected, row:selected:focus, row:selected:backdrop, iconview:selected, flowbox flowboxchild:selected {
  background-color: %(yellow)s; color: #14181a;
}
row:selected label, row:selected image { color: #14181a; }
list, list:backdrop { background: %(field)s; color: %(text)s; }
row.activatable:hover:not(:selected) { background: %(hover)s; }
treeview.view header button, treeview.view header button:backdrop { background: %(folder)s; color: %(text)s; border: none; border-bottom: 2px solid %(line)s; border-right: 2px solid %(line)s; font-weight: 600; }
treeview.view header button:hover { background: %(yellow)s; color: #14181a; }
frame > border, scrolledwindow.frame, .frame { border: 2px solid %(line)s; border-radius: 0; }
notebook > header, notebook > header:backdrop { background: %(folder_2)s; background-image: none; border: none; box-shadow: none; }
notebook > header.top { border-bottom: 2px solid %(line)s; }
notebook > header.top > tabs { margin-bottom: -2px; }
notebook > header.bottom { border-top: 2px solid %(line)s; }
notebook > header.bottom > tabs { margin-top: -2px; }
notebook > header.left { border-right: 2px solid %(line)s; }
notebook > header.left > tabs { margin-right: -2px; }
notebook > header.right { border-left: 2px solid %(line)s; }
notebook > header.right > tabs { margin-left: -2px; }
notebook > header.top > tabs > tab, notebook > header.right > tabs > tab, notebook > header.bottom > tabs > tab, notebook > header.left > tabs > tab, notebook > header.top > tabs > tab:backdrop, notebook > header.right > tabs > tab:backdrop, notebook > header.bottom > tabs > tab:backdrop, notebook > header.left > tabs > tab:backdrop { background: none; color: %(text)s; border: 2px solid transparent; border-radius: 0; box-shadow: none; font-weight: 600; }
notebook > header.top > tabs > tab:hover, notebook > header.right > tabs > tab:hover, notebook > header.bottom > tabs > tab:hover, notebook > header.left > tabs > tab:hover { background: %(folder)s; }
notebook > header.top > tabs > tab:checked, notebook > header.right > tabs > tab:checked, notebook > header.bottom > tabs > tab:checked, notebook > header.left > tabs > tab:checked, notebook > header.top > tabs > tab:checked:backdrop, notebook > header.right > tabs > tab:checked:backdrop, notebook > header.bottom > tabs > tab:checked:backdrop, notebook > header.left > tabs > tab:checked:backdrop { background: %(paper)s; color: %(text)s; border: 2px solid %(line)s; box-shadow: none; }
notebook > header.top > tabs > tab:checked { border-bottom-color: %(paper)s; }
notebook > header.bottom > tabs > tab:checked { border-top-color: %(paper)s; }
notebook > header.left > tabs > tab:checked { border-right-color: %(paper)s; }
notebook > header.right > tabs > tab:checked { border-left-color: %(paper)s; }
notebook > stack:not(:only-child), notebook > stack:not(:only-child):backdrop { background: %(paper)s; }
scrollbar, scrollbar:backdrop { background: %(paper_2)s; background-image: none; border: none; }
scrollbar slider, scrollbar slider:backdrop { min-width: 7px; min-height: 7px; background: %(muted)s; border: 3px solid transparent; border-radius: 0; }
scrollbar slider:hover, scrollbar slider:active { background: %(text)s; }
paned > separator, paned > separator:backdrop { background: %(line)s; background-image: none; }
separator { background: %(line)s; }
statusbar, toolbar, .toolbar, .inline-toolbar, searchbar > revealer > box, actionbar > revealer > box {
  background: %(paper_2)s; background-image: none; color: %(text)s; border-color: %(line)s; box-shadow: none; border-radius: 0;
}
.sidebar, placessidebar, stacksidebar { background: %(paper_2)s; }
infobar.info > revealer > box, infobar.question > revealer > box, infobar.warning > revealer > box, infobar.info:backdrop > revealer > box, infobar.question:backdrop > revealer > box, infobar.warning:backdrop > revealer > box,
infobar.info > revealer > box label, infobar.question > revealer > box label, infobar.warning > revealer > box label, infobar.info:backdrop > revealer > box label, infobar.question:backdrop > revealer > box label, infobar.warning:backdrop > revealer > box label {
  background-color: %(yellow)s; color: #14181a;
}
infobar.error > revealer > box, infobar.error:backdrop > revealer > box, infobar.error > revealer > box label, infobar.error:backdrop > revealer > box label { background-color: %(red)s; color: #ffffff; }
infobar.info > revealer > box, infobar.question > revealer > box, infobar.warning > revealer > box, infobar.error > revealer > box { border-bottom: 2px solid %(line)s; }
infobar > revealer > box button label { background: none; }
infobar > revealer > box button, infobar > revealer > box button:backdrop, infobar > revealer > box button label, infobar > revealer > box button:backdrop label { color: %(text)s; background-color: %(paper)s; }

calendar, calendar:backdrop { background-color: %(field)s; color: %(text)s; border: 2px solid %(line)s; padding: 4px; }
calendar.header, calendar.header:backdrop { border-bottom: 2px solid %(line)s; }
calendar.button, calendar.button:backdrop { color: %(muted)s; }
calendar.button:hover { color: %(text)s; }
calendar.highlight, calendar.highlight:backdrop { color: %(muted)s; }
calendar:selected, calendar:selected:backdrop { background-color: %(yellow)s; color: #14181a; }

/* menus, and the strip of tape that says what something is */
menubar, .menubar { background: %(paper_2)s; color: %(text)s; box-shadow: inset 0 -2px %(line)s; }
menubar > menuitem:hover, .menubar > menuitem:hover { background: %(yellow)s; color: #14181a; box-shadow: none; }
menu, .menu, .context-menu, .csd menu, menu:backdrop { background: %(paper)s; background-image: none; color: %(text)s; border: 2px solid %(line)s; border-radius: 0; padding: 4px 0; box-shadow: none; }
menu menuitem, .menu menuitem { min-height: 18px; padding: 5px 12px 6px; color: %(text)s; font-weight: 600; }
menu menuitem:hover, .menu menuitem:hover, modelbutton.flat:hover { background: %(yellow)s; color: #14181a; }
menu menuitem:disabled, .menu menuitem:disabled { color: %(off)s; }
menu separator, .menu separator { background: %(paper_3)s; min-height: 2px; margin: 4px 0; }
popover, popover.background, popover.background:backdrop { background: %(paper)s; color: %(text)s; border: 2px solid %(line)s; border-radius: 0; box-shadow: 5px 5px 0 %(shade)s; }
popover modelbutton.flat, popover button.model { border: none; font-weight: 600; }
tooltip, tooltip.background, tooltip.csd, .tooltip { background: %(tape)s; background-image: none; color: %(tape_text)s; border: none; border-radius: 0; box-shadow: none; }
tooltip *, tooltip.background * { background: transparent; color: %(tape_text)s; }
"""

# ---------------------------------------------------------------------- window borders: openbox
# openbox draws a button as one colour on top of another: ink line and sign on a square of paper
OPENBOX = """! JStarx: %(about)s (made by tools/make_look.py). A bar of cardboard with room for the island in it.
! Title bar: 2 x padding.height + the height of the text (15 points, set in rc.xml) = 48 dots.
! handle = the lip under a small window. The other edges are only 2 dots wide: this one is easy to grab with the mouse.
border.width: 2
padding.width: 10
padding.height: 11
window.handle.width: 8
window.client.padding.width: 0
window.client.padding.height: 0
window.label.text.justify: left

window.active.border.color: %(line)s
window.active.title.separator.color: %(line)s
window.active.title.bg: Flat Solid
window.active.title.bg.color: %(folder)s
window.active.label.bg: Parentrelative
window.active.label.text.color: %(text)s
window.active.handle.bg: Flat Solid
window.active.handle.bg.color: %(folder)s
window.active.grip.bg: Flat Solid
window.active.grip.bg.color: %(folder)s
window.inactive.border.color: %(line)s
window.inactive.title.separator.color: %(line)s
window.inactive.title.bg: Flat Solid
window.inactive.title.bg.color: %(idle)s
window.inactive.label.bg: Parentrelative
window.inactive.label.text.color: %(muted)s
window.inactive.handle.bg: Flat Solid
window.inactive.handle.bg.color: %(idle)s
window.inactive.grip.bg: Flat Solid
window.inactive.grip.bg.color: %(idle)s
%(buttons)s
menu.border.width: 2
menu.border.color: %(line)s
menu.overlap.x: 0
menu.overlap.y: 0
menu.separator.width: 2
menu.separator.padding.width: 0
menu.separator.padding.height: 4
menu.separator.color: %(paper_3)s
menu.title.bg: Flat Solid
menu.title.bg.color: %(tape)s
menu.title.text.color: %(tape_text)s
menu.title.text.justify: left
menu.items.bg: Flat Solid
menu.items.bg.color: %(paper)s
menu.items.text.color: %(text)s
menu.items.disabled.text.color: %(off)s
menu.items.active.bg: Flat Solid
menu.items.active.bg.color: %(yellow)s
menu.items.active.text.color: #14181a
menu.items.active.disabled.text.color: %(off)s

osd.border.width: 2
osd.border.color: %(line)s
osd.bg: Flat Solid
osd.bg.color: %(paper)s
osd.label.bg: Parentrelative
osd.label.text.color: %(text)s
osd.active.label.bg: Flat Solid
osd.active.label.bg.color: %(yellow)s
osd.active.label.text.color: #14181a
osd.inactive.label.bg: Parentrelative
osd.inactive.label.text.color: %(text)s
osd.hilight.bg: Flat Solid
osd.hilight.bg.color: %(yellow)s
osd.unhilight.bg: Flat Solid
osd.unhilight.bg.color: %(paper_3)s
"""


def openbox_buttons(c):
    out = []
    for who in ("active", "inactive"):
        states = [("unpressed", c["paper"], c["glyph"]), ("pressed", c["yellow"], "#14181a"), ("hover", c["yellow"], "#14181a"), ("disabled", c["paper"], c["off"])]
        for state, back, sign in states:
            out += [f"window.{who}.button.{state}.bg: Flat Solid", f"window.{who}.button.{state}.bg.color: {back}", f"window.{who}.button.{state}.image.color: {sign}"]
        for state, back, sign in (("unpressed", c["paper"], c["glyph"]), ("pressed", c["yellow"], "#14181a"), ("hover", c["yellow"], "#14181a")):
            out += [f"window.{who}.button.toggled.{state}.bg: Flat Solid", f"window.{who}.button.toggled.{state}.bg.color: {back}", f"window.{who}.button.toggled.{state}.image.color: {sign}"]
        for state in ("hover", "pressed"):
            out += [f"window.{who}.button.close.{state}.bg: Flat Solid", f"window.{who}.button.close.{state}.bg.color: {c['red']}", f"window.{who}.button.close.{state}.image.color: #ffffff"]
    return "\n".join(out)


def sign(name, n=10):
    """The signs on the buttons as rows of dots, n x n: a cross, a bar, a sheet, two sheets."""
    def sheet(x, y, x0, y0, x1, y1):
        """Part of the 2 dots wide edge of a sheet from (x0, y0) to (x1, y1)?"""
        return x0 <= x <= x1 and y0 <= y <= y1 and (x - x0 < 2 or x1 - x < 2 or y - y0 < 2 or y1 - y < 2)

    last, gap = n - 1, 3
    tests = {
        "close": lambda x, y: abs(x - y) < 2 or abs(x + y - last) < 2,
        "iconify": lambda x, y: y > last - 2,
        "max": lambda x, y: sheet(x, y, 0, 0, last, last),
        # a sheet with another one behind it: back to a smaller window
        "max_toggled": lambda x, y: sheet(x, y, 0, gap, last - gap, last) or (sheet(x, y, gap, 0, last, last - gap) and (y < gap - 1 or x > last - gap + 1)),
    }
    return [[int(tests[name](x, y)) for x in range(n)] for y in range(n)]


def xbm(name, size=BUTTON, frame=2):
    """A button for openbox: an ink frame with a sign in it."""
    s = sign(name)
    off = (size - len(s)) // 2
    grid = [[int(x < frame or y < frame or x >= size - frame or y >= size - frame) for x in range(size)] for y in range(size)]
    for y, row in enumerate(s):
        for x, dot in enumerate(row):
            grid[y + off][x + off] = grid[y + off][x + off] or dot
    data = []
    for row in grid:
        row = row + [0] * (-size % 8)
        for i in range(0, len(row), 8):
            data.append("0x%02x" % sum(bit << k for k, bit in enumerate(row[i:i + 8])))
    lines = [", ".join(data[i:i + 12]) for i in range(0, len(data), 12)]
    return f"#define {name}_width {size}\n#define {name}_height {size}\nstatic unsigned char {name}_bits[] = {{\n  " + ",\n  ".join(lines) + " };\n"


# ---------------------------------------------------------------------- window borders: labwc
LABWC = """# JStarx: %(about)s (made by tools/make_look.py). A bar of cardboard with room for the island in it.
border.width: 2
window.titlebar.padding.width: 10
window.titlebar.padding.height: 10
window.button.width: 30
window.button.height: 26
window.button.spacing: 6
window.button.hover.bg.color: #00000000
window.label.text.justify: left
window.active.border.color: %(line)s
window.inactive.border.color: %(line)s
window.active.title.bg.color: %(folder)s
window.inactive.title.bg.color: %(idle)s
window.active.label.text.color: %(text)s
window.inactive.label.text.color: %(muted)s
window.active.shadow.size: 0
window.inactive.shadow.size: 0
menu.border.width: 2
menu.border.color: %(line)s
menu.width.min: 180
menu.items.padding.x: 12
menu.items.padding.y: 6
menu.items.bg.color: %(paper)s
menu.items.text.color: %(text)s
menu.items.active.bg.color: %(yellow)s
menu.items.active.text.color: #14181a
menu.separator.width: 2
menu.separator.padding.width: 0
menu.separator.color: %(paper_3)s
menu.title.bg.color: %(tape)s
menu.title.text.color: %(tape_text)s
menu.title.text.justify: left
osd.border.width: 2
osd.bg.color: %(paper)s
osd.border.color: %(line)s
osd.label.text.color: %(text)s
osd.window-switcher.style-classic.item.active.border.color: %(line)s
osd.window-switcher.style-classic.item.active.bg.color: %(yellow)s
osd.window-switcher.preview.border.color: %(yellow)s
"""


def labwc_button(name, back, ink, line):
    """A button for labwc, 30 x 26 dots like the ones on our own windows."""
    dots = "".join(f"M{10 + x} {8 + y}h1v1h-1z" for y, row in enumerate(sign(name)) for x, dot in enumerate(row) if dot)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="30" height="26" viewBox="0 0 30 26" shape-rendering="crispEdges">'
            f'<path d="M0 0h30v26H0z" fill="{line}"/><path d="M2 2h26v22H2z" fill="{back}"/><path d="{dots}" fill="{ink}"/></svg>\n')


# ---------------------------------------------------------------------- Firefox
# The same bar as our own windows (layer/starx/app.py): 40 dots of cardboard, and a tab that reaches down around the
# island. The island is as wide as the screen asks for, so the tab is made of three pieces around the middle.
FIREFOX = """/* JStarx: Firefox's top bar is cardboard and steps around the Dynamic Island (made by tools/make_look.py). */

:root {
%(white)s
  /* the scale of the screen, like StarX.fit: 1 on a screen that is 1920 dots wide */
  --jx-island: clamp(184px, 12.84vw, 401px);
  --jx-tab: max(58px, 3.16vw);            /* how far the tab reaches down */
  --jx-half: calc(var(--jx-island) / 2 + 12px);
  --tab-border-radius: 0px !important; --toolbarbutton-border-radius: 0px !important; --urlbar-icon-border-radius: 0px !important;
  --arrowpanel-border-radius: 0px !important; --panel-border-radius: 0px !important; --arrowpanel-menuitem-border-radius: 0px !important;
  --arrowpanel-background: var(--jx-paper) !important; --arrowpanel-color: var(--jx-text) !important; --arrowpanel-border-color: var(--jx-line) !important;
  --panel-background: var(--jx-paper) !important; --panel-color: var(--jx-text) !important; --panel-border-color: var(--jx-line) !important;
  --toolbar-bgcolor: var(--jx-paper) !important; --toolbar-color: var(--jx-text) !important; --toolbarbutton-icon-fill: var(--jx-text) !important;
  --toolbarbutton-hover-background: #ffc52e !important; --toolbarbutton-active-background: #ffc52e !important;
  --tab-selected-bgcolor: var(--jx-paper) !important; --tab-selected-textcolor: var(--jx-text) !important;
  --lwt-accent-color: var(--jx-bar) !important; --lwt-text-color: var(--jx-text) !important;
}
@media (prefers-color-scheme: dark) {
  :root {
%(night)s
  }
}

#navigator-toolbox { background: var(--jx-paper) !important; color: var(--jx-text) !important; border-bottom: 2px solid var(--jx-line) !important; font-family: "Barlow Semi Condensed", sans-serif; }
#TabsToolbar, #titlebar { background: none !important; }
#toolbar-menubar { background: var(--jx-bar) !important; color: var(--jx-text) !important; }
:root:not([inFullscreen]) #TabsToolbar { min-height: 40px !important; max-height: 40px !important; }
#TabsToolbar { background: linear-gradient(var(--jx-line), var(--jx-line)) left bottom / 100%% 2px no-repeat, var(--jx-bar) !important; color: var(--jx-text) !important; }
#TabsToolbar:-moz-window-inactive { background: linear-gradient(var(--jx-line), var(--jx-line)) left bottom / 100%% 2px no-repeat, var(--jx-idle) !important; }

/* a full window: tabs on the left of the island, the buttons of the window on the right, and the tab around it */
:root[sizemode="maximized"] #navigator-toolbox { position: relative; }
:root[sizemode="maximized"] #TabsToolbar { display: flex !important; }
:root[sizemode="maximized"] #TabsToolbar .toolbar-items { flex: 1 1 auto !important; max-width: calc(50vw - var(--jx-half) - 30px) !important; }
:root[sizemode="maximized"] #TabsToolbar .titlebar-buttonbox-container { margin-inline-start: auto !important; }
:root[sizemode="maximized"] #nav-bar { margin-top: calc(var(--jx-tab) - 40px + 2px) !important; }
:root[sizemode="maximized"] #TabsToolbar {
  background:
    linear-gradient(var(--jx-bar), var(--jx-bar)) center bottom / calc(2 * var(--jx-half) + 24px) 2px no-repeat,
    linear-gradient(var(--jx-line), var(--jx-line)) left bottom / 100%% 2px no-repeat, var(--jx-bar) !important;
}
:root[sizemode="maximized"] #TabsToolbar:-moz-window-inactive {
  background:
    linear-gradient(var(--jx-idle), var(--jx-idle)) center bottom / calc(2 * var(--jx-half) + 24px) 2px no-repeat,
    linear-gradient(var(--jx-line), var(--jx-line)) left bottom / 100%% 2px no-repeat, var(--jx-idle) !important;
}
:root[sizemode="maximized"] #navigator-toolbox {
  background:
    var(--jx-left) calc(50%% - var(--jx-half) - 7px) 40px / 14px calc(var(--jx-tab) - 40px) no-repeat,
    var(--jx-right) calc(50%% + var(--jx-half) + 7px) 40px / 14px calc(var(--jx-tab) - 40px) no-repeat,
    linear-gradient(var(--jx-line), var(--jx-line)) center calc(var(--jx-tab) - 2px) / calc(2 * var(--jx-half)) 2px no-repeat,
    linear-gradient(var(--jx-bar), var(--jx-bar)) center 40px / calc(2 * var(--jx-half)) calc(var(--jx-tab) - 40px) no-repeat,
    var(--jx-paper) !important;
}
:root[sizemode="maximized"] #navigator-toolbox:-moz-window-inactive {
  background:
    var(--jx-left-idle) calc(50%% - var(--jx-half) - 7px) 40px / 14px calc(var(--jx-tab) - 40px) no-repeat,
    var(--jx-right-idle) calc(50%% + var(--jx-half) + 7px) 40px / 14px calc(var(--jx-tab) - 40px) no-repeat,
    linear-gradient(var(--jx-line), var(--jx-line)) center calc(var(--jx-tab) - 2px) / calc(2 * var(--jx-half)) 2px no-repeat,
    linear-gradient(var(--jx-idle), var(--jx-idle)) center 40px / calc(2 * var(--jx-half)) calc(var(--jx-tab) - 40px) no-repeat,
    var(--jx-paper) !important;
}

/* the tabs are sheets in the folder: the open one is white and runs into the page */
.tabbrowser-tab { min-height: 40px !important; padding-inline: 0 !important; font-weight: 600; }
.tabbrowser-tab .tab-background { margin-block: 5px 0 !important; border: 2px solid transparent !important; border-bottom: 0 !important; border-radius: 0 !important; box-shadow: none !important; outline: none !important; }
.tabbrowser-tab:hover .tab-background:not([selected]) { background: var(--jx-bar-2) !important; }
.tabbrowser-tab .tab-background[selected] { background: var(--jx-paper) !important; border-color: var(--jx-line) !important; }
.tabbrowser-tab .tab-content { padding-top: 4px !important; }
.tabbrowser-tab::before, .tabbrowser-tab::after { border: none !important; }
.tab-close-button, .toolbarbutton-icon, .toolbarbutton-badge-stack { border-radius: 0 !important; }

/* the address, and what opens under it */
#nav-bar, #PersonalToolbar { background: transparent !important; color: var(--jx-text) !important; border: none !important; box-shadow: none !important; }
#urlbar-background, #searchbar { background: var(--jx-field) !important; border: 2px solid var(--jx-line) !important; border-radius: 0 !important; box-shadow: none !important; outline: none !important; }
#urlbar[focused="true"] > #urlbar-background, #urlbar[focused] > #urlbar-background { box-shadow: inset 0 -4px 0 #ffc52e !important; }
#urlbar, .searchbar-textbox { color: var(--jx-text) !important; }
#nav-bar toolbarbutton:hover > .toolbarbutton-icon, #nav-bar toolbarbutton:hover > .toolbarbutton-badge-stack { color: #14181a !important; fill: #14181a !important; }
.urlbarView-row[selected] > .urlbarView-row-inner, .urlbarView-row[selected] .urlbarView-row-inner { background: #ffc52e !important; color: #14181a !important; border-radius: 0 !important; }
.urlbarView-row, .urlbarView-row-inner { border-radius: 0 !important; }
panel, menupopup { --panel-shadow: none !important; }
"""

CLAUDE = """/* The Claude window: no browser bars, so it feels like an app. The window manager draws its title bar
   (made by tools/make_look.py). */
#TabsToolbar, #nav-bar, #PersonalToolbar, #sidebar-box, #toolbar-menubar { visibility: collapse !important; }
#navigator-toolbox { border: 0 !important; min-height: 0 !important; }
"""


def slant(side, fill, ink):
    """One slanted side of the tab: 14 dots wide, as high as it has to be."""
    d = ("M0 0H14V18H14z", "M0 -1L14 17") if side == "left" else ("M0 0H14L0 18z", "M14 -1L0 17")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="18" viewBox="0 0 14 18" preserveAspectRatio="none">'
           f'<path d="{d[0]}" fill="{fill}"/><path d="{d[1]}" fill="none" stroke="{ink}" stroke-width="2"/></svg>')
    return f'url("data:image/svg+xml,{urllib.parse.quote(svg)}")'


def firefox(pal):
    def names(c):
        rows = [("line", c["line"]), ("bar", c["folder"]), ("bar-2", c["folder_2"]), ("idle", c["idle"]), ("paper", c["paper"]), ("text", c["text"]), ("field", c["field"])]
        rows += [(s + kind, slant(s, c[fill], c["line"])) for s in ("left", "right") for kind, fill in (("", "folder"), ("-idle", "idle"))]
        return "\n".join(f"  --jx-{k}: {v};" for k, v in rows)
    return FIREFOX % {"white": names(pal["white"]), "night": re.sub("^", "  ", names(pal["night"]), flags=re.M)}


# ---------------------------------------------------------------------- the terminal on Wayland
def foot(c):
    import sys
    sys.path.insert(0, os.path.join(ROOT, "layer"))
    from starx.apps import TERM_COLOURS as t
    rows = [f"regular{i}={t[i]}" for i in range(8)] + [f"bright{i}={t[i + 8]}" for i in range(8)]
    return ("# The terminal in the JStarx look (made by tools/make_look.py). Your own ~/.config/foot/foot.ini comes first.\n"
            f"font=JetBrains Mono:size=12\npad=14x12\ntitle=Terminal\n\n"
            f"[colors-dark]\ncursor={c['screen'][1:]} {c['yellow'][1:]}\nbackground={c['screen'][1:]}\nforeground={c['screen_text'][1:]}\n" + "\n".join(rows) + "\n")


def write(path, text):
    path = os.path.join(ASSETS, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    pal = palettes()
    gtk = {}
    for paper, c in pal.items():
        about = "windows and programs on %s paper" % paper
        c = dict(c, about=about, base="gtk-contained.css" if paper == "white" else "gtk-contained-dark.css")
        gtk[paper] = GTK % c
        theme = "themes/JStarx" + ("-night" if paper == "night" else "")
        write(theme + "/openbox-3/themerc", OPENBOX % dict(c, buttons=openbox_buttons(c)))
        write(theme + "/labwc/themerc", LABWC % c)
        for name in ("close", "iconify", "max", "max_toggled"):
            write(f"{theme}/openbox-3/{name}.xbm", xbm(name))
            for who, back, ink in (("-active", c["paper"], c["glyph"]), ("-inactive", c["paper"], c["glyph"])):
                write(f"{theme}/labwc/{name}{who}.svg", labwc_button(name, back, ink, c["line"]))
                hot = (c["red"], "#ffffff") if name == "close" else (c["yellow"], "#14181a")
                write(f"{theme}/labwc/{name}_hover{who}.svg", labwc_button(name, hot[0], hot[1], c["line"]))
    for theme, light, dark in (("JStarx", "white", "night"), ("JStarx-night", "night", "night")):
        write(f"themes/{theme}/gtk-3.0/gtk.css", gtk[light])
        write(f"themes/{theme}/gtk-3.0/gtk-dark.css", gtk[dark])
    write("firefox/userChrome.css", firefox(pal))
    write("claude/userChrome.css", CLAUDE)
    write("foot.ini", foot(pal["white"]))
    print("wrote", ", ".join(sorted(os.listdir(ASSETS))), "in layer/assets")


if __name__ == "__main__":
    main()
