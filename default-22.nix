# Build JStarx OS (no flakes needed):
#
#   nix-build default-22.nix -A sdImage        the SD card image for the Jetson Nano  -> result/sd-image/*.img
#   nix-build default-22.nix -A wifiModules    just the Wi-Fi drivers for the board's kernel
#   nix-build default-22.nix -A sparkEngine    just the engine of Spark (llama.cpp)
#   nix-shell default-22.nix -A deskShell      everything to try the board's desk on this PC (tools/test-desk-x11.py)
#
# Works on an x86_64 Linux PC (the kernel is cross-compiled, everything else comes from the
# NixOS cache; small JStarx packages build through QEMU, see README) or on an ARM64 machine.
{ nixpkgs ? import ./os-22/nixpkgs.nix
, buildSystem ? builtins.currentSystem
}:

let
  pkgsBuild = import nixpkgs { system = buildSystem; };
  # These two are made for the board's processor on the PC itself (its own compiler is much faster than QEMU)
  forBoard = if buildSystem == "aarch64-linux" then pkgsBuild else pkgsBuild.pkgsCross.aarch64-multiplatform;
  wifiModules = forBoard.callPackage ./os-22/wifi { };
  sparkEngine = forBoard.callPackage ./os-22/llama { };

  mkSystem = extraModules: import "${nixpkgs}/nixos/lib/eval-config.nix" {
    system = "aarch64-linux";
    specialArgs = { inherit wifiModules sparkEngine; nixpkgsSrc = nixpkgs; };
    modules = [ ./os-22/modules/jstarx.nix ./os-22/modules/image.nix ] ++ extraModules;
  };

  jstarx = mkSystem [ ];

  # The board's own versions of what the desk runs on, for the processor of this PC
  deskShell = pkgsBuild.mkShell {
    packages = with pkgsBuild; [
      xorg.xorgserver openbox xcompmgr hsetroot xorg.xsetroot xorg.xset xorg.xrandr xorg.xprop wmctrl xdotool
      imagemagick procps (python3.withPackages (ps: [ ps.pytest ps.numpy ]))
    ];
    STARX_PYTHON = "${pkgsBuild.callPackage ./os-22/pkgs/runtime.nix { }}/bin/starx-python";
  };
in
{
  inherit jstarx;
  inherit wifiModules sparkEngine deskShell;
  toplevel = jstarx.config.system.build.toplevel;
  sdImage = jstarx.config.system.build.sdImage;
}
