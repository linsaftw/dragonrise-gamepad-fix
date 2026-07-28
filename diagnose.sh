#!/usr/bin/env bash
set -u

printf 'DragonRise Gamepad Fix diagnostic\n'
printf '=================================\n'

if [[ -r /usr/local/lib/dragonrise-gamepad-fix/VERSION ]]; then
    printf 'Installed version: %s\n' "$(cat /usr/local/lib/dragonrise-gamepad-fix/VERSION)"
else
    printf 'Installed version: not installed\n'
fi

if [[ -r /etc/os-release ]]; then
    . /etc/os-release
    printf 'OS: %s\n' "${PRETTY_NAME:-unknown}"
fi
printf 'Kernel: %s\n' "$(uname -r)"
printf 'USB match:\n'
lsusb -d 0079:0006 2>/dev/null || echo '  not connected'
printf 'Service: %s\n' "$(systemctl is-active dragonrise-gamepad-fix.service 2>/dev/null || true)"
printf 'Enabled: %s\n' "$(systemctl is-enabled dragonrise-gamepad-fix.service 2>/dev/null || true)"
printf 'Virtual input device:\n'
grep -A10 -B2 'Xbox 360 Controller (DragonRise Fixed)' /proc/bus/input/devices 2>/dev/null || echo '  not present'
printf 'Installed profile:\n'
if [[ -r /etc/dragonrise-gamepad-fix/profile.json ]]; then
    cat /etc/dragonrise-gamepad-fix/profile.json
else
    echo '  profile not installed'
fi
printf 'Recent service log:\n'
journalctl -u dragonrise-gamepad-fix.service -b -n 60 --no-pager 2>/dev/null || true
