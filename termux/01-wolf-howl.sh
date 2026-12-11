#!/data/data/com.termux/files/usr/bin/sh
# Place in ~/.termux/boot/01-wolf-howl.sh (requires Termux:Boot app)
export PREFIX="/data/data/com.termux/files/usr"
export SVDIR="$PREFIX/var/service"

termux-wake-lock

if ! pgrep -f "runsvdir.*var/service" >/dev/null 2>&1; then
  nohup "$PREFIX/bin/runsvdir" -P "$SVDIR" >/dev/null 2>&1 &
fi
