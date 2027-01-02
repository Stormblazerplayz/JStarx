# PROGRESS: the Bench look (JStarx 3.0)
Updated: 2027-01-02 · Pass 3

The request, in the user's words: "Keep going and overhaul the os with a completely new look".
Standing wishes: short answers, whole files, finish everything, check everything; no glow everywhere;
the concepts must not be too simple; things that are shown must be real.

The user did not choose between the three concepts (Bench, Console, Skyline). Bench was our choice.

## Ledger
1. [x] Own fonts, colours and parts kit -> layer/assets/fonts, layer/web/common/theme.css, starx.js
2. [x] Icons and logo redrawn -> tools/make_icons.py, layer/web/icons, logos/*.svg
3. [x] Five mats instead of wallpaper pictures -> layer/web/common/art.js
4. [x] Settings, app list, live numbers per core, page launch -> layer/starx/settings.py, apps.py, system.py, api.py
5. [x] Panels: tool rail on the left, island, overlay cards -> layer/starx/shell.py, layer/web/shell/rail.*
6. [x] App windows: cardboard title bar around the island -> layer/starx/app.py, layer/web/apps/app.css
7. [x] Desk (home screen) -> layer/web/shell/desktop.*
8. [x] Island -> layer/web/shell/island.*
9. [x] Overlay: every tool, start, controls, Spark, power, welcome -> layer/web/shell/overlay.*
10. [x] Settings, Star Store, AI Center, Spark -> layer/web/apps
11. [x] Games and store apps -> layer/web/games, layer/store/apps
12. [x] Firefox and Claude -> layer/assets/firefox, layer/assets/claude, layer/starx/look.py, layer/bin/starx-claude
13. [x] GTK, labwc, openbox, terminal, login screen -> tools/make_look.py, layer/assets/themes, os/config, os-22/config, jetpack
14. [x] Boot screen and kernel logo -> tools/make_boot_screen.js, os*/plymouth/jstarx, os-22/boot-screen.sh
15. [x] Both systems evaluate (26.05 and the 22.05 board image), JetPack installer follows
16. [x] Tests updated, new ones added, and proven able to fail (more than 220 breaks on purpose; where none was noticed the tests were extended)
17. [x] Looked at in the real WebKit at 1280x720, 1920x1080, 2560x1440, and in an emulated board without a graphics card
18. [x] The update from 2.0.1 (what the board has now) to 3.0.0 and back, by the updater of 2.0.1 -> emulated board
19. [x] Four outside reviews (pages and words; services and races; system and updates; the last changes), everything found is fixed
20. [~] Version 3.0.0, README -- done; push, watched build, pull request text -- open

## Pass 1
Foundation, the Python side, all pages, apps, games, system files, tests.

## Pass 2
The whole card image ran in an emulated PC that has only a plain screen memory, like the Jetson. What that showed, and is fixed:
blank panels on a machine without a graphics card, a screen that went black for a moment whenever a card closed, an empty
desk for a moment when the computer was busy, a first start that did not use the whole card, and a boot screen that stopped.
Versions that do not start, or whose desk stops again and again, now go back by themselves (tried with two broken ones).

## Pass 3
Three fresh reviewers read everything, and the emulated board was used for real work. Fixed because of that:
- Updates: a version is only kept once its desk has appeared; starts without a screen do not count; two updates at once do not
  hurt each other; the desk and its system come and go together.
- Repair: damaged parts of the system are really replaced (from cache.nixos.org or our release), and damage in an old version
  that never starts is not reported any more. Tried by damaging three files.
- After a crash the desk came back after 88 seconds, because systemd first saved the memory of the crashed program. Now 31 (in the
  emulator). The supervisor and the session no longer use the time of day, which jumps when a Jetson gets online.
- A program that hangs at a restart gets 20 seconds instead of 90 (lightdm did that once in about twenty restarts).
- StarAI: jobs really stand still when paused (the 4.9 kernel cannot freeze them), go on after a power cut, run as the person, and
  the power chip that always says 100 degrees no longer stops every job.
- Spark: the engine is on the board image; talks are kept; an answer that was cut off can go on.
- Star Store: an app is there after seconds instead of a minute (Nix copied its 30,000 files each time: see "source" in
  os*/nixpkgs.nix), Remove works with the board's Nix, and the reason of a failed install stays on the page.
- Apps start quicker: Python's ready-made code is part of the system (os*/pkgs/runtime.nix, layer.nix) and of desk updates.
- Letters have the same size on every screen (bridge.py sets 96 dpi); a new app window waits for its letters.
A fourth reviewer then looked at those last changes. Fixed because of that (repair.py, sysupdate.py, layers.py):
- An update reads its new files back from the card before anything starts from them. Nix stores equal files only once and compares
  only their sizes, so a damaged file of the old version could take the place of a good new one. Tried in the emulated board.
- The deep check also finds and replaces files that cannot be read any more. Nix gives up at the first one and does not name it.
- On the 26.05 image and on JetPack a downloaded desk could not be opened by the person: the built-in one started without a word.
  Now it can, its ready-made code has checksums, and a newer desk that comes with the system wins over an old download.
- Other programs no longer get the desk's own Python parts (GIMP's plug-ins stopped because of them).
- The Star Store says why something failed also when no sheet is there to show it.

## Next, in order
1. Try it on the real Jetson Nano: speed, Wi-Fi, heat, the beeping, and whether its kernel tells when a screen is plugged in
   (`cat /sys/class/extcon/*/state`, board.py reads HDMI=0 or HDMI=1 there; without it every start counts, as before).
2. Keep the click tests and the emulated board in tools/ (they live outside of the repository now).
3. Title bars and the island could grow on 4K screens; now they keep their normal size there.
4. The notes in concepts/trash-and-island.md: trash can, black hole, drop places on the island.

## Known broken
- Nothing of 3.0 has run on the real Jetson Nano; speed there is an estimate.
- Spark cannot answer before its model release also has a tokenizer.json (the release holds only sft_best.pt).
- Not tried: Firefox on the Wayland desktop. Installing and removing an app from the Star Store was tried in the emulated board only.
- The Star Store has fewer apps on the board: nixpkgs 22.05 has no claude-code, and its PyTorch is marked as broken for ARM.

## How to verify
    /usr/bin/python3.12 -m pytest -q -p no:cacheprovider tests          # all rules, without a screen
    python3 tools/make_manifest.py                                      # after every change in layer/
    tools/test-shell.sh                                                 # the real desk on a screen that is not there, with pictures
    nix-shell default-22.nix -A deskShell --run 'JSTARX_NEEDS_DESK=1 python3 -m pytest -q tests/test_desktop_x11.py'
    nix-shell default-22.nix -A deskShell --run 'python3 tools/test-desk-x11.py desk'    # the board's own programs: starts the desk, clicks, looks
The last two run on GitHub before every board update. If the desk does not appear there, no update is made.

Build the board's card image: `nix-build default-22.nix -A sdImage`, or let .github/workflows/build-image-2205.yml do it.
Everything that is made by a program has that program in tools/ (make_icons.py, make_look.py, make_boot_screen.js, make_store.py,
make_test_sheet.py, make_kernel_logo.py); tests/test_look.py complains when one of them was not run.
