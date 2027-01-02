# JStarx OS

**A custom operating system for the NVIDIA Jetson Nano.**
Made by Storm, coded by Claude.

<p align="center"><img src="docs/desk.png" width="860" alt="The JStarx desk: a cutting mat with trays of apps, tools on a rail at the left and the island at the top"></p>

JStarx looks like a maker's desk. Your apps lie in trays on a cutting mat, your tools hang on a rail at the left, and
the Dynamic Island is a strip of label tape at the top that tells you what is going on. It is built to run AI day and
night.

<p align="center"><img src="logos/png/jstarx-logo.png" width="130" alt="JStarx logo"></p>

## What is in it

| | |
|---|---|
| **The desk** | Trays for your apps: drag tools from one to another, rename them or make new ones. Five mats, white or night paper, four markers. Start typing anywhere to find an app or a setting |
| **The rail** | Your tools, in the order you like. Right-click one to open, close or unpin it |
| **The island** | Clock, messages, AI jobs, timers, volume. Point at it for a closer look: today, the network, the speed and how full the memory is |
| **Cards** | Start, every tool, Controls, Ask Spark, Power |
| **Settings** | 13 pages: Wi-Fi, Desk, Rail and island, Screen, Sound, Speed and heat, Memory, Storage, Spark, Updates, Repair, You, About |
| **Apps** | Firefox, Claude, Spark, AI Center, Star Store, Terminal |
| **Games** | Wire Snake, Bolt Dodge, Block Breaker |
| **Star Store** | Made for JStarx: Star Notes, Star Paint, Star Calc, Star Clock. Also Files, GIMP, VLC, VSCodium and kits for Python |
| **AI day and night** | AI Center trains and runs models in the background. Jobs go on after a power cut, and pause when the Jetson gets too hot |
| **Spark** | Your own assistant. It runs on the Jetson itself (see below) |
| **Updates** | Looks on GitHub every six hours and installs what is new. If a new version does not start, the old one comes back |
| **Repair** | Checks its own files at every start and puts broken ones back |
| **Memory** | A swap file of up to 8 GB on the card, so more fits than the Jetson's own memory can hold |
| **Speed** | Low power, Power saver, Balanced, Fast and Full power, and a fan that follows the heat |

Nothing else is installed. What you want on top comes from the Star Store.

## Which image do you need?

There are two, because there are two kinds of Jetson Nano boards.

| Your Jetson Nano | Image | Where it is |
|---|---|---|
| **The Developer Kit from NVIDIA** | `jstarx-3.0.0-jetson-nano.img.xz` | The [latest release](https://github.com/Stormblazerplayz/JStarx/releases/latest) |
| **A Jetson Nano on a robot carrier board**, which starts from its built-in memory with NVIDIA's own kernel | `jstarx-2205-jetson-nano.img.xz` | [Build JStarx OS image (22.05)](https://github.com/Stormblazerplayz/JStarx/actions/workflows/build-image-2205.yml): open the newest green run and download `jstarx-sd-image-2205` under **Artifacts** (log in to GitHub first) |

They look and work the same. The differences:

| | Developer Kit | Robot carrier board |
|---|---|---|
| Kernel | The StarX Kernel, Linux 6.12 | NVIDIA's 4.9, which is already on the board |
| Wi-Fi | Intel cards in the M.2 slot, and USB adapters with common Realtek and MediaTek chips | The built-in Realtek card, and USB adapters with the Atheros AR9271 chip |
| Picture on a TV over Wi-Fi | Yes | No, a cable only |
| Claude Code and the Python AI Kit in the store | Yes | No, they need newer software. The Python Kit is there instead |
| Updates come from | `system-N` releases | `board-N` releases |

The image for the carrier board starts and passes its tests in an emulated computer. On the real board it is still
being tried out.

## Put it on a card

You need a microSD card (32 GB or bigger is best), a PC and [balenaEtcher](https://etcher.balena.io).

1. Download the image for your board. If it is a `.zip`, unpack it: the image is the `.img.xz` file inside.
2. Open balenaEtcher, pick the `.img.xz` file, pick your card, press **Flash**.
3. Put the card in the Jetson and plug in a screen, a keyboard, a mouse and power.

The first start takes a bit longer, because JStarx grows to fill the whole card.

* The user is `storm`, the password `jstarx`. Change it in **Settings, You**.
* Windows may ask to format the card after flashing. Say no: it just cannot read the JStarx part.
* No screen on a Developer Kit? JStarx looks for a Miracast or Chromecast TV in your network and shows itself there.

> **The Developer Kit does not start JStarx?** Its built-in start program may be too old. Flash NVIDIA's JetPack 4.6
> image once, start it and finish the setup (this updates the start program inside the Jetson), then flash JStarx again.

There is also a way to put the JStarx desktop on top of NVIDIA's own system, without a new card: see
[`jetpack/README.md`](jetpack/README.md).

## Keys

| Keys | What they do |
|---|---|
| `Super + S` | Start |
| `Super + A` | Every tool |
| `Super + Space` | Ask Spark |
| `Super + C` | Controls |
| `Super + P` | Power |
| `Super + E` | Settings |
| `Super + B` | Firefox |
| `Super + Enter` | Terminal |
| `Super + Q` | Close the window |
| `Super + Up` | Full size, and back |
| `Super + Down` | Put the window away |
| `Super + Left`, `Super + Right` | Two windows side by side |
| `Alt + Tab` | The next window |
| `Print` | Take a picture of the screen |

`Super` is the key with the Windows logo.

## Spark

Spark 1 is Storm's own model: a Llama-style transformer with 20 layers, 1024 wide, 16 attention heads (4 key/value
heads), a 33,039-token vocabulary and a 4,096-token context (about 300M parameters). Its weights are in the **Spark1**
release of this repo (`sft_best.pt`).

JStarx gets it ready by itself:

1. When the Jetson is online, it downloads every file in the Spark1 release and checks each one. **Settings, Spark**
   has a button for it too.
2. It reads the PyTorch file safely (no code inside it is ever run), works out how the model stores the places of
   words, and turns it into a GGUF file (8-bit, about 330 MB).
3. llama.cpp runs it on the Jetson. Ask it something with `Super + Space`.

**One more file is needed:** the tokenizer that Spark 1 was trained with. The model remembers its fingerprint (sha256
`88c43f2c…`). Open the Spark1 release, press **Edit**, drag `tokenizer.json` into the box for files, press **Update
release**. If you have `tokenizer_config.json` (it holds the chat format), add that too. JStarx does the rest.

You can also copy the files to the Jetson and use **Use a file** in **Settings, Spark**.

## When something breaks

| What happens | What JStarx does |
|---|---|
| A file of JStarx is damaged or gone | Every start, and **Settings, Repair**, checks all files against `MANIFEST.json` and puts good ones back |
| An update makes the desk stop | After three stops in a row it undoes the update |
| A new system does not start | After two tries it goes back to the last one that worked |
| The Jetson hangs | The watchdog in the chip restarts it |
| Something worse, on a Developer Kit | Pick **JStarx Recovery** in the start menu: it checks every file of the system and repairs it |

## Build it yourself

On a Linux PC with [Nix](https://nixos.org/download):

```bash
nix-build -A sdImage -o result-sd
```

and for the robot carrier board:

```bash
nix-build default-22.nix -A sdImage -o result-sd
```

Kernels, drivers and the engine of Spark are cross-compiled, the rest comes from the NixOS cache. An ordinary PC has to
be able to run ARM64 programs first (`docker run --privileged --rm tonistiigi/binfmt --install arm64`), with
`extra-platforms = aarch64-linux` in `/etc/nix/nix.conf`.

Run the tests:

```bash
python3 -m pytest -q tests
```

Start the Developer Kit image in an emulated Jetson. It needs `qemu-system-aarch64`, `qemu-img`, the package `u-boot-qemu`
and, for the screenshots, Pillow for Python (on Ubuntu: `sudo apt install qemu-system-arm qemu-utils u-boot-qemu python3-pil`):

```bash
python3 tools/qemu-test.py result-sd/sd-image/jstarx-3.0.0-jetson-nano.img
```

## Where everything is

| Folder | What is in it |
|---|---|
| `layer/` | JStarx itself: the shell, the apps and games, the store, fonts, icons and themes |
| `layer/web/common/` | The look: colours and parts (`theme.css`), drawings (`art.js`), the pages of Settings (`pages.js`) |
| `os/` | The system for the Developer Kit (NixOS 26.05): StarX Kernel, services, boot menu, card image |
| `os-22/` | The system for the robot carrier board (NixOS 22.05): Wi-Fi drivers, engine of Spark, boot screen, card image |
| `os/pkgs/jstarx-core/` | The services behind it: updates, repair, speed, AI jobs, Spark |
| `jetpack/` | Installer for NVIDIA's JetPack 4.6.1 |
| `logos/` | The logo, and the ten first ideas for it |
| `tools/` | The scripts that draw the icons, logo, boot screen and themes, and the emulated Jetson |
| `tests/` | The tests |

The icons, themes, boot screen, store list and `MANIFEST.json` are made by scripts in `tools/`. Change the script, not
the files it makes.
