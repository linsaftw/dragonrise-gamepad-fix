#!/usr/bin/env python3
"""One-time calibration for only the controls known to be broken."""

from __future__ import annotations

import argparse
import json
import os
import select
import sys
import time
from pathlib import Path
from typing import Dict, Tuple

from evdev import InputDevice, ecodes

from device import wait_for_device
from mapping import update_axis_binding, update_button_binding

AXIS_STEPS = (
    ("D-PAD UP", "ABS_HAT0Y"),
    ("D-PAD LEFT", "ABS_HAT0X"),
    ("RIGHT STICK UP", "ABS_RY"),
    ("RIGHT STICK LEFT", "ABS_RX"),
)

BUTTON_STEPS = (
    ("FACE BUTTON DOWN / CROSS / A", "BTN_SOUTH"),
    ("FACE BUTTON LEFT / SQUARE / X", "BTN_WEST"),
    ("FACE BUTTON UP / TRIANGLE / Y", "BTN_NORTH"),
)


def code_name(table: Dict[int, str], code: int) -> str:
    name = table.get(code)
    if isinstance(name, (list, tuple)):
        return name[0]
    if not isinstance(name, str):
        raise RuntimeError(f"Unsupported event code: {code}")
    return name


def drain(device: InputDevice) -> None:
    while True:
        try:
            if device.read_one() is None:
                return
        except BlockingIOError:
            return


def axis_center(device: InputDevice, code: int) -> Tuple[int, int, int]:
    info = device.absinfo(code)
    center = info.value
    midpoint = (info.min + info.max) // 2
    span = max(1, info.max - info.min)
    if abs(center - midpoint) > span * 0.20:
        center = midpoint
    return info.min, info.max, center


def normalized_excursion(value: int, minimum: int, maximum: int, center: int) -> float:
    denominator = maximum - center if value >= center else center - minimum
    return abs(value - center) / max(1, denominator)


def wait_for_center(device: InputDevice, code: int, minimum: int, maximum: int, center: int) -> None:
    while True:
        ready, _, _ = select.select([device.fd], [], [], 5.0)
        if not ready:
            return
        for event in device.read():
            if event.type != ecodes.EV_ABS or event.code != code:
                continue
            if normalized_excursion(event.value, minimum, maximum, center) <= 0.20:
                return


def capture_axis(device: InputDevice, label: str, used_codes: set[int]) -> Tuple[str, int]:
    drain(device)
    print(f"\nMove/press {label} once, hold briefly, then release it.", flush=True)

    candidates: Dict[int, Tuple[float, int, int, int, int]] = {}
    deadline: float | None = None

    while True:
        timeout = None if deadline is None else max(0.0, deadline - time.monotonic())
        ready, _, _ = select.select([device.fd], [], [], timeout)
        if not ready:
            if candidates:
                break
            continue

        for event in device.read():
            if event.type != ecodes.EV_ABS:
                continue
            if event.code in (ecodes.ABS_X, ecodes.ABS_Y) or event.code in used_codes:
                continue

            minimum, maximum, center = axis_center(device, event.code)
            excursion = normalized_excursion(event.value, minimum, maximum, center)
            if excursion < 0.60:
                continue

            sign = -1 if event.value < center else 1
            previous = candidates.get(event.code)
            if previous is None or excursion > previous[0]:
                candidates[event.code] = (excursion, sign, minimum, maximum, center)
            if deadline is None:
                deadline = time.monotonic() + 0.30

    if not candidates:
        raise RuntimeError(f"No absolute axis was captured for {label}")

    ranked = sorted(candidates.items(), key=lambda item: item[1][0], reverse=True)
    selected_code, selected = ranked[0]

    # Some 0079:0006 boards emit a duplicate ABS_Z axis together with the real
    # right-stick axis. Prefer the equally strong non-ABS_Z signal when present.
    if selected_code == ecodes.ABS_Z and len(ranked) > 1:
        second_code, second = ranked[1]
        if second[0] >= selected[0] - 0.10:
            selected_code, selected = second_code, second

    _excursion, sign, minimum, maximum, center = selected
    source_name = code_name(ecodes.ABS, selected_code)
    print(f"Captured {source_name} ({'negative' if sign < 0 else 'positive'} direction).", flush=True)
    wait_for_center(device, selected_code, minimum, maximum, center)
    return source_name, sign


def capture_button(device: InputDevice, label: str, used_codes: set[int]) -> str:
    drain(device)
    print(f"\nPress {label} once, then release it.", flush=True)

    while True:
        ready, _, _ = select.select([device.fd], [], [], None)
        if not ready:
            continue

        for event in device.read():
            if event.type != ecodes.EV_KEY or event.value != 1:
                continue
            if event.code in used_codes:
                print("That button was already captured. Press the requested physical button.", flush=True)
                continue

            source_name = code_name(ecodes.BTN, event.code)
            print(f"Captured {source_name}.", flush=True)
            return source_name


def parse_int(value: str) -> int:
    return int(value, 0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="/etc/dragonrise-gamepad-fix/profile.json")
    parser.add_argument("--vendor", type=parse_int, default=0x0079)
    parser.add_argument("--product", type=parse_int, default=0x0006)
    args = parser.parse_args()

    profile_path = Path(args.profile)
    with profile_path.open("r", encoding="utf-8") as handle:
        profile = json.load(handle)

    print("Waiting for DragonRise 0079:0006 controller...", flush=True)
    device = wait_for_device(args.vendor, args.product)
    print(f"Found: {device.name} at {device.path}", flush=True)
    print("The controller MODE/ANALOG LED must be ON.", flush=True)
    print("Only the controls already proven wrong will be calibrated.", flush=True)

    used_axes: set[int] = set()
    used_buttons: set[int] = set()

    try:
        device.grab()
        for label, target in AXIS_STEPS:
            source_name, source_sign = capture_axis(device, label, used_axes)
            source_code = ecodes.ecodes[source_name]
            used_axes.add(source_code)
            profile = update_axis_binding(profile, source_name, target, source_sign)

        for label, target in BUTTON_STEPS:
            source_name = capture_button(device, label, used_buttons)
            source_code = ecodes.ecodes[source_name]
            used_buttons.add(source_code)
            profile = update_button_binding(profile, source_name, target)
    finally:
        try:
            device.ungrab()
        except OSError:
            pass
        device.close()

    temporary = profile_path.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(profile, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temporary, profile_path)

    print("\nCalibration saved. Opposite directions were inferred automatically.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
