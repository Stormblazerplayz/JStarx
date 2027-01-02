# The factory copy of the JStarx layer (shell, apps, games, store). Read-only; auto-repair
# restores files from here, and Settings -> Repair can reset to it.
{ runCommand, python3 }:
runCommand "jstarx-layer" { nativeBuildInputs = [ python3 ]; src = ../../layer; } ''
  cp -r $src $out
  chmod -R u+w $out
  find $out -name __pycache__ -prune -exec rm -rf {} +
  # Ready-made code for Python, else every app makes it again at each start. It looks at the program first ("checked"), so a
  # copy of this layer that gets newer programs does not run the old ones.
  python3 -m compileall -q --invalidation-mode checked-hash $out/starx
  python3 ${../../tools/make_manifest.py} --ready $out
''
