# Hotspot Share

<p align="center">
  <img src="assets/icons/hicolor/128x128/apps/hotspot-share.png" width="96" height="96" alt="Hotspot Share icon">
</p>

<p align="center">
  Local Wi-Fi file transfer and clipboard sharing between a Linux desktop and any browser.
</p>

<p align="center">
  <a href="https://github.com/penguinatnight/hotspot-share/actions/workflows/ci.yml"><img src="https://github.com/penguinatnight/hotspot-share/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="https://snapcraft.io/hotspot-share"><img src="https://snapcraft.io/hotspot-share/badge.svg" alt="Snap Store"></a>
  <a href="https://github.com/penguinatnight/hotspot-share/releases/latest"><img src="https://img.shields.io/github/v/release/penguinatnight/hotspot-share?label=release" alt="Latest Release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue.svg" alt="License"></a>
</p>

Hotspot Share runs a local HTTP server (with an optional GTK/WebKit desktop window) on Linux so you can send files, folders, and clipboard content to or from a phone, tablet, or other computer over the same Wi-Fi network or a NetworkManager hotspot—without installing an app on the other device or sending data through external servers.

## Features

- **Browser-based client:** Any device on the same LAN or hotspot connects by scanning the QR code or opening the displayed URL.
- **No external Python dependencies:** The backend uses only the Python 3 standard library.
- **File and folder transfers:** Multi-file uploads, resumable uploads by byte offset, conflict handling (`rename`, `skip`, `overwrite`), HTTP `206 Partial Content` range downloads, and folder downloads as `.zip` archives.
- **Clipboard sharing:** Sync text and images between the mobile web UI and the Linux clipboard via `wl-copy`/`wl-paste` (Wayland) or `xclip`/`xsel` (X11).
- **Wi-Fi hotspot control:** Start or stop a local access point via NetworkManager (`nmcli`) from the desktop UI or with `--hotspot`.
- **Optional TLS:** Run with `--ssl` to generate an ephemeral self-signed RSA-2048 certificate (TLS 1.2+) via `openssl`.
- **Desktop integration:** Optional WebKitGTK window with tray icon, desktop notifications (`notify-send`), and a Nautilus context-menu extension.

## Installation

### Snap (Ubuntu and Snap-enabled distributions)

```bash
sudo snap install hotspot-share
```

### Debian / Ubuntu (`.deb`)

Download the `.deb` package from the [latest release](https://github.com/penguinatnight/hotspot-share/releases/latest) and install it:

```bash
sudo apt install ./hotspot-share_*_amd64.deb
```

### From Source

Requires Python 3.8+, `gcc`, `pkg-config`, and development headers for GTK 3 and WebKit2GTK (`libgtk-3-dev`, `libwebkit2gtk-4.1-dev` or `4.0`) to build the desktop wrapper. Clipboard integration uses `wl-clipboard`, `xclip`, or `xsel`; hotspot management uses `nmcli`.

```bash
git clone https://github.com/penguinatnight/hotspot-share.git
cd hotspot-share
make install-user
hotspot-share-gui
```

To remove a user install:

```bash
make uninstall-user
```

## Usage

### Desktop App

Launch **Hotspot Share** from your application menu or run:

```bash
hotspot-share-gui
```

### CLI / Headless Mode

```bash
# Start on default port 8990 (falls back to 8991–9009 if busy)
hotspot-share

# Custom port and shared directory
hotspot-share -p 9000 -d ~/Transfers

# Custom pairing PIN (8-digit random PIN is enabled by default)
hotspot-share --pin 12345678

# Disable PIN authentication (trusted networks only)
hotspot-share --no-auth

# Enable ephemeral self-signed HTTPS
hotspot-share --ssl

# Start a Wi-Fi hotspot via nmcli (optional SSID)
hotspot-share --hotspot
hotspot-share --hotspot MyShare

# Hide QR code in terminal output
hotspot-share --no-qr
```

By default, received files are saved to `~/Desktop/from-phone` (falling back to `$XDG_DOWNLOAD_DIR/from-phone`, `~/Downloads/from-phone`, or `~/from-phone`).

## Security Notes

- **Local-only operation:** The server makes no outbound network requests and collects no telemetry.
- **PIN authentication:** Enabled by default with an 8-digit PIN generated via `secrets`, compared with `secrets.compare_digest()`, and rate-limited per IP (5 failures lock out for 30 seconds).
- **Host/Origin checks:** API routes validate `Host`, `Origin`, and `Sec-Fetch-Site` headers to mitigate DNS rebinding and cross-site requests.
- **Path sandboxing:** File operations resolve paths under the configured shared directory with `Path.resolve().is_relative_to()` and prevent symlink escapes during uploads, listings, ZIP archiving, and deletion.
- **Remote restrictions:** Deleting files, clearing the shared directory, opening local folders/URLs, managing the hotspot, and changing PIN settings are restricted to the host PC by default (remote deletion requires `HOTSPOT_ALLOW_REMOTE_DELETE=1`).
- **Download isolation:** Non-previewable files (including HTML, SVG, and XML) are served as `attachment` with `X-Content-Type-Options: nosniff` and `Content-Security-Policy: sandbox; default-src 'none'`.

Plain HTTP is unencrypted on the local network; use `--ssl` when operating on shared or untrusted Wi-Fi. See [`SECURITY.md`](SECURITY.md) for the full threat model and vulnerability reporting instructions.

## Development & Tests

```bash
make test
```

The repository currently includes 104 unit tests covering authentication, range requests, symlink/path handling, clipboard helpers, QR generation, conflict resolution, discovery, and server API flows.

## Contributing

Bug reports, security reviews, and pull requests are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for details.

## License

Licensed under the [GNU General Public License v3.0 or later](LICENSE) (`GPL-3.0-or-later`).
