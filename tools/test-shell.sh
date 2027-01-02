#!/usr/bin/env bash
# Run the JStarx desk on a screen that is not there (labwc, Wayland) and take a picture of every part of it.
# Usage: tools/test-shell.sh OUTDIR [WIDTHxHEIGHT]
# Needs: labwc, grim, wlr-randr, dbus, and python3 with PyGObject, WebKit2GTK 4.1 and gtk-layer-shell
# (or a ready-made one: STARX_PYTHON=/path/to/starx-python).
# EXTRA_STEPS='ctl launch paint; snap 20-paint 6' adds steps of your own.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mkdir -p "${1:-/tmp/starx-test}" && cd "${1:-/tmp/starx-test}" && pwd)"
RES="${2:-1920x1080}"
XDG_RUNTIME_DIR="$(mktemp -d)"; export XDG_RUNTIME_DIR; chmod 700 "$XDG_RUNTIME_DIR"
HOME="${TEST_HOME:-$(mktemp -d)}"; export HOME
unset DISPLAY WAYLAND_DISPLAY XDG_CONFIG_HOME XDG_DATA_HOME
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1 LIBGL_ALWAYS_SOFTWARE=1
export JSTARX_LAYER="$ROOT/layer" STARX_APP_BIN="$ROOT/layer/bin/starx-app" STARX_TEST=1 GTK_THEME=JStarx XDG_SESSION_TYPE=wayland
export STARX_NO_WELCOME="${STARX_NO_WELCOME:-1}" STARX_CONSOLE=1
export WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1
export JSTARX_RUN="${JSTARX_RUN:-$XDG_RUNTIME_DIR/system}" JSTARX_STATE="${JSTARX_STATE:-$XDG_RUNTIME_DIR/state}"
mkdir -p "$JSTARX_RUN" "$HOME/.local/share/fonts"
ln -sfn "$ROOT/layer/assets/fonts" "$HOME/.local/share/fonts/jstarx"
export PATH="$ROOT/layer/bin:$PATH"
LABWC_CONFIG="${LABWC_CONFIG:-$ROOT/os/config/labwc}"

snap() { sleep "${2:-3}"; grim "$OUT/$1.png" && echo "picture $1"; }
ctl() { starx-ctl "$@" >/dev/null 2>&1; }

run() {
  labwc -C "$LABWC_CONFIG" > "$OUT/labwc.log" 2>&1 &
  for _ in $(seq 1 40); do
    sleep 0.25
    for s in "$XDG_RUNTIME_DIR"/wayland-[0-9]; do [ -S "$s" ] && export WAYLAND_DISPLAY="${s##*/}"; done
    [ -n "${WAYLAND_DISPLAY:-}" ] && break
  done
  [ -n "${WAYLAND_DISPLAY:-}" ] || { echo "labwc did not start, see $OUT/labwc.log"; return 1; }
  wlr-randr --output HEADLESS-1 --custom-mode "$RES" >/dev/null 2>&1
  starx-shell > "$OUT/shell.log" 2>&1 &
  for _ in $(seq 1 120); do sleep 0.5; starx-ctl health 2>/dev/null | grep -q '"healthy": true' && break; done
  echo "health: $(starx-ctl health 2>&1)"
  snap 01-desk 4
  for card in launchpad start control spark power welcome; do
    ctl "$card"; snap "02-$card" 3; ctl close; sleep 1.2
  done
  ctl notify '{"summary":"Training finished","body":"tiny-gpt reached epoch 50 with loss 1.21","app":"AI Center","icon":"chip"}'
  snap 03-message 1.5; sleep 6
  ctl osd volume; snap 04-volume 1; sleep 2
  for app in settings store ai spark snake; do
    ctl launch "$app"; snap "05-$app" 6
  done
  eval "${EXTRA_STEPS:-true}"
  kill %2 2>/dev/null; sleep 0.5; kill %1 2>/dev/null; sleep 0.5
}
export OUT RES LABWC_CONFIG EXTRA_STEPS
export -f snap ctl run
DBUS_CONF="$(dirname "$(dirname "$(readlink -f "$(command -v dbus-daemon)")")")/share/dbus-1/session.conf"
if [ -f "$DBUS_CONF" ]; then dbus-run-session --config-file="$DBUS_CONF" -- bash -c run; else dbus-run-session -- bash -c run; fi
