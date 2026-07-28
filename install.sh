#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run this installer as root: sudo ./install.sh" >&2
    exit 1
fi

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SKIP_CALIBRATION=false
if [[ ${1:-} == "--skip-calibration" ]]; then
    SKIP_CALIBRATION=true
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
if ! apt-cache show python3-evdev >/dev/null 2>&1; then
    apt-get install -y software-properties-common
    add-apt-repository -y universe
    apt-get update
fi
apt-get install -y python3-evdev evtest

modprobe uinput
printf '%s\n' uinput > /etc/modules-load.d/dragonrise-gamepad-fix.conf

pkill -x xboxdrv 2>/dev/null || true
systemctl disable --now ng2131-gamepad.service 2>/dev/null || true
systemctl disable --now dragonrise-gamepad-fix.service 2>/dev/null || true

BACKUP_DIR="/var/backups/dragonrise-gamepad-fix-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"
for old_path in /etc/systemd/system/ng2131-gamepad.service /etc/xboxdrv/ng2131.xboxdrv; do
    if [[ -e "$old_path" ]]; then
        cp -a "$old_path" "$BACKUP_DIR/"
        rm -f "$old_path"
    fi
done

install -d -m 0755 /usr/local/lib/dragonrise-gamepad-fix
install -m 0644 "$ROOT_DIR/src/mapping.py" /usr/local/lib/dragonrise-gamepad-fix/mapping.py
install -m 0644 "$ROOT_DIR/src/device.py" /usr/local/lib/dragonrise-gamepad-fix/device.py
install -m 0755 "$ROOT_DIR/src/daemon.py" /usr/local/lib/dragonrise-gamepad-fix/daemon.py
install -m 0755 "$ROOT_DIR/src/calibrate.py" /usr/local/lib/dragonrise-gamepad-fix/calibrate.py
install -m 0755 "$ROOT_DIR/bin/dragonrise-gamepad-fix" /usr/local/bin/dragonrise-gamepad-fix
install -m 0755 "$ROOT_DIR/bin/dragonrise-gamepad-calibrate" /usr/local/bin/dragonrise-gamepad-calibrate
install -d -m 0755 /etc/dragonrise-gamepad-fix
if [[ ! -e /etc/dragonrise-gamepad-fix/profile.json ]]; then
    install -m 0644 "$ROOT_DIR/config/profile.json" /etc/dragonrise-gamepad-fix/profile.json
fi
install -m 0644 "$ROOT_DIR/systemd/dragonrise-gamepad-fix.service" /etc/systemd/system/dragonrise-gamepad-fix.service
install -m 0644 "$ROOT_DIR/udev/99-dragonrise-gamepad-fix.rules" /etc/udev/rules.d/99-dragonrise-gamepad-fix.rules

udevadm control --reload-rules
udevadm trigger --subsystem-match=input --action=change || true
systemctl daemon-reload

if [[ "$SKIP_CALIBRATION" == false ]]; then
    cat <<'EOF'

One-time targeted calibration starts now.

1. Connect the controller directly by USB.
2. Press its MODE/ANALOG button so the LED stays ON.
3. Close Steam, games, browser gamepad testers, AntiMicroX, and Input Remapper.
4. Press/move only the requested control, hold it briefly, then release it. No Enter key is needed.

EOF
    /usr/local/bin/dragonrise-gamepad-calibrate
fi

systemctl enable --now dragonrise-gamepad-fix.service
sleep 1
systemctl --no-pager --full status dragonrise-gamepad-fix.service || true

cat <<'EOF'

Installed.

The physical controller is now grabbed and replaced with:
  Xbox 360 Controller (DragonRise Fixed)

Verify:
  systemctl is-active dragonrise-gamepad-fix.service
  journalctl -u dragonrise-gamepad-fix.service -b --no-pager
  sudo evtest

Do not add an SDL_GAMECONTROLLERCONFIG override and do not remap this controller again in Steam.
EOF
