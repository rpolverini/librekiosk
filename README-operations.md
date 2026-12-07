# LibreKiosk — operations (on the device)

This is the on-device guide: what to do once LibreKiosk is booted, without rebuilding the ISO. It ships with the
system at `/usr/share/doc/librekiosk/README-operations.md`. For building the ISO, writing USB sticks, cloning and
branding see `README.md`.

LibreKiosk is a regular Debian Stable (amd64) system: Xorg + Openbox + LightDM autologin, booting straight into
Brave, configured by `/etc/librekiosk/librekiosk.yml`. The normal desktop is still there: **right-click the
desktop** for the maintenance menu (Start Brave / Start Chrome / Quit browser, Wi-Fi settings, terminal, remote QR, reboot).

> **Security:** the default account is `libre` / `libre` (development default). Run `passwd` before using
> LibreKiosk on any untrusted network. Wi-Fi passwords and Brave's saved passwords are stored unencrypted
> (`--password-store=basic`), so anyone with the disk or USB stick can read them.

## Changing the config on a running machine

Useful to hand a machine to a client without rebuilding the ISO. Open a terminal (right-click desktop → Terminal)
and edit the live config, then re-apply it:

    sudoedit /etc/librekiosk/librekiosk.yml     # change browser.homepage, wifi.*, etc.
    sudo librekiosk-configure
    # quit Brave (right-click desktop → Quit Brave) and reopen, or reboot

The URL in the YAML is the page Brave opens on launch (not Brave's own homepage setting), so changing it inside
Brave does not stick: `librekiosk-browser` always launches with `browser.homepage`. On a persistent USB the
`/etc` change survives reboots; with `browser.profile: "locked"` anything else done in Brave is still discarded.

Branding files (boot splash, wallpaper) are baked into the ISO and need a rebuild; see `README.md`.

## Wi-Fi

Preconfigure in `/etc/librekiosk/librekiosk.yml`:

    wifi:
      enabled: true
      ssid: "MyWifi"
      password: "real-password"
      autoconnect: true

Better, keep the password out of that file: create `/etc/librekiosk/secrets.yml` with the same
`wifi:` block, `sudo chmod 600` it, and set `wifi.secrets_file: /etc/librekiosk/secrets.yml`.
Then `sudo librekiosk-configure`. `password: "CHANGE_ME"` means "not configured".

To join a network by hand, use the network icon in the panel (nm-applet) or right-click the desktop →
**Wi-Fi settings**; NetworkManager remembers it. From a terminal:
`nmcli device wifi connect SSID --ask`.

## Logins that persist, then lock

Brave keeps cookies and saved passwords in `~/.config/BraveSoftware`. A live USB without a persistence partition
runs from RAM and **loses everything at reboot**. Pick one:

1. **Installed to disk:** the profile persists on its own.
2. **Live USB with persistence:** `make write-usb` creates the partition and `persistence.conf` (`/home union`).

**Set up, then lock.** `browser.profile` in `/etc/librekiosk/librekiosk.yml`:

- `persistent` (default): everything Brave saves survives reboots. Log in to your services and tick "remember
  password", then close Brave with right-click desktop → **Quit Brave** (flushes cookies to disk).
- `locked`: each boot starts from a copy of that saved profile in RAM. The logins stay, but anything done during
  the session (new logins, history, changed settings) is gone at reboot. On a persistent USB stick, edit
  `/etc/librekiosk/librekiosk.yml` on the stick itself (that folder persists), run `sudo librekiosk-configure`,
  and reboot.

To change a login later, go back to `persistent`, fix it, quit Brave, and lock again. The saved password store is
unencrypted-at-rest (`--password-store=basic`): anyone with the disk or stick can read it.

## Remote and KDE Connect

**KDE Connect** (Android remote): install the app, put the phone and the kiosk on the same network, tap the
LibreKiosk device → **Request pairing**, and accept on the TV. Use *Remote input* and *Multimedia control*.
Disable with `kdeconnect.enabled: false`. If a firewall is added, allow TCP/UDP 1714–1764.

**Remote component** (phone web remote, no app): enable `components.remote.enabled: true`, then
`sudo librekiosk-configure`; `Ctrl+Alt+R` (or the desktop menu) shows the pairing QR. Manage it alone with
`sudo make install-remote` / `update-remote` / `uninstall-remote`, and check with `make doctor-remote`. See
[docs/components/remote.md](docs/components/remote.md). On a live USB, `/var/lib/librekiosk` is not persistent, so
phones must re-pair after a reboot.

## Troubleshooting

**It boots, you log in (or autologin runs) and you land on the login screen again.** The graphical session
started and died. It is usually hardware-specific (graphics driver or firmware), so first try the same stick
on another PC. If it works there, the stick is fine and the first machine is the problem.

To find the cause on the failing machine:

1. At the login screen press `Ctrl+Alt+F2` and log in as `libre` / `libre` (`Ctrl+Alt+F1`/`F7` goes back).
2. Run the checks below and look for errors:

       tail -30 ~/.xsession-errors          # why Openbox/the session exited
       tail -40 /var/log/Xorg.0.log         # look for "(EE)" lines: no screens found, driver failed
       journalctl -b -u lightdm | tail -30
       sudo dmesg | grep -iE "firmware|drm|gpu"   # "failed to load firmware" = missing driver blob
       librekiosk-doctor                    # packages, services, user, config

3. Common fixes: a "no screens found" or `drm`/firmware error means a graphics driver issue. Try
   another video output, or at the boot menu press `e` and append `nomodeset` to the kernel line.
   Brave not starting: run `librekiosk-browser` from a terminal in the session and read its output.

## Common commands

    sudo librekiosk-configure    # validate and apply /etc/librekiosk/librekiosk.yml
    librekiosk-doctor            # check packages, services, user and config
    sudo make update             # APT upgrade + re-apply (from the repository checkout)
    systemctl status librekiosk-remote   # if the Remote component is enabled
