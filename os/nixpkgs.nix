# The exact NixOS 26.05 package set JStarx is built from (pinned so every build is the same).
# It has to be called "source": Nix reads and copies all its 30,000 files at every install otherwise (a minute on an SD card).
builtins.fetchTarball {
  name = "source";
  url = "https://releases.nixos.org/nixos/26.05/nixos-26.05.15079.0dc498bfe49b/nixexprs.tar.xz";
  sha256 = "11bidflcplzwprk6wzpgg1ypx3qsb990l8mybcrmg1ggypmmjf25";
}
