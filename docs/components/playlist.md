# Playlist (mpv instead of Brave)

With `components.playlist.enabled: true`, the session starts `mpv` (full screen, loop) on a folder instead of Brave, so they never fight for the screen. Brave is still available from the Openbox menu.

- **Content:** copy videos or music into `components.playlist.folder` (default `/home/<user>/Videos`), as if it were a USB stick. Downloading is up to you; LibreKiosk ships no downloader. mpv restarts by itself within ~15 s when the folder changes. Empty folder: it waits.
- **`shuffle: true`** randomises the order.
- **Remote:** when Playlist and Remote are both enabled and no phone is paired, the pairing QR/PIN panel shows on top of the video by itself, and disappears once a phone pairs (a pairing stays valid for `security.session_timeout_hours`; Ctrl+Alt+R still toggles it).
- Install on a plain Debian: `sudo make install-playlist`. The ISO already contains mpv and the player; enabling it in the YAML is enough, then `sudo librekiosk-configure` and log out/in.

# Playlist Raindrop (Brave on your Raindrop.io collections)

Off by default. For people who keep YouTube/music links in [Raindrop.io](https://raindrop.io): with `components.playlist_raindrop.enabled: true`, Brave starts on `url` (default `https://app.raindrop.io/`, or a collection URL) instead of `browser.homepage`, and installs the [Raindrop.io extension](https://chromewebstore.google.com/detail/raindropio/ldgfbffkinooeloadekpmfoklnobpien) (Brave policy `ExtensionInstallForcelist`; needs internet the first time Brave starts).

- **Link the account once:** open Brave, log in to Raindrop. Keep `browser.profile: persistent` for that step; with `locked` the login is remembered only if it was saved before locking (see the README section on persistent logins).
- It cannot be enabled together with `playlist` (mpv and Brave would fight for the screen): configuration is rejected if both are on.
- Offline playback is not provided: Raindrop opens the links in Brave, online.
