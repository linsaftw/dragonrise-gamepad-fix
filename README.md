# DragonRise Gamepad Fix v2.0.1 for Linux

Permanent libre remapping for generic PS2-style USB controllers that reuse USB identity `0079:0006`, especially the device reported by Linux as:

```text
Microntek USB Joystick
DragonRise Inc. PC TWIN SHOCK Gamepad
```

Repository target: `github.com/linsaftw/dragonrise-gamepad-fix`

## Verified environment

- Kubuntu / Ubuntu 26.04 LTS
- Linux kernel 7.0
- USB ID `0079:0006`
- PS2-style dual-analog controller with MODE/ANALOG LED enabled

No username, serial number, machine name, home path, or unrelated hardware data is collected or documented.

## v2.0.1 mapping correction

This release changes only the two affected face-button outputs: Square now emits Xbox X (`BTN_NORTH`) and Triangle now emits Xbox Y (`BTN_WEST`). Linux aliases `BTN_X` to `BTN_NORTH` and `BTN_Y` to `BTN_WEST`, so these symbolic direction names are intentionally different from the PS2 button positions.

## V2 fixes

V1 successfully repaired both analog sticks, but two implementation defects remained:

1. The physical D-pad reports discrete Linux hat values `-1`, `0`, and `1`. V1 used strict threshold comparisons that converted both extremes back to `0`, so every D-pad direction disappeared in the virtual controller.
2. Linux defines `BTN_JOYSTICK` and `BTN_TRIGGER` as two names for the same numeric event code. V1 could persist both names with different targets. When loaded, one numeric binding overwrote the other and restored the wrong XABY order.

V2 fixes both root causes, calibrates all four face buttons, verifies both directions of every repaired axis, and replaces the installed v1 profile instead of preserving its invalid state.

## Verified Microntek mapping

V2 contains an exact auto-selected profile for the captured Microntek capability fingerprint:

| Physical control | Raw Linux input | Virtual Xbox control |
|---|---|---|
| D-pad left/right | `ABS_HAT0X` | D-pad left/right |
| D-pad up/down | `ABS_HAT0Y` | D-pad up/down |
| Right stick left/right | `ABS_Z` | `ABS_RX` |
| Right stick up/down | `ABS_RZ` | `ABS_RY` |
| Cross / bottom | `BTN_THUMB2` | A / south |
| Circle / right | `BTN_THUMB` | B / east |
| Square / left | `BTN_TOP` | X (`BTN_NORTH`) |
| Triangle / top | `BTN_TRIGGER` | Y (`BTN_WEST`) |

The remaining buttons retain their existing correct layout.

## Install or upgrade from v1

Keep the MODE/ANALOG LED on. Close Steam, games, browser controller testers, AntiMicroX, Input Remapper, and any old `xboxdrv` process.

On Arch Linux, use an up-to-date system. The installer uses `pacman` to install `python-evdev` and `evtest` if needed.

Extract the release archive (skip `unzip` if you cloned the repository):

```bash
unzip dragonrise-gamepad-fix-v2.zip
cd dragonrise-gamepad-fix
sudo ./install.sh
```

No uninstall is required. The installer:

1. Stops the v1 service.
2. Backs up the complete previous installation under `/var/backups/dragonrise-gamepad-fix-v2-*`.
3. Replaces the v1 code and profile.
4. Detects the verified Microntek fingerprint and applies the exact profile automatically.
5. Falls back to interactive verified calibration only for an unknown same-ID controller.
6. Starts the systemd service and fails installation if the service or virtual controller is missing.

For the verified `Microntek USB Joystick`, installation should not ask for manual input.

## Force a fresh interactive calibration

Use this only for another physical board that also reports `0079:0006`:

```bash
sudo ./install.sh --force-calibration
```

V2 asks for opposite direction pairs and rejects mismatched captures:

- D-pad up, then down
- D-pad left, then right
- Right stick up, then down
- Right stick left, then right
- Face bottom, right, left, and top

This prevents accidental stick movement or stale events from being accepted as another control.

## Verify

```bash
./diagnose.sh
systemctl is-active dragonrise-gamepad-fix.service
sudo evtest
```

Select:

```text
Xbox 360 Controller (DragonRise Fixed)
```

Expected result:

- Both analog sticks work on the correct axes.
- All four D-pad directions work.
- Cross/Circle/Square/Triangle map to A/B/X/Y with Square = Xbox X and Triangle = Xbox Y.
- Inputs do not appear twice.

## Architecture

The service uses only standard Linux interfaces:

```text
physical 0079:0006 evdev device
        -> exclusive EVIOCGRAB
        -> v2 mapping
        -> uinput virtual Xbox controller
        -> Steam / SDL / games
```

It does not require `xboxdrv`, an SDL environment variable, Steam Input remapping, AntiMicroX, or Input Remapper.

## Commands

```bash
sudo systemctl restart dragonrise-gamepad-fix.service
systemctl status dragonrise-gamepad-fix.service --no-pager
journalctl -u dragonrise-gamepad-fix.service -f
./diagnose.sh
```

## Uninstall

```bash
sudo ./uninstall.sh
```

Reconnect the controller afterward to restore the original direct kernel device.

## Development verification

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile src/*.py
bash -n install.sh uninstall.sh diagnose.sh \
  bin/dragonrise-gamepad-fix bin/dragonrise-gamepad-calibrate
```

## Publish

```bash
git init
git add .
git commit -m "Release DragonRise Gamepad Fix v2"
gh repo create linsaftw/dragonrise-gamepad-fix \
  --public \
  --source=. \
  --remote=origin \
  --push
```

## Technical references

- Linux Xbox controller driver and D-pad axis behavior: <https://github.com/torvalds/linux/blob/master/drivers/input/joystick/xpad.c>
- Linux DragonRise HID driver: <https://github.com/torvalds/linux/blob/master/drivers/hid/hid-dr.c>
- Same `0079:0006` identity used by different layouts: <https://github.com/libsdl-org/SDL/issues/3197>
- Python-evdev/uinput documentation: <https://python-evdev.readthedocs.io/>

## License

GPL-3.0-or-later.
