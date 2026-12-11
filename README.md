# Wolf Howl

**Two-way mobile voice control for multi-machine Linux fleets and AI coding agents.**

Turn your phone's built-in on-device speech-to-text (Samsung Voice Input, Google Voice Typing, or Apple Dictation on iPhone Safari) into a live wireless keyboard for any Linux desktop on your Tailscale or LAN mesh — and automatically read AI assistant replies (Antigravity, Claude Code) back out loud through your phone.

Zero Whisper GPUs. Zero USB cables. Zero paid STT APIs. Zero desktop audio setup.

```mermaid
flowchart LR
  Phone["Android / iPhone Browser\n(Native Keyboard STT)"] -->|":8787 / :9898 / :9999"| Hub["wolf-talk-hub\n(Termux runit on Phone)"]
  Hub -->|"Tailscale HTTP"| D1["Linux Workstation (:8787)\nX11 XTest + Clipboard"]
  Hub -->|"Tailscale HTTP"| D2["Laptop / Crostini 1 (:9898)\nX11 XTest + Clipboard"]
  Hub -->|"Tailscale HTTP"| D3["Laptop / Crostini 2 (:9999)\nX11 XTest + Clipboard"]

  AI["Antigravity / Claude Code\n(Desktop or Headless Server)"] -->|"wolf-say-watcher"| Say["wolf-say-server (:8788)\nAzure Neural or Termux TTS"]
  Say --> Speaker["Phone Speaker"]
```

---

## Features

- **Wolf Talk (Voice Input → Any Linux Window)**:
  - Mobile-first dark web pad served per machine (`:8787`, `:9898`, `:9999`, etc.).
  - Works natively with **Samsung Voice Input**, **Google Voice Typing**, and **iPhone Safari Dictation** (add to Home Screen for full-screen app feel).
  - Injects keystrokes directly into the focused X11 window via `python3-xlib` (`XTest`) **and** syncs X11/Wayland clipboards.
  - Supports **Auto-send after pause (1.4s)**, **TYPE**, **TYPE + ENTER**, plus quick terminal keys (`ENTER`, `BKSP`, `CTRL+C`, `CLEAR`).
  - Run multiple phones simultaneously (e.g. Android dictating into one workstation while iPhone dictates into another).
- **Wolf Talk Hub (One Address, Every Machine)**:
  - Supervised by `runit` (`termux-services`) + `Termux:Boot` on Android.
  - Maps one port per target machine (`phone:8787` → machine A, `phone:9898` → machine B, `phone:9999` → machine C) over Tailscale with zero USB dependency.
- **Wolf Say (Automatic AI Reply Readback → Phone Speaker)**:
  - Persistent `systemd --user` watcher (`wolf-say-daemon.py`) + optional Antigravity `Stop` hook (`wolf-say-hook.py`).
  - Monitors **Antigravity** and **Claude Code** transcripts, strips code fences, URLs, and file paths into clean spoken English, and streams replies to your phone's `:8788` receiver.
  - Uses **Azure Neural TTS** when `AZURE_SPEECH_KEY` is configured, and falls back automatically to free on-device Android `termux-tts-speak`.
  - Quick toggle anytime: `wolf-say --mute`, `wolf-say --unmute`, `wolf-say --status`.
- **IP Allowlist Security**:
  - Every HTTP listener (`wolf-talk`, `wolf-say-server`) enforces an explicit IP allowlist (`WOLF_TALK_ALLOWED_IPS`, `WOLF_SAY_ALLOWED_IPS`) designed for private Tailscale meshes.

---

## Quick Start

### 1. Phone Hub & TTS Receiver (Android + Termux)

Prerequisites on Android: [Termux](https://f-droid.org/packages/com.termux/), [Termux:API](https://f-droid.org/packages/com.termux.api/), [Termux:Boot](https://f-droid.org/packages/com.termux.boot/), and Tailscale.

```bash
pkg install -y python termux-api termux-services
git clone https://github.com/complexsimplcitymedia/wolf-howl.git
cd wolf-howl
./install.sh --phone
```

Edit `~/.config/wolf-howl/wolf-howl.json` with your target machines and `~/.config/wolf-howl/.env` with your allowlisted IPs (and optional `AZURE_SPEECH_KEY`), then start:

```bash
sv up wolf-talk-hub wolf-say-server
```

### 2. Linux Desktop (X11 / Wayland / Crostini)

```bash
sudo apt install -y python3-xlib xclip wl-clipboard curl
git clone https://github.com/complexsimplcitymedia/wolf-howl.git
cd wolf-howl
./install.sh --desktop
```

Edit `~/.config/wolf-howl/.env`:

```env
WOLF_SAY_URL=http://<YOUR_PHONE_TAILSCALE_IP>:8788/say
WOLF_TALK_PORT=8787
WOLF_TALK_LABEL=workstation
WOLF_TALK_ALLOWED_IPS=127.0.0.1,::1,<YOUR_PHONE_TAILSCALE_IP>
```

Restart the user services:

```bash
systemctl --user restart wolf-talk.service wolf-say-watcher.service
```

> **ChromeOS Crostini note:** If Tailscale runs in userspace networking mode (no `tailscale0` interface), add `FLAGS="--socks5-server=127.0.0.1:1055 --outbound-http-proxy-listen=127.0.0.1:1055"` to `/etc/default/tailscaled`, restart `tailscaled`, and set `WOLF_SAY_PROXY=http://127.0.0.1:1055` in `~/.config/wolf-howl/.env`.

### 3. Headless AI Server (Readback Only)

```bash
git clone https://github.com/complexsimplcitymedia/wolf-howl.git
cd wolf-howl
./install.sh --server
```

Set `WOLF_SAY_URL=http://<YOUR_PHONE_TAILSCALE_IP>:8788/say` in `~/.config/wolf-howl/.env` and restart `wolf-say-watcher.service`.

Optional Antigravity `Stop` hook (`~/.gemini/config/hooks.json`):

```json
{
  "wolf-say-readback": {
    "enabled": true,
    "Stop": [
      {
        "type": "command",
        "command": "~/.local/bin/wolf-say-hook.py",
        "timeout": 5
      }
    ]
  }
}
```

### 4. Use from Android or iPhone

Open your browser (Chrome on Android or Safari on iPhone over Tailscale):

- `http://<PHONE_IP>:8787` → dictate into desktop 1
- `http://<PHONE_IP>:9898` → dictate into desktop 2
- `http://<PHONE_IP>:9999` → dictate into desktop 3

Tap the text box, tap your keyboard microphone, and talk.

---

## Project Layout

```text
wolf-howl/
├── phone/
│   ├── wolf-talk-hub        # Multi-port Tailscale reverse proxy on Android/Termux
│   ├── wolf-say-server      # Allowlisted HTTP TTS receiver (:8788)
│   └── wolf-say             # Azure Neural TTS with automatic local TTS fallback
├── desktop/
│   ├── wolf-talk            # Mobile web pad + X11 XTest / clipboard injector
│   ├── wolf-say             # CLI TTS sender (--mute / --unmute / --status)
│   ├── wolf-say-daemon.py   # Real-time Antigravity & Claude Code transcript watcher
│   └── wolf-say-hook.py     # Native Antigravity Stop lifecycle hook
├── config/
│   └── wolf-howl.example.json
├── systemd/                 # User systemd units + XDG desktop autostart
├── termux/                  # Termux:Boot persistence script
├── install.sh               # Installer for --phone, --desktop, and --server
└── .env.example
```

---

## License

MIT — see [LICENSE](LICENSE).
