# Should the JStarx boot screen be shown this time? Ends with 0 for yes and 1 for no.
#
# On this board the boot screen and the desktop draw into the same picture memory, one after the other. If some screen
# stayed black because of that, nobody could see how to switch the boot screen off. So JStarx finds out by itself: it
# shows the boot screen once and keeps it only if somebody used the desktop after it. The desktop writes the number
# of the start into the file "seen" after a few clicks on its buttons, which nobody manages on a black screen.
#
# The note in /var/lib/jstarx/boot-screen says what happened last time:
#   (nothing)      show it, and write down "trying" with the number of this start
#   trying N       used in start N: it works. Not used: leave it out this time, and write down "without"
#   without N      used in start N: it only works without the boot screen, so leave it out from now on.
#                  Not used either: nobody was there, try again
#   works, off     stays like this. (Settings, Screen writes "off" or "again" when somebody switches it.)
#
# With the word "leaving" it answers for the picture while the board restarts or switches off: only where the boot
# screen works, or is being tried right now.
NOTE=${JSTARX_BOOT_SCREEN:-/var/lib/jstarx/boot-screen}
SEEN=${JSTARX_SEEN:-/home/storm/.local/share/jstarx/seen}
START=${JSTARX_BOOT_ID:-/proc/sys/kernel/random/boot_id}

first_line() {
  line=""
  [ -f "$1" ] && read -r line < "$1"
  echo "$line"
}

this=$(first_line "$START")
seen=$(first_line "$SEEN")
note=$(first_line "$NOTE")
last=${note#* }

if [ "${1:-}" = leaving ]; then
  case "$note" in works | "trying "*) exit 0 ;; *) exit 1 ;; esac
fi

decide() {   # the new note, and whether to show the boot screen
  mkdir -p "${NOTE%/*}"
  if echo "$1" > "$NOTE.new" && mv "$NOTE.new" "$NOTE"; then
    sync       # written to the card now, so it counts even if this start crashes
    exit "$2"
  fi
  exit 1       # cannot remember what happens, so do not try anything
}

case "$note" in
  works) exit 0 ;;
  off) exit 1 ;;
  "trying "*) if [ -n "$last" ] && [ "$seen" = "$last" ]; then decide works 0; else decide "without $this" 1; fi ;;
  "without "*) if [ -n "$last" ] && [ "$seen" = "$last" ]; then decide off 1; else decide "trying $this" 0; fi ;;
  *) decide "trying $this" 0 ;;
esac
