# Spark's engine for the board image: llama.cpp. NixOS 22.05 is older than llama.cpp, so JStarx builds it itself,
# from the same source as the one in the newer image (os/). Update both together.
# Only the three programs JStarx uses, for any 64-bit ARM processor (the Jetson Nano's Cortex-A57 has no extras),
# without the web page that llama-server can show.
{ lib, stdenv, fetchFromGitHub, cmake, ninja }:

let
  programs = [ "llama-server" "llama-quantize" "llama-tokenize" ];   # answers, makes models smaller, checks the tokenizer
in
stdenv.mkDerivation rec {
  pname = "jstarx-llama-cpp";
  version = "9190";

  # The same name and checksum as in nixpkgs 26.05, so this comes from cache.nixos.org
  src = fetchFromGitHub {
    owner = "ggml-org";
    repo = "llama.cpp";
    rev = "b${version}";
    hash = "sha256-zajArFzrLUUVsfG1xBttwzwaT9QNlKzDbvSxvof+FMQ=";
    leaveDotGit = true;
    postFetch = ''
      git -C "$out" rev-parse --short HEAD > $out/COMMIT
      find "$out" -name .git -print0 | xargs -0 rm -rf
    '';
  };

  patches = [ ./gcc9.patch ];   # two small functions that the ARM compiler of NixOS 22.05 does not have

  nativeBuildInputs = [ cmake ninja ];

  preConfigure = ''
    cmakeFlagsArray+=("-DLLAMA_BUILD_COMMIT=$(cat COMMIT)")
  '';
  cmakeFlags = [
    "-DLLAMA_BUILD_NUMBER=${version}"
    "-DGGML_NATIVE=OFF"            # not for the computer that builds it
    "-DBUILD_SHARED_LIBS=OFF"
    "-DLLAMA_BUILD_TESTS=OFF"
    "-DLLAMA_BUILD_EXAMPLES=OFF"
    "-DLLAMA_BUILD_SERVER=ON"
    "-DLLAMA_BUILD_UI=OFF"
    "-DLLAMA_BUILD_WEBUI=OFF"
    "-DLLAMA_USE_PREBUILT_UI=OFF"
    "-DLLAMA_USE_PREBUILT_WEBUI=OFF"
    "-DLLAMA_OPENSSL=OFF"          # it only listens on this computer
  ];
  ninjaFlags = programs;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin
    for program in ${lib.concatStringsSep " " programs}; do cp bin/$program $out/bin/; done
    runHook postInstall
  '';

  meta = {
    description = "llama.cpp, the engine of Spark, for the Jetson board image";
    homepage = "https://github.com/ggml-org/llama.cpp";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
  };
}
