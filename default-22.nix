# Build JStarx OS (no flakes needed):
#
#   nix-build default-22.nix -A sdImage        the SD card image for the Jetson Nano  -> result/sd-image/*.img
#   nix-build default-22.nix -A wifiModules    just the Wi-Fi drivers for the board's kernel
#
# Works on an x86_64 Linux PC (the kernel is cross-compiled, everything else comes from the
# NixOS cache; small JStarx packages build through QEMU, see README) or on an ARM64 machine.
{ nixpkgs ? import ./os-22/nixpkgs.nix
, buildSystem ? builtins.currentSystem
}:

let
  pkgsBuild = import nixpkgs { system = buildSystem; };
  wifiModules =
    if buildSystem == "aarch64-linux"
    then pkgsBuild.callPackage ./os-22/wifi { }
    else pkgsBuild.pkgsCross.aarch64-multiplatform.callPackage ./os-22/wifi { };

  mkSystem = extraModules: import "${nixpkgs}/nixos/lib/eval-config.nix" {
    system = "aarch64-linux";
    specialArgs = { inherit wifiModules; nixpkgsSrc = nixpkgs; };
    modules = [ ./os-22/modules/jstarx.nix ./os-22/modules/image.nix ] ++ extraModules;
  };

  jstarx = mkSystem [ ];
in
{
  inherit jstarx;
  inherit wifiModules;
  toplevel = jstarx.config.system.build.toplevel;
  sdImage = jstarx.config.system.build.sdImage;
}
