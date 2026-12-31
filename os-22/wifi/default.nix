# Wi-Fi drivers for the Jetson's own kernel, NVIDIA L4T 4.9.337-tegra.
# - rtl8822ce: NVIDIA's driver for the board's built-in Realtek RTL8822CE card (the one the
#   JetPack Ubuntu uses, it calls itself rtl88x2ce)
# - ath9k_htc: USB adapters with the Atheros AR9271 chip, such as the TP-Link TL-WN722N v1
# The source is the OE4T copy of NVIDIA's L4T 32.7.5 kernel with NVIDIA's add-on folders merged in,
# and the settings are NVIDIA's own tegra_defconfig, which is how the board's kernel was built.
{ lib, stdenv, buildPackages, fetchgit, bc, bison, flex, perl }:

let
  src = fetchgit {
    url = "https://github.com/OE4T/linux-tegra-4.9";
    rev = "a8ca89dd604a88c3bbbf435666a43db34737565f";   # branch oe4t-patches-l4t-r32.7.5
    sha256 = "1wn6zc80l4hq0h2vlgwd6q6vq31mbyvb0v5c3zv9wcp9q6kkhvwa";
  };
  mk = "make ARCH=arm64 CROSS_COMPILE=${stdenv.cc.targetPrefix} HOSTCC=${buildPackages.stdenv.cc}/bin/cc";
  # the folders that hold the Wi-Fi code and what it needs
  dirs = [ "crypto" "net/wireless" "net/mac80211" "drivers/net/wireless/ath" "nvidia/drivers/net/wireless/realtek/rtl8822ce" ];
in
stdenv.mkDerivation {
  pname = "jstarx-wifi-modules";
  version = "4.9.337-tegra";
  inherit src;
  nativeBuildInputs = [ bc bison flex perl ];
  enableParallelBuilding = true;
  # NVIDIA's old code, compiled with a newer compiler, warns in many places
  NIX_CFLAGS_COMPILE = "";
  configurePhase = ''
    runHook preConfigure
    patchShebangs scripts
    ${mk} tegra_defconfig
    # the board's kernel calls itself 4.9.337-tegra
    ./scripts/config --set-str LOCALVERSION -tegra --disable LOCALVERSION_AUTO
    ${mk} olddefconfig
    runHook postConfigure
  '';
  buildPhase = ''
    runHook preBuild
    ${mk} -j$NIX_BUILD_CORES modules_prepare
    for dir in ${lib.concatStringsSep " " dirs}; do
      ${mk} -j$NIX_BUILD_CORES M=$dir modules
    done
    runHook postBuild
  '';
  installPhase = ''
    runHook preInstall
    dest=$out/lib/modules/4.9.337-tegra/extra
    mkdir -p $dest
    for dir in ${lib.concatStringsSep " " dirs}; do
      find $dir -name '*.ko' -exec cp {} $dest/ \;
    done
    # stop here if a driver is missing, rather than shipping an image without Wi-Fi
    for module in rtl8822ce cfg80211 mac80211 ath9k_htc; do
      test -f $dest/$module.ko || { echo "missing $module.ko"; exit 1; }
    done
    ls $dest
    runHook postInstall
  '';
  dontFixup = true;
  meta = {
    description = "Wi-Fi drivers for the Jetson NVIDIA 4.9.337-tegra kernel";
    platforms = [ "aarch64-linux" ];
  };
}
