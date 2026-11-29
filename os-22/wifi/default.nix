# Wi-Fi modules for the Jetson's own kernel, NVIDIA 4.9.337-tegra (see os-22/kernel/default.nix).
# The full kernel does not build from the public source (NVIDIA's overlay repos are missing), but the
# Wi-Fi code does not need them. So this builds only cfg80211, mac80211 and the Atheros ath9k_htc
# driver (USB Wi-Fi adapters such as the TP-Link TL-WN722N v1) against the same source and config.
{ lib, stdenv, buildPackages, runCommand, fetchgit, bc, bison, flex, perl }:

let
  src = fetchgit {
    url = "https://github.com/OE4T/linux-tegra-4.9";
    rev = "78abfa9d9f4c9bc47c91b64a4f1a02952b67db0e";
    sha256 = "19vf13bdilkniqk1x9cpx9k3glhfn141mdhjd9j6rh315yr0c1zc";
  };
  # NVIDIA's default config plus the options the fragment sets (same file the kernel uses)
  config = runCommand "jstarx-jetson-4.9-config" { } ''
    names=$(sed -E 's/^(CONFIG_[A-Z0-9_]+)=.*/\1/' ${../kernel/jetson-4.9.fragment} | paste -sd'|' -)
    grep -v -E "^(# )?($names)[= ]" ${src}/arch/arm64/configs/tegra_defconfig > $out
    cat ${../kernel/jetson-4.9.fragment} >> $out
  '';
  mk = "make ARCH=arm64 CROSS_COMPILE=${stdenv.cc.targetPrefix} HOSTCC=${buildPackages.stdenv.cc}/bin/cc";
in
stdenv.mkDerivation {
  pname = "jstarx-wifi-modules";
  version = "4.9.337-tegra";
  inherit src;
  nativeBuildInputs = [ bc bison flex perl ];
  configurePhase = ''
    runHook preConfigure
    # The same source fixes as the kernel: NVIDIA's overlay menus that are missing from this source
    sed -i '/drivers\/net\/ethernet\/nvidia\/eqos\/Kconfig/d' drivers/net/ethernet/nvidia/Kconfig
    sed -i '/drivers\/firmware\/tegra\/Kconfig/d' arch/arm64/Kconfig
    cp ${config} .config
    ${mk} olddefconfig
    runHook postConfigure
  '';
  buildPhase = ''
    runHook preBuild
    ${mk} -j$NIX_BUILD_CORES modules_prepare
    ${mk} -j$NIX_BUILD_CORES M=net/wireless modules
    ${mk} -j$NIX_BUILD_CORES M=net/mac80211 modules
    ${mk} -j$NIX_BUILD_CORES M=drivers/net/wireless/ath modules
    runHook postBuild
  '';
  installPhase = ''
    runHook preInstall
    dest=$out/lib/modules/4.9.337-tegra/extra
    mkdir -p $dest
    find net/wireless net/mac80211 drivers/net/wireless/ath -name '*.ko' -exec cp {} $dest/ \;
    ls $dest
    runHook postInstall
  '';
  dontFixup = true;
  meta = {
    description = "Wi-Fi drivers (cfg80211, mac80211, ath9k_htc) for the Jetson NVIDIA 4.9.337-tegra kernel";
    platforms = [ "aarch64-linux" ];
  };
}
