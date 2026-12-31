#!/sbin/busybox sh
# JStarx start-up for the Jetson. The Jetson's own start-up runs this file as /sbin/init.
# It starts the newest installed system. If a new system does not reach the desktop twice in a
# row, it goes back to the last one that did, so a bad update cannot leave the board stuck.
#
# Files in /boot/jstarx-board:  next  = the system to start     good = the last one that worked
#                               tries = starts of "next" so far  bad  = a system that failed
# busybox is a real file in /sbin (not in /nix/store), so cleaning up old systems never removes it.
B=/sbin/busybox
S=/boot/jstarx-board

$B mount -o remount,rw / 2>/dev/null

first_line() {
  line=""
  [ -f "$1" ] && read -r line < "$1"
  echo "$line"
}

next=$(first_line "$S/next")
good=$(first_line "$S/good")

if [ -n "$next" ] && [ "$next" != "$good" ]; then
  tries=$(first_line "$S/tries")
  case "$tries" in ''|*[!0-9]*) tries=0 ;; esac
  tries=$((tries + 1))
  if [ "$tries" -gt 2 ] || [ ! -x "$next/init" ]; then
    echo "JStarx: the new system did not start, going back to the last good one"
    echo "$next" > "$S/bad"
    echo "$good" > "$S/next"
    next=$good
    tries=0
  fi
  echo "$tries" > "$S/tries"
  $B sync   # written to the card now, so the try counts even if this start crashes
fi

[ -x "$next/init" ] || next=$good
[ -x "$next/init" ] || next=@factory@   # the system the card was flashed with
exec "$next/init" "$@"
