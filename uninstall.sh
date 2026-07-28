#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
    echo "Run this uninstaller as root: sudo ./uninstall.sh" >&2
    exit 1
fi

systemctl disable --now dragonrise-gamepad-fix.service 2>/dev/null || true
rm -f /etc/systemd/system/dragonrise-gamepad-fix.service
rm -f /usr/local/bin/dragonrise-gamepad-fix
rm -f /usr/local/bin/dragonrise-gamepad-calibrate
rm -rf /usr/local/lib/dragonrise-gamepad-fix
rm -rf /etc/dragonrise-gamepad-fix
rm -f /etc/modules-load.d/dragonrise-gamepad-fix.conf
rm -f /etc/udev/rules.d/99-dragonrise-gamepad-fix.rules
udevadm control --reload-rules
udevadm trigger --subsystem-match=input --action=change || true
systemctl daemon-reload

echo "DragonRise gamepad fix removed. Reconnect the controller to restore direct kernel input."
