# Playlist (mpv instead of Brave)

With `components.playlist.enabled: true`, the session starts `mpv` (full screen, loop) on a folder instead of Brave, so they never fight for the screen. Brave is still available from the Openbox menu.

- **Content:** copy videos or music into `components.playlist.folder` (default `/home/<user>/Videos`), as if it were a USB stick. Downloading is up to you; LibreKiosk ships no downloader. mpv restarts by itself within ~15 s when the folder changes. Empty folder: it waits.
- **`shuffle: true`** randomises the order.
- **`raindrop: true`** makes Brave install the [Raindrop.io](https://chromewebstore.google.com/detail/raindropio/ldgfbffkinooeloadekpmfoklnobpien) extension (Brave policy `ExtensionInstallForcelist`, needs internet the first time Brave starts). It is independent of `enabled`, but Brave only runs when the playlist is off or when started from the menu.
- **Remote:** when Playlist and Remote are both enabled and no phone is paired, the pairing QR/PIN panel shows on top of the video by itself, and disappears once a phone pairs (a pairing stays valid for `security.session_timeout`; Ctrl+Alt+R still toggles it).
- Install on a plain Debian: `sudo make install-playlist`. The ISO already contains mpv and the player; enabling it in the YAML is enough, then `sudo librekiosk-configure` and log out/in.
