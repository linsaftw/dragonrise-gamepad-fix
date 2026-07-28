# Contributing

Submit verified mappings only. A useful report includes:

- `lsusb` vendor/product identity
- controller label/model
- Linux distribution and kernel
- whether MODE/ANALOG LED was enabled
- raw `evtest` event names for D-pad and both right-stick axes
- the generated `/etc/dragonrise-gamepad-fix/profile.json`

Do not include usernames, home paths, serial numbers, full hardware inventories, or unrelated logs.

Before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile src/*.py
bash -n install.sh uninstall.sh bin/dragonrise-gamepad-fix bin/dragonrise-gamepad-calibrate
```
