#!/usr/bin/env bash
set -euo pipefail

VERSION="2.0.1"

if [[ ${EUID} -ne 0 ]]; then
    echo "Run this installer as root: sudo ./install.sh" >&2
    exit 1
fi

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
FORCE_CALIBRATION=false

case "${1:-}" in
    "") ;;
    --force-calibration) FORCE_CALIBRATION=true ;;
    *)
        echo "Usage: sudo ./install.sh [--force-calibration]" >&2
        exit 2
        ;;
esac

# Read os-release in a subshell so the distro's VERSION does not replace ours.
os_id="$(
    if [[ -r /etc/os-release ]]; then
        . /etc/os-release
    elif [[ -r /usr/lib/os-release ]]; then
        . /usr/lib/os-release
    fi
    printf '%s' "${ID:-}"
)"

missing_packages=()
if [[ "$os_id" == arch ]]; then
    for package in python-evdev evtest; do
        if ! pacman -Q "$package" >/dev/null 2>&1; then
            missing_packages+=("$package")
        fi
    done

    if ((${#missing_packages[@]} > 0)); then
        pacman -S --needed --noconfirm "${missing_packages[@]}"
    fi
elif command -v dpkg-query >/dev/null && command -v apt-get >/dev/null; then
    for package in python3-evdev evtest; do
        if ! dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null | grep -qx installed; then
            missing_packages+=("$package")
        fi
    done

    if ((${#missing_packages[@]} > 0)); then
        export DEBIAN_FRONTEND=noninteractive
        apt-get update
        if ! apt-cache show python3-evdev >/dev/null 2>&1; then
            apt-get install -y software-properties-common
            add-apt-repository -y universe
            apt-get update
        fi
        apt-get install -y "${missing_packages[@]}"
    fi
else
    echo "Dependency installation requires Arch Linux (pacman) or an APT-based distribution." >&2
    exit 1
fi

modprobe uinput
printf '%s\n' uinput > /etc/modules-load.d/dragonrise-gamepad-fix.conf

pkill -x xboxdrv 2>/dev/null || true
systemctl disable --now ng2131-gamepad.service 2>/dev/null || true
systemctl disable --now dragonrise-gamepad-fix.service 2>/dev/null || true
systemctl reset-failed dragonrise-gamepad-fix.service 2>/dev/null || true

BACKUP_DIR="/var/backups/dragonrise-gamepad-fix-v2-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BACKUP_DIR"

for old_path in \
    /etc/dragonrise-gamepad-fix \
    /etc/systemd/system/dragonrise-gamepad-fix.service \
    /etc/systemd/system/ng2131-gamepad.service \
    /etc/xboxdrv/ng2131.xboxdrv \
    /etc/udev/rules.d/99-dragonrise-gamepad-fix.rules \
    /usr/local/lib/dragonrise-gamepad-fix \
    /usr/local/bin/dragonrise-gamepad-fix \
    /usr/local/bin/dragonrise-gamepad-calibrate; do
    if [[ -e "$old_path" ]]; then
        cp -a --parents "$old_path" "$BACKUP_DIR/"
    fi
done

rm -f /etc/systemd/system/ng2131-gamepad.service
rm -f /etc/xboxdrv/ng2131.xboxdrv

install -d -m 0755 /usr/local/lib/dragonrise-gamepad-fix
install -m 0644 "$ROOT_DIR/src/mapping.py" /usr/local/lib/dragonrise-gamepad-fix/mapping.py
install -m 0644 "$ROOT_DIR/src/device.py" /usr/local/lib/dragonrise-gamepad-fix/device.py
install -m 0755 "$ROOT_DIR/src/daemon.py" /usr/local/lib/dragonrise-gamepad-fix/daemon.py
install -m 0755 "$ROOT_DIR/src/calibrate.py" /usr/local/lib/dragonrise-gamepad-fix/calibrate.py
install -m 0644 "$ROOT_DIR/VERSION" /usr/local/lib/dragonrise-gamepad-fix/VERSION
install -m 0755 "$ROOT_DIR/bin/dragonrise-gamepad-fix" /usr/local/bin/dragonrise-gamepad-fix
install -m 0755 "$ROOT_DIR/bin/dragonrise-gamepad-calibrate" /usr/local/bin/dragonrise-gamepad-calibrate

install -d -m 0755 /etc/dragonrise-gamepad-fix
# V2 deliberately replaces the v1 profile. Preserving it would preserve the
# alias collision and dead D-pad state this release repairs.
install -m 0644 "$ROOT_DIR/config/profile.json" /etc/dragonrise-gamepad-fix/profile.json

install -m 0644 "$ROOT_DIR/systemd/dragonrise-gamepad-fix.service" /etc/systemd/system/dragonrise-gamepad-fix.service
install -m 0644 "$ROOT_DIR/udev/99-dragonrise-gamepad-fix.rules" /etc/udev/rules.d/99-dragonrise-gamepad-fix.rules

udevadm control --reload-rules
udevadm trigger --subsystem-match=input --action=change || true
systemctl daemon-reload

cat <<'EOF'

DragonRise Gamepad Fix v2 profile setup
=======================================

- Existing v1 profile has been backed up and replaced.
- The known Microntek 0079:0006 fingerprint is applied automatically.
- Unknown same-ID boards fall back to verified two-direction axis calibration.
- Keep the controller MODE/ANALOG LED ON.

EOF

calibration_args=()
if [[ "$FORCE_CALIBRATION" == true ]]; then
    calibration_args+=(--force-interactive)
fi

if ! /usr/local/bin/dragonrise-gamepad-calibrate "${calibration_args[@]}"; then
    echo >&2
    echo "Profile setup failed. The service remains disabled." >&2
    echo "Backup: $BACKUP_DIR" >&2
    exit 1
fi

systemctl enable --now dragonrise-gamepad-fix.service

for _attempt in {1..20}; do
    if systemctl is-active --quiet dragonrise-gamepad-fix.service && \
       grep -q 'Xbox 360 Controller (DragonRise Fixed)' /proc/bus/input/devices 2>/dev/null; then
        break
    fi
    sleep 0.25
done

if ! systemctl is-active --quiet dragonrise-gamepad-fix.service; then
    systemctl --no-pager --full status dragonrise-gamepad-fix.service || true
    journalctl -u dragonrise-gamepad-fix.service -b -n 80 --no-pager || true
    echo "Installation failed: service did not remain active." >&2
    exit 1
fi

if ! grep -q 'Xbox 360 Controller (DragonRise Fixed)' /proc/bus/input/devices 2>/dev/null; then
    journalctl -u dragonrise-gamepad-fix.service -b -n 80 --no-pager || true
    echo "Installation failed: virtual controller was not created." >&2
    exit 1
fi

cat <<EOF

DragonRise Gamepad Fix v${VERSION} installed successfully.

Virtual controller:
  Xbox 360 Controller (DragonRise Fixed)

The old installed profile was replaced. Backup:
  ${BACKUP_DIR}

Verify:
  ./diagnose.sh
  sudo evtest

Select only the virtual Xbox controller in games. Do not add another Steam,
SDL, AntiMicroX, Input Remapper, or xboxdrv remap on top of it.
EOF
