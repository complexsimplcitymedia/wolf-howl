#!/usr/bin/env bash
# Wolf Howl Installer
# Usage:
#   ./install.sh --phone     # Install hub + TTS receiver on Android/Termux
#   ./install.sh --desktop   # Install wolf-talk + wolf-say + readback watcher on Linux desktop
#   ./install.sh --server    # Install wolf-say + readback watcher on headless Linux server
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:-}"

if [ -z "$MODE" ]; then
  echo "Usage: $0 [--phone | --desktop | --server]"
  exit 1
fi

install_config() {
  mkdir -p "$HOME/.config/wolf-howl"
  if [ ! -f "$HOME/.config/wolf-howl/.env" ]; then
    cp "$REPO_DIR/.env.example" "$HOME/.config/wolf-howl/.env"
    chmod 600 "$HOME/.config/wolf-howl/.env"
    echo "Created ~/.config/wolf-howl/.env — edit it with your Tailscale/LAN IPs."
  fi
}

case "$MODE" in
  --phone)
    PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
    SVDIR="$PREFIX/var/service"
    install_config
    if [ ! -f "$HOME/.config/wolf-howl/wolf-howl.json" ]; then
      cp "$REPO_DIR/config/wolf-howl.example.json" "$HOME/.config/wolf-howl/wolf-howl.json"
      echo "Created ~/.config/wolf-howl/wolf-howl.json — add your target desktop routes."
    fi

    install -m 755 "$REPO_DIR/phone/wolf-talk-hub" "$PREFIX/bin/wolf-talk-hub"
    install -m 755 "$REPO_DIR/phone/wolf-say-server" "$PREFIX/bin/wolf-say-server"
    install -m 755 "$REPO_DIR/phone/wolf-say" "$PREFIX/bin/wolf-say"

    mkdir -p "$HOME/.termux/boot" "$SVDIR/wolf-talk-hub/log" "$SVDIR/wolf-say-server/log"
    install -m 755 "$REPO_DIR/termux/01-wolf-howl.sh" "$HOME/.termux/boot/01-wolf-howl.sh"

    for svc in wolf-talk-hub wolf-say-server; do
      cat << EOF > "$SVDIR/$svc/run"
#!/data/data/com.termux/files/usr/bin/sh
exec 2>&1
[ -f "\$HOME/.config/wolf-howl/.env" ] && set -a && . "\$HOME/.config/wolf-howl/.env" && set +a
exec $PREFIX/bin/$svc
EOF
      chmod +x "$SVDIR/$svc/run"
      cat << EOF > "$SVDIR/$svc/log/run"
#!/data/data/com.termux/files/usr/bin/sh
exec $PREFIX/share/termux-services/svlogger "\$@"
EOF
      chmod +x "$SVDIR/$svc/log/run"
      rm -f "$SVDIR/$svc/down"
    done

    echo "Phone hub installed. Edit ~/.config/wolf-howl/.env and ~/.config/wolf-howl/wolf-howl.json, then run:"
    echo "  sv up wolf-talk-hub wolf-say-server"
    ;;

  --desktop)
    install_config
    mkdir -p "$HOME/.local/bin" "$HOME/.config/systemd/user" "$HOME/.config/autostart"
    install -m 755 "$REPO_DIR/desktop/wolf-talk" "$HOME/.local/bin/wolf-talk"
    install -m 755 "$REPO_DIR/desktop/wolf-say" "$HOME/.local/bin/wolf-say"
    install -m 755 "$REPO_DIR/desktop/wolf-say-daemon.py" "$HOME/.local/bin/wolf-say-daemon.py"
    install -m 755 "$REPO_DIR/desktop/wolf-say-hook.py" "$HOME/.local/bin/wolf-say-hook.py"

    cp "$REPO_DIR/systemd/wolf-talk.service" "$HOME/.config/systemd/user/"
    cp "$REPO_DIR/systemd/wolf-say-watcher.service" "$HOME/.config/systemd/user/"
    cp "$REPO_DIR/systemd/wolf-talk.desktop" "$HOME/.config/autostart/"

    systemctl --user daemon-reload
    systemctl --user enable --now wolf-talk.service wolf-say-watcher.service
    echo "Desktop services enabled. Edit ~/.config/wolf-howl/.env and restart with:"
    echo "  systemctl --user restart wolf-talk.service wolf-say-watcher.service"
    ;;

  --server)
    install_config
    mkdir -p "$HOME/.local/bin" "$HOME/.config/systemd/user"
    install -m 755 "$REPO_DIR/desktop/wolf-say" "$HOME/.local/bin/wolf-say"
    install -m 755 "$REPO_DIR/desktop/wolf-say-daemon.py" "$HOME/.local/bin/wolf-say-daemon.py"
    install -m 755 "$REPO_DIR/desktop/wolf-say-hook.py" "$HOME/.local/bin/wolf-say-hook.py"

    cp "$REPO_DIR/systemd/wolf-say-watcher.service" "$HOME/.config/systemd/user/"
    systemctl --user daemon-reload
    systemctl --user enable --now wolf-say-watcher.service
    echo "Server readback watcher enabled. Edit ~/.config/wolf-howl/.env and restart with:"
    echo "  systemctl --user restart wolf-say-watcher.service"
    ;;

  *)
    echo "Unknown option: $MODE"
    echo "Usage: $0 [--phone | --desktop | --server]"
    exit 1
    ;;
esac
