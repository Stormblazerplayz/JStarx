# The JStarx boot screen on the Jetson board.
#
# Plymouth, the program that draws it, normally starts inside the system's own early start-up (the initrd). On this
# board that part belongs to NVIDIA and knows nothing about JStarx. So here the boot screen starts as soon as the JStarx
# system runs, and it stays until the desktop takes over.
{ lib, pkgs, ... }:

let
  plymouth = pkgs.plymouth;
  # NVIDIA's command line does not ask for a boot screen and lists a serial port, which would make Plymouth write text.
  # Plymouth gets these words instead. ignore-udev: draw at once, there is no graphics card to wait for.
  words = ''"--kernel-command-line=splash plymouth.ignore-serial-consoles plymouth.ignore-udev"'';
  check = pkgs.writeShellScript "jstarx-boot-screen-check" (builtins.readFile ../boot-screen.sh);
  leaving = mode: {
    path = [ pkgs.coreutils ];
    serviceConfig = {
      ExecCondition = "${check} leaving";
      ExecStart = [ "" "${plymouth}/sbin/plymouthd --mode=${mode} --attach-to-session ${words}" ];
      TimeoutStartSec = "10s";   # switching off never waits longer than this for a picture
    };
  };
in
{
  # The board has no graphics card that Plymouth could use, only the picture memory /dev/fb0. Plymouth looks for a card
  # first and then tries to use the card's name for the picture memory too, which fails. So it only gets the second way.
  environment.etc."plymouth/plugins".source = lib.mkForce (pkgs.runCommand "plymouth-plugins-fb0" { } ''
    cp -r ${plymouth}/lib/plymouth $out
    chmod -R u+w $out
    rm $out/renderers/drm.* $out/renderers/x11.*
  '');

  # Starting. It draws on screen 7, the same one as the desktop, so there is no text in between.
  systemd.services.plymouth-start = {
    wantedBy = [ "sysinit.target" ];
    path = [ pkgs.coreutils ];
    serviceConfig = {
      ExecCondition = "${check}";
      ExecStart = [ "" "${plymouth}/sbin/plymouthd --mode=boot --tty=tty7 --pid-file=/run/plymouth/pid --attach-to-session ${words}" ];
      TimeoutStartSec = "20s";
    };
  };

  # Once Plymouth runs, it hears that the card can be written. Then it notes how long starting took, and the next time
  # the tape measure knows how fast to roll out. (Normally Plymouth is there long before this service.)
  systemd.services.plymouth-read-write.after = [ "plymouth-start.service" ];

  # Everything the desktop needs is ready: the last picture stays on the screen, and Plymouth lets go of it.
  systemd.services.jstarx-boot-screen-done = {
    description = "Hand the screen from the boot screen to the desktop";
    wantedBy = [ "display-manager.service" ];
    after = [ "plymouth-start.service" "jstarx-repair.service" "systemd-user-sessions.service" ];
    before = [ "display-manager.service" "plymouth-quit.service" "plymouth-quit-wait.service" ];
    path = [ pkgs.coreutils plymouth ];
    serviceConfig = { Type = "oneshot"; RemainAfterExit = true; TimeoutStartSec = "20s"; };
    script = ''
      if timeout 3 plymouth --ping; then timeout 8 plymouth quit --retain-splash || true; fi
      # should it still be there, it must not draw over the desktop
      pid=$(cat /run/plymouth/pid 2>/dev/null || true)
      if [ -n "$pid" ] && [ "$(cat "/proc/$pid/comm" 2>/dev/null)" = plymouthd ]; then kill -9 "$pid" || true; fi
    '';
  };

  # The desktop's screen shows the cutting mat from its first moment, so the boot screen's mat seems to stay.
  # (hsetroot also tells xcompmgr about the picture. With xsetroot the screen would turn grey once that runs.)
  services.xserver.displayManager.setupCommands = ''
    ${pkgs.hsetroot}/bin/hsetroot -tile ${../../layer/assets/mat.png} || true
  '';

  # Restarting and switching off: the tape measure rolls back in.
  systemd.services.plymouth-reboot = leaving "reboot";
  systemd.services.plymouth-poweroff = leaving "shutdown";
  systemd.services.plymouth-halt = leaving "shutdown";
}
