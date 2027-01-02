# The JStarx look for everything that is not a JStarx page: the themes of GTK programs and window borders (white and
# night paper, made by tools/make_look.py) and the fonts. The desktop uses the ones in its own layer; these copies are
# for programs that start before it, or outside of it.
{ runCommand }:
runCommand "jstarx-theme" { } ''
  mkdir -p $out/share/fonts
  cp -r ${../../layer/assets/themes} $out/share/themes
  cp -r ${../../layer/assets/fonts} $out/share/fonts/jstarx
''
