#!/usr/bin/env python3
"""Build layer/store/catalog.json: official JStarx apps you can install later.

Web apps live in layer/store/apps/<id>/ (each file gets a SHA-256 so installs are verified). What the store tells about
them is in their app.json ("needs": the oldest JStarx that they work with). Nix apps install prebuilt packages from the same nixpkgs the system uses: "from" and "until"
say in which NixOS versions a package works (the Jetson's own 4.9 kernel needs 22.05, the newer image is 26.05).
Usage: python3 tools/make_store.py
"""
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
STORE = os.path.join(ROOT, "layer", "store")

CATEGORIES = ["Everyday", "Drawing", "Code and AI", "Fun"]
FEATURED = "paint"

NIX_APPS = [
    {"id": "files", "name": "Files", "type": "nix", "nix": "xfce.thunar", "exec": ["thunar"], "app_id": "thunar",
     "icon": "files", "category": "Everyday", "size": "30 MB", "description": "Look in folders, USB sticks and SD cards.",
     "about": "Everything on your Jetson is in folders. Files shows them, and lets you copy, move, rename and throw things away.",
     "points": ["Drawings are in Pictures, downloads in Downloads", "Drag files from one window into another", "Throw things in the trash first, so you can get them back"]},
    {"id": "claude-code", "name": "Claude Code", "type": "nix", "nix": "claude-code", "unfree": True, "from": "25.05",
     "exec": ["foot", "-e", "claude"], "app_id": "foot", "icon": "claude", "category": "Code and AI", "size": "150 MB",
     "description": "Make and repair programs by chatting.",
     "about": "Tell Claude in the terminal what you want to make, and it writes the code with you. It asks before it changes your files.",
     "points": ["Works in the folder you start it in", "Explains code that somebody else wrote", "You need a Claude account"]},
    {"id": "ai-kit", "name": "Python AI Kit", "type": "nix", "nix": "python3-ai-kit", "from": "23.05",
     "nix_expr": "with import <nixpkgs> {}; python3.withPackages (ps: [ ps.torch ps.numpy ps.pandas ps.matplotlib ps.jupyterlab ])",
     "exec": ["foot", "-e", "jupyter", "lab"], "app_id": "foot", "icon": "torch", "category": "Code and AI", "size": "1.5 GB",
     "description": "PyTorch and notebooks, to train your own AI.",
     "about": "The tools that AI makers use, in one box. It opens a notebook in the browser, where you write Python in small pieces and see right away what each piece does.",
     "points": ["PyTorch for training models", "NumPy and pandas for numbers and tables", "Matplotlib for charts"]},
    {"id": "data-kit", "name": "Python Kit", "type": "nix", "nix": "python3-data-kit", "until": "22.11",
     "nix_expr": "with import <nixpkgs> {}; python3.withPackages (ps: [ ps.numpy ps.pandas ps.matplotlib ps.scikit-learn ps.jupyterlab ])",
     "exec": ["foot", "-e", "jupyter", "lab"], "app_id": "foot", "icon": "torch", "category": "Code and AI", "size": "360 MB",
     "description": "Notebooks for numbers, charts and small AI.",
     "about": "Opens a notebook in the browser, where you write Python in small pieces and see right away what each piece does.",
     "points": ["NumPy and pandas for numbers and tables", "Matplotlib for charts", "scikit-learn to teach the computer from examples"]},
    {"id": "vscodium", "name": "VSCodium", "type": "nix", "nix": "vscodium", "exec": ["codium"], "app_id": "codium",
     "icon": "code", "category": "Code and AI", "size": "320 MB", "description": "A code editor for big projects.",
     "about": "The editor that many programmers use every day, in its free version. It colours your code, warns about mistakes and has a terminal inside.",
     "points": ["Python, web pages, C++ and many more", "Search through a whole project at once", "Add-ons for almost everything"]},
    {"id": "gimp", "name": "GIMP", "type": "nix", "nix": "gimp", "exec": ["gimp"], "app_id": "gimp",
     "icon": "image", "category": "Drawing", "size": "400 MB", "description": "Change photos and make big drawings.",
     "about": "A whole studio for pictures. Cut somebody out of a photo, mix pictures with layers, or draw with your own brushes.",
     "points": ["Layers, brushes and filters", "Opens and saves PNG, JPG and many more", "Takes a while to learn, so start with Star Paint"]},
    {"id": "vlc", "name": "VLC", "type": "nix", "nix": "vlc", "exec": ["vlc"], "app_id": "vlc",
     "icon": "video", "category": "Fun", "size": "200 MB", "description": "Plays almost any video or music file.",
     "about": "If a video or a song does not play anywhere else, VLC can probably do it.",
     "points": ["Videos, music, CDs and streams", "Subtitles, slower and faster", "Small videos play best on a Jetson Nano"]},
]


def web_apps():
    out = []
    apps_dir = os.path.join(STORE, "apps")
    for app_id in sorted(os.listdir(apps_dir)):
        folder = os.path.join(apps_dir, app_id)
        with open(os.path.join(folder, "app.json"), encoding="utf-8") as f:
            meta = json.load(f)
        files, total = {}, 0
        for base, _dirs, names in os.walk(folder):
            for name in sorted(names):
                full = os.path.join(base, name)
                with open(full, "rb") as f:
                    data = f.read()
                files[os.path.relpath(full, folder)] = hashlib.sha256(data).hexdigest()
                total += len(data)
        out.append({"id": meta["id"], "name": meta["name"], "type": "web", "version": meta["version"], "needs": meta["needs"],
                    "icon": meta["id"], "category": meta["category"], "description": meta["description"],
                    "about": meta["about"], "points": meta["points"], "size": f"{max(1, round(total / 1024))} KB",
                    "files": dict(sorted(files.items()))})
    return out


def main():
    with open(os.path.join(ROOT, "layer", "layer.json"), encoding="utf-8") as f:
        version = json.load(f)["version"]  # the store shows the newest catalog, so it carries the version of the layer
    apps = web_apps() + NIX_APPS
    for a in apps:
        assert a["category"] in CATEGORIES, a["id"]
    apps.sort(key=lambda a: CATEGORIES.index(a["category"]))  # inside a category: JStarx apps first
    with open(os.path.join(STORE, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "Star Store", "version": version, "featured": FEATURED, "categories": CATEGORIES, "apps": apps}, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("catalog:", len(apps), "apps, version", version)


if __name__ == "__main__":
    main()
