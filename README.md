# DragonRise Gamepad Fix for Linux

Permanent mapping repair for generic PS2-style USB controllers using the reused DragonRise USB identity `0079:0006`, including devices sold as **PC TWIN SHOCK**, **Generic USB Joystick**, and some **NG-2131-style** controllers.

Repository: `github.com/linsaftw/dragonrise-gamepad-fix`

## What this fixes

This project was created after a controller produced this exact bad layout on Kubuntu 26.04:

| Physical input | Wrong result |
|---|---|
| D-pad up | D-pad left |
| D-pad down | D-pad right |
| D-pad left | Right stick up |
| D-pad right | Right stick down |
| Right stick up | Right stick left |
| Right stick down | Right stick right |
| Right stick left/right | No usable logical input |
| Face left / Square / X | Face up / Triangle / Y |
| Face up / Triangle / Y | Face down / Cross / A |
| Face down / Cross / A | Face left / Square / X |

The remaining controls were already correct and are not manually recalibrated.

## Why the problem exists

`0079:0006` is not one reliable hardware model. Several inexpensive DragonRise and Microntek boards reuse the same vendor/product identity while exposing different HID descriptors and axis orders. A static mapping copied from another controller can therefore rotate the D-pad, cross the right-stick axes, or lose one axis entirely.

Linux's DragonRise HID driver also retains compatibility behavior for repeated generic-desktop axis usages rather than enforcing one universal physical layout. A VID/PID-only kernel quirk would fix one board and break another board carrying the same identity.

## The permanent approach

The service:

1. Finds only USB device `0079:0006`.
2. Hides the raw device from udev-based game APIs and exclusively grabs its evdev stream, preventing duplicate input.
3. Passes the known-good controls through a fixed DragonRise base profile.
4. Learns only the four broken direction axes and three broken face buttons.
5. Creates one standard virtual Xbox 360 controller through Linux `uinput`.
6. Runs continuously under systemd and handles unplug/replug automatically.

There is no SDL environment override, no per-game Steam remap, no AntiMicroX profile, and no `xboxdrv` dependency.

## Requirements

- Kubuntu/Ubuntu 22.04 or newer
- Python 3
- `python3-evdev`
- Linux `uinput`
- USB controller reporting vendor `0079`, product `0006`

The installer obtains `python3-evdev` and `evtest` from Ubuntu repositories.

## Install

Make sure the controller's **MODE/ANALOG LED is ON**. With the LED off, several boards intentionally make the right stick behave like face buttons.

```bash
unzip dragonrise-gamepad-fix.zip
cd dragonrise-gamepad-fix
sudo ./install.sh
```

The installer asks for exactly seven actions:

1. D-pad up
2. D-pad left
3. Right stick up
4. Right stick left
5. Face down / Cross / A
6. Face left / Square / X
7. Face up / Triangle / Y

Hold each requested direction briefly, then release it. Opposite directions are inferred automatically; no Enter key is required.

## Verify

```bash
systemctl is-active dragonrise-gamepad-fix.service
journalctl -u dragonrise-gamepad-fix.service -b --no-pager
sudo evtest
```

Select:

```text
Xbox 360 Controller (DragonRise Fixed)
```

Expected behavior:

- D-pad directions are independent from both sticks.
- Right-stick horizontal and vertical axes both work.
- Right-stick vertical movement does not become horizontal movement.
- Face down/left/up/right correspond to A/X/Y/B positions.
- Games receive input only from the fixed virtual controller. Raw diagnostic tools may still list the grabbed physical event node.

## Steam

Close Steam before installation. Reopen it after the service starts.

Use Steam's default controller settings. Do not create another remap for the physical `Generic USB Joystick`; applications should use only `Xbox 360 Controller (DragonRise Fixed)`.

## Recalibrate only the broken controls

```bash
sudo systemctl stop dragonrise-gamepad-fix.service
sudo dragonrise-gamepad-calibrate
sudo systemctl start dragonrise-gamepad-fix.service
```

## Service commands

```bash
sudo systemctl restart dragonrise-gamepad-fix.service
systemctl status dragonrise-gamepad-fix.service --no-pager
journalctl -u dragonrise-gamepad-fix.service -f
```

## Uninstall

From the repository directory:

```bash
sudo ./uninstall.sh
```

Reconnect the controller afterward. The kernel will expose the original unmodified device again.

## Privacy-safe diagnostic report

```bash
./diagnose.sh
```

This reports only the operating-system label, kernel, matching USB identity, service state, virtual-device entry, generated profile, and this service's recent log. It does not dump the full USB inventory or user files.

## Troubleshooting

### Controller not found

```bash
lsusb | grep -i '0079:0006'
```

If there is no result, this repository does not match the connected USB identity.

### Right stick acts like face buttons

Press the controller's MODE/ANALOG button. The LED must remain on, then recalibrate.

### Inputs appear twice

Stop other remappers and remove old per-session controller tools:

```bash
pkill -f antimicrox 2>/dev/null || true
pkill -f xboxdrv 2>/dev/null || true
sudo systemctl restart dragonrise-gamepad-fix.service
```

The service itself uses an exclusive evdev grab. Duplicate input normally means another virtual-controller tool is also running.

### Old `ng2131-gamepad.service`

The installer disables and backs up the obsolete service/config previously associated with an `xboxdrv` approach. Backups are stored under `/var/backups/dragonrise-gamepad-fix-*`.

## Scope and limitations

This project fixes one connected `0079:0006` controller at a time. It does not currently proxy force-feedback/rumble effects from the virtual controller back to the physical DragonRise device.

## Privacy and security

- No network access
- No telemetry
- No user-account or home-directory inspection
- Inspects input-device metadata to find `0079:0006`, then consumes events only from the matched controller
- Writes only to Linux `uinput`
- Runs as a system service because direct access to those devices normally requires elevated privileges

Testing notes disclose only the distribution and device class: Kubuntu 26.04 with a generic `0079:0006` PS2-style USB controller.

## Development

Run the pure mapping tests:

```bash
python3 -m unittest discover -s tests -v
```

Validate Python syntax:

```bash
python3 -m py_compile src/*.py
```

## Publish under LinsaFTW

```bash
git init
git add .
git commit -m "Add permanent DragonRise 0079:0006 Linux mapping fix"
gh repo create linsaftw/dragonrise-gamepad-fix \
  --public \
  --source=. \
  --remote=origin \
  --push
```

## Technical references

- Linux DragonRise HID driver: <https://github.com/torvalds/linux/blob/master/drivers/hid/hid-dr.c>
- SDL report covering different controllers with the same `0079:0006` identity: <https://github.com/libsdl-org/SDL/issues/3197>
- Known DragonRise analog-mode behavior and axis notes: <https://github.com/libretro/retroarch-joypad-autoconfig/blob/master/udev/DragonRise_X-Box_Gamepad_with_Force_Feedback.cfg>
- Python-evdev and uinput documentation: <https://python-evdev.readthedocs.io/>

## License

GPL-3.0-or-later. Contributions and additional verified controller profiles are welcome.
