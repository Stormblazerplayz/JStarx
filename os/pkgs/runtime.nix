# Python with GTK 3, WebKitGTK and gtk-layer-shell: runs StarShell and the JStarx apps.
{ stdenv, runCommand, python3, wrapGAppsHook3, gobject-introspection, makeWrapper, gtk3, webkitgtk_4_1, gtk-layer-shell,
  glib-networking, librsvg, gdk-pixbuf, gsettings-desktop-schemas }:
let
  py = python3.withPackages (ps: with ps; [ pygobject3 pycairo pychromecast zeroconf ]);
  # These two come without ready-made code for Python, which then made it again at every start of every app.
  ready = runCommand "starx-python-ready" { nativeBuildInputs = [ python3 ]; } ''
    mkdir $out
    cp -rL ${py}/${python3.sitePackages}/gi ${py}/${python3.sitePackages}/cairo $out/
    chmod -R u+w $out
    python3 -m compileall -q --invalidation-mode unchecked-hash $out
  '';
in
stdenv.mkDerivation {
  pname = "starx-runtime";
  version = "3.0.0";
  dontUnpack = true;
  nativeBuildInputs = [ wrapGAppsHook3 gobject-introspection makeWrapper ];
  buildInputs = [ gtk3 webkitgtk_4_1 gtk-layer-shell glib-networking librsvg gdk-pixbuf gsettings-desktop-schemas ];
  installPhase = ''
    mkdir -p $out/bin
    makeWrapper ${py}/bin/python3 $out/bin/starx-python --prefix PYTHONPATH : ${ready}
  '';
  meta.description = "Python runtime for StarShell (GTK + WebKitGTK + layer-shell)";
}
