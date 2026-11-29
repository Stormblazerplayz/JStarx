# The Jetson's own kernel: NVIDIA L4T Linux 4.9.337-tegra (the kernel the Jetson Nano starts from
# its eMMC, see `uname -a` on the board). The JStarx image's kernel modules must match this kernel,
# so the image is built from the same source (OE4T mirror of NVIDIA's L4T 32.7.4 kernel) and the
# same default config (tegra_defconfig), which gives the same version string 4.9.337-tegra.
{ lib, stdenv, runCommand, linuxManualConfig, fetchgit, kernelPatches ? [ ], features ? { }, randstructSeed ? "" }:

let
  src = fetchgit {
    url = "https://github.com/OE4T/linux-tegra-4.9";
    rev = "78abfa9d9f4c9bc47c91b64a4f1a02952b67db0e";   # branch l4t/l4t-r32.7.4-4.9 (SUBLEVEL 337)
    sha256 = "19vf13bdilkniqk1x9cpx9k3glhfn141mdhjd9j6rh315yr0c1zc";
  };
in
(linuxManualConfig {
  inherit lib stdenv;
  # NixOS checks the kernel options by reading the config file; without this it sees an empty config.
  allowImportFromDerivation = true;
  version = "4.9.337";
  modDirVersion = "4.9.337-tegra";
  inherit src kernelPatches;
  # NVIDIA's default config plus the options NixOS needs (see jetson-4.9.fragment)
  # (options the fragment sets are first removed from NVIDIA's file, so no option is defined twice)
  configfile = runCommand "jstarx-jetson-4.9-config" { } ''
    names=$(sed -E 's/^(CONFIG_[A-Z0-9_]+)=.*/\1/' ${./jetson-4.9.fragment} | paste -sd'|' -)
    grep -v -E "^(# )?($names)[= ]" ${src}/arch/arm64/configs/tegra_defconfig > $out
    cat ${./jetson-4.9.fragment} >> $out
  '';
  extraMeta = {
    description = "NVIDIA L4T kernel 4.9.337-tegra for the Jetson Nano (JStarx)";
    platforms = [ "aarch64-linux" ];
  };
}).overrideAttrs (old: {
  # NVIDIA's Xavier Ethernet driver and Tegra firmware driver live in NVIDIA's separate overlay repos,
  # which are not in this source. The Nano does not use them, so their menu entries are removed.
  postPatch = (old.postPatch or "") + ''
    sed -i '/drivers\/net\/ethernet\/nvidia\/eqos\/Kconfig/d' drivers/net/ethernet/nvidia/Kconfig
    sed -i '/drivers\/firmware\/tegra\/Kconfig/d' arch/arm64/Kconfig
    # This defconfig builds no device trees, so the copy step has nothing to copy. The Jetson already
    # has its own device tree on the eMMC, so the image does not need one.
    sed -i 's|^[[:space:]]*cp -u \$(DTB_OBJS) \$(DTBO_OBJS) arch/arm64/boot/dts/.*|\ttrue|' arch/arm64/boot/dts/Makefile
  '';
})
