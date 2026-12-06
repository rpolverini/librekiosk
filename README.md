# LibreKiosk

> **BETA.** The ISO builds and boots on a real Dell Wyse; Wi-Fi, Brave and persistence work there. Not yet
> verified: `locked` mode, KDE Connect pairing, `browser.shields: false`, other hardware. Feedback welcome.

A lightweight Smart TV Linux for old PCs and thin clients (first target: Dell Wyse 7010).
It is a regular Debian Stable (amd64) system: Xorg + Openbox + LightDM autologin, booting straight into
[Brave](https://brave.com) (from Brave's official APT repo). Wi-Fi via NetworkManager, phone remote via KDE Connect.
Everything is configured by one YAML file, `/etc/librekiosk/librekiosk.yml` (see [Configuration](#configuration-and-branding)). The normal desktop stays
available: right-click the desktop for the maintenance menu (quit Brave, Wi-Fi, terminal, reboot).

> **Security:** the default account is `libre` / `libre` (development default). Run `passwd` before using
> LibreKiosk on any untrusted network. Never commit real Wi-Fi passwords; use `wifi.secrets_file`.

This README covers building and deploying (the repository side). For what to do **on the machine once it is
booted** — changing the homepage or Wi-Fi, persisting/locking logins, the remote, troubleshooting — see
[README-operations.md](README-operations.md), which is also installed on the system at
`/usr/share/doc/librekiosk/README-operations.md`.

## Which path do I use?

| I want... | Use | Where |
|---|---|---|
| **A USB stick I can boot on many PCs** (live system, logins saved on the stick) | `make build-iso` then `make write-usb DEV=/dev/sdX` | the Deploy checklist below |
| **To turn a PC that already has Debian installed into LibreKiosk** (runs from its disk, no stick) | `make install` | [docs/installation.md](docs/installation.md) |

They are two different ways to get the same system; you do not need both. `write-usb` is the one that creates
the persistence partition (ISO + partition + checks in one go). `make install` needs no ISO and no extra partition:
the disk already persists.

Other commands: `make configure` (apply an edited YAML), `make doctor` (check), `make update` (upgrade),
`make test-usb` (destructive check of a stick's real capacity/health, see below).

## Deploy checklist (USB stick)

1. `git pull`, then `cp librekiosk_example.yml librekiosk.yml` (first time) and edit it: `wifi.ssid` exactly as
   the network is spelled (case-sensitive), `wifi.password`, `browser.homepage`, `hostname: "librekiosk-{id}"`.
   Then `make build-iso` (Docker; on a Debian 13 host you can use `make build-iso-native-debian` without Docker)
   → `dist/librekiosk-amd64.iso`.
2. `make write-usb DEV=/dev/sdX` (Linux, root). `lsblk` first: `sdX` is the stick, not your system disk. It erases the
   stick, writes the ISO, adds the `persistence` partition and checks everything; wait for `OK: ... ready`.
   **Fake or generic low-quality sticks:** cheap no-brand drives (for example the `Disk 2.0` controller) often
   report more capacity than they really have and hang or corrupt data when you write past the real limit. Before
   `write-usb`, run `make test-usb DEV=/dev/sdX` (or `make test-usb` to plug them one by one): it erases the stick
   and uses `f3probe` to measure its real capacity and flag failing drives. Install it once with `sudo apt install f3`.
   If the test fails, do not use that stick.
3. Boot the stick (UEFI or legacy, from the BIOS boot menu) and run `mount | grep sdb3` (your stick's name): it must
   show the partition mounted under `/home`.
4. Log in to your services, save a bookmark, quit with right-click desktop → **Quit Brave**, reboot and check it is
   still there. Then set `browser.profile: "locked"` if you want it frozen (see
   [README-operations.md](README-operations.md#logins-that-persist-then-lock)).
5. On the booted machine the operations guide is installed at
   `/usr/share/doc/librekiosk/README-operations.md` (with the other docs under the same folder).

For many PCs, see [Cloning many sticks](#cloning-many-sticks). On macOS/Windows you can write the ISO with
balenaEtcher or Rufus, but that gives **no persistence partition**; use a Linux machine for `write-usb`.

## Cloning many sticks

`make write-usb` takes minutes per stick and needs you to type the device. For many PCs, prepare **one master**
and clone it; the tools guide you on screen (plug a stick, it is detected, confirm, remove it, plug the next):

    make clone-image    # master stick  -> dist/librekiosk-stick.img   (ISO + 4 GiB persistence, about 5 GB)
    make clone-usb      # image -> stick after stick; each is verified byte by byte

You never type a device name: the stick you plug in is the one used, and only USB disks can be picked, so the
system disk is safe. Each stick must be at least as big as the image. Ctrl+C ends the loop and prints the count.

**Case 1: clean sticks (users log in themselves).** `make write-usb` once, boot it once to check it works,
`make clone-image`, `make clone-usb`. Use a master you have not logged in with.

**Case 2: pre-logged sticks (a company's internal system).** The logins travel inside the clones:
1. `make write-usb DEV=/dev/sdX`: this is the master. Boot it on a PC.
2. Log in to the services (Netflix, intranet, ...), tick "remember password", then right-click the desktop →
   **Quit Brave**.
3. Optional, to freeze it: in a terminal run `sudoedit /etc/librekiosk/librekiosk.yml`, set
   `browser.profile: "locked"`, then `sudo librekiosk-configure`. Reboot once and check the logins are still there.
4. Shut down properly from the menu (do not unplug the master, or the clone image may be inconsistent).
5. On the Linux machine: plug the master, `make clone-image`; then `make clone-usb` and feed it new sticks.

Caveats: every clone holds the same logins and saved passwords, readable by anyone who has the stick (the password
store is unencrypted), so treat each stick like a key. Some services limit simultaneous sessions or devices per
account, and some tie a login to a device, so test with two clones before making 100. Wi-Fi and homepage come from
the ISO's `librekiosk.yml`; to change them for a batch, rebuild the ISO and start from a new master.

## Troubleshooting

On-device diagnostics (login loop, graphics drivers, Brave not starting) are in
[README-operations.md](README-operations.md#troubleshooting).

## Configuration and branding

**Your config.** `librekiosk_example.yml` is the annotated template tracked in Git. Copy it to `librekiosk.yml`
(git-ignored, so Wi-Fi passwords never get committed) and edit it:

    cp librekiosk_example.yml librekiosk.yml    # then set wifi.ssid / wifi.password / browser.homepage

`make build-iso` bakes `librekiosk.yml` into the ISO (the example if you have none), so every PC installed from
that ISO starts with your Wi-Fi and homepage. The password sits in plain text inside the ISO and in
`/etc/librekiosk/librekiosk.yml`: do not share that ISO outside your organization.

To change the homepage or Wi-Fi **on a machine that is already running** (for a client, without rebuilding the
ISO), see [README-operations.md](README-operations.md#changing-the-config-on-a-running-machine).

**Your look.** Replace the files in `live-build/config/branding/` (same names) and rebuild:

| File | Used for |
|---|---|
| `splash.png` | boot menu background, 640x480 |
| `fondo.png` | desktop wallpaper and boot splash (scaled to fit, centred) |

Boot menu timeout (2.5 s; 3 s on UEFI) and title: `live-build/config/hooks/normal/0200-bootmenu.hook.binary`.

## Logins that persist (Netflix, etc.), then lock

A live USB without a persistence partition runs from RAM and **loses everything at reboot**. `make write-usb`
creates a persistence partition (`/home union`), so Brave sessions then survive. Set up and freeze the profile
on the device: see [README-operations.md](README-operations.md#logins-that-persist-then-lock). For clones, the
setup is part of the master in [Cloning many sticks](#cloning-many-sticks).

## Components

**Remote** (optional, `components.remote` in the YAML): control LibreKiosk from any phone browser, no app needed. Install/manage it alone with
`make install-remote`, `update-remote`, `uninstall-remote`, `doctor-remote`; Ctrl+Alt+R shows the pairing QR. See
[docs/components/remote.md](docs/components/remote.md). KDE Connect remains available.

**Playlist** (optional, off by default, `components.playlist`): plays a folder of videos/music with mpv, full screen and in a loop, instead of Brave; copy
files into the folder like a USB stick. With Remote enabled, the pairing QR shows on top until a phone pairs. `make install-playlist`.
**Playlist Raindrop** (optional, off by default, `components.playlist_raindrop`): Brave starts on your Raindrop.io collections with the Raindrop extension;
log in to Raindrop once. Not combinable with Playlist. Both are side features: LibreKiosk's focus is digital signage. See
[docs/components/playlist.md](docs/components/playlist.md).

Remote pairing lasts `components.remote.security.session_timeout_hours` (default 12; `0` = forever, suited to a single owner).

Docs: [operations (on the device)](README-operations.md) · [installation](docs/installation.md) · [Wi-Fi](docs/wifi.md) · [Android remote (KDE Connect)](docs/remote-control.md) · [Remote component](docs/components/remote.md) · [Playlist](docs/components/playlist.md)

## Layout

`live-build/` ISO definition · `installer/` install, configure (YAML validate+apply), doctor ·
`config/` Openbox, systemd, browser wrapper · `scripts/` build and update (`scripts/components/` per-component install/uninstall/doctor) · `components/` optional components (Remote) · `librekiosk_example.yml` default config.
The ISO build runs the very same `installer/install.sh` as the "existing Debian" path, so both match.

## Status

See "Still unverified" in docs/installation.md. License: MIT.
