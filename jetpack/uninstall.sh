#!/usr/bin/env bash
# Takes JStarx off a Jetson Nano with JetPack 4.6.1 again. On the Jetson, run:
#   sudo ./uninstall.sh
# To try it on a test install (see install.sh):
#   ./uninstall.sh --root DIR
#
# Your own things stay: everything in your home folder (also your notes and the settings of the desk, in
# ~/.config/jstarx and ~/.local/share/jstarx), and the programs that came from Ubuntu, such as Firefox and openbox.
set -euo pipefail

ROOT=""

fail() { echo "uninstall.sh: $*" >&2; exit 1; }
warn() { echo "uninstall.sh: warning: $*" >&2; }

while [ $# -gt 0 ]; do
  case "$1" in
    --root)
      [ $# -ge 2 ] || fail "--root needs a folder"
      ROOT="${2%/}"
      [ -d "$ROOT" ] || fail "there is no folder $ROOT"
      shift 2 ;;
    -h|--help)
      echo "usage: sudo ./uninstall.sh     or     ./uninstall.sh --root DIR"
      exit 0 ;;
    *)
      fail "unknown option: $1" ;;
  esac
done
[ -n "$ROOT" ] || [ "$(id -u)" -eq 0 ] || fail "run it with sudo: sudo ./uninstall.sh"
# the SD card images are JStarx: only the version that install.sh put on top of JetPack can be taken off
[ -f "$ROOT/opt/jstarx/VERSION" ] || fail "JStarx is not installed here (no $ROOT/opt/jstarx)"

# 1. Stop it (this also gives the swap file and the compressed memory back)
if [ -z "$ROOT" ]; then
  for unit in jstarx-starxd jstarx-swap jstarx-zram; do
    systemctl disable --now "$unit.service" || warn "$unit could not be stopped"
  done
  # a swap file that is still in use must not be deleted
  if grep -q '^/var/lib/jstarx-swapfile ' /proc/swaps; then
    fail "the swap file is still in use. Close some programs, or restart the Jetson, and run this again."
  fi
fi

# 2. Take the files away
for unit in jstarx-starxd jstarx-swap jstarx-zram; do rm -f "$ROOT/etc/systemd/system/$unit.service"; done
rm -f "$ROOT/etc/sysctl.d/90-jstarx.conf" "$ROOT/etc/tmpfiles.d/jstarx.conf" "$ROOT/usr/share/xsessions/jstarx.desktop" \
  "$ROOT/var/lib/jstarx-swapfile"
rm -rf "$ROOT/opt/jstarx" "$ROOT/etc/jstarx" "$ROOT/var/lib/jstarx" "$ROOT/run/jstarx" \
  "$ROOT/usr/share/themes/JStarx" "$ROOT/usr/share/themes/JStarx-night" "$ROOT/usr/local/share/fonts/jstarx"

# 3. Tell the system
if [ -z "$ROOT" ]; then
  systemctl daemon-reload
  if getent group jstarx >/dev/null; then groupdel jstarx || warn "the group jstarx could not be deleted"; fi
  echo "JStarx is gone. Log out and choose another desktop at the login screen, then restart the Jetson once."
else
  echo "JStarx is gone from $ROOT."
fi
