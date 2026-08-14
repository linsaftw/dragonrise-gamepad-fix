# Changelog

## 2.0.1

- Swap only the Square and Triangle virtual outputs for the verified Microntek profile and interactive calibration: Square now emits Xbox X (`BTN_NORTH`), while Triangle emits Xbox Y (`BTN_WEST`).

## 2.0.0

- Fix D-pad events disappearing when the physical hat uses the discrete Linux range `-1, 0, 1`.
- Fix the `BTN_JOYSTICK` / `BTN_TRIGGER` numeric alias collision that could restore the wrong XABY order after calibration.
- Add an exact auto-selected profile for the verified `Microntek USB Joystick` `0079:0006` capability fingerprint.
- Calibrate and verify both directions of every repaired axis on unknown same-ID boards.
- Calibrate all four face buttons instead of assuming the right face button is already correct.
- Replace and back up the installed v1 profile during upgrade instead of preserving corrupted bindings.
- Fail installation when the systemd service or virtual controller is not actually available.

## 1.0.0

- Initial evdev/uinput remapper and targeted calibration workflow.
