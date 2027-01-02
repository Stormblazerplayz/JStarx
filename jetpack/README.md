# JStarx on JetPack 4.6.1 (Jetson Nano)

This runs the JStarx core services on a Jetson Nano that has NVIDIA's JetPack 4.6.1 (Ubuntu 18.04). JetPack's own kernel and system stay. The installer adds:

- **Memory saver:** JetPack's kernel (4.9) can't move idle apps to swap the way the JStarx image does. Instead, when memory runs low, the saver drops the page cache (files kept in RAM for speed). Programs keep their memory.
- **Power modes and fan control:** the same modes as the JStarx image.
- **Swap:** a swap file on the card (up to 8 GB), and zram (compressed RAM, used first).
- **Memory setting:** `vm.swappiness` is 100, the most this kernel allows.

The desktop is included (see below). Not included yet: Spark, StarAI, the Star Store's Nix apps, wireless display casting and whole-system updates. Those need the JStarx SD card image.

## The desktop

The installer adds the JStarx desk on the openbox window manager. After the install, log out and choose **JStarx** at the login screen.

- The desk, the rail, the island, the cards and the apps are the same as on the SD card images.
- The keys are the same too: see [Keys](../README.md#keys) in the main guide. The terminal is xterm.
- Power saving: the screen turns off after the time you set. It does not dim first.

## Install

1. Copy this repo to the Jetson (`git clone`, or download the ZIP from GitHub).
2. In a terminal, go into the `jetpack` folder and run (it installs the desktop packages, so it needs internet):

   ```bash
   sudo ./install.sh
   ```

3. Check it:

   ```bash
   systemctl status jstarx-starxd
   swapon --show
   cat /proc/sys/vm/swappiness
   ```

   The last command should print `100`.

If something fails, read the log, for example `journalctl -u jstarx-starxd -n 40`.

Run it again after you got a newer copy of this repo: it replaces the old version. Your files and settings stay.

## Take it off again

```bash
sudo ./uninstall.sh
```

This deletes JStarx, its swap file and its services. Everything in your home folder stays, and so do the programs that
came from Ubuntu (openbox, Firefox and so on).

## Test without installing

```bash
./install.sh --root /tmp/jstarx-test
```

This writes the files into `/tmp/jstarx-test` and starts nothing. Delete it with `rm -rf /tmp/jstarx-test` when you are done.
