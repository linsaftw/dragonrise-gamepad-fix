# Contributing

Submit verified mappings only. A useful report includes:

- `lsusb` vendor/product identity
- controller label/model
- Linux distribution and kernel
- whether MODE/ANALOG LED was enabled
- raw `evtest` event names for D-pad, both right-stick axes, and all four face buttons
- the generated `/etc/dragonrise-gamepad-fix/profile.json`

For axis mappings, record both opposite directions. A preset must not be added from a one-direction capture because an accidental control movement can look valid without proving the source axis and sign.

Use physical positions for face buttons: bottom, right, left, top. Do not infer the layout only from Linux aliases such as `BTN_X`, `BTN_Y`, `BTN_NORTH`, or `BTN_WEST`.

Do not include usernames, home paths, serial numbers, full hardware inventories, or unrelated logs.

Before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile src/*.py
bash -n install.sh uninstall.sh diagnose.sh \
  bin/dragonrise-gamepad-fix bin/dragonrise-gamepad-calibrate
python3 -m json.tool config/profile.json >/dev/null
```
