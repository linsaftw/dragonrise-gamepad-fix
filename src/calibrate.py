#!/usr/bin/env python3
"""Auto-profile or guided calibration for DragonRise 0079:0006 controllers."""

from __future__ import annotations

import argparse
import json
import os
import select
import sys
import time
from pathlib import Path
from typing import Dict, Iterable, Tuple

from evdev import InputDevice, ecodes

from device import wait_for_device
from mapping import (
    build_microntek_0079_0006_profile,
    canonical_event_name,
    normalize_profile,
    update_axis_binding,
    update_button_binding,
)

AXIS_PAIRS = (
    ("D-PAD UP", "D-PAD DOWN", "ABS_HAT0Y"),
    ("D-PAD LEFT", "D-PAD RIGHT", "ABS_HAT0X"),
    ("RIGHT STICK UP", "RIGHT STICK DOWN", "ABS_RY"),
    ("RIGHT STICK LEFT", "RIGHT STICK RIGHT", "ABS_RX"),
)

BUTTON_STEPS = (
    ("FACE BUTTON DOWN / CROSS / A", "BTN_SOUTH"),
    ("FACE BUTTON RIGHT / CIRCLE / B", "BTN_EAST"),
    ("FACE BUTTON LEFT / SQUARE / X", "BTN_NORTH"),
    ("FACE BUTTON UP / TRIANGLE / Y", "BTN_WEST"),
)

MICRONTEK_REQUIRED_AXES = {
    ecodes.ABS_X,
    ecodes.ABS_Y,
    ecodes.ABS_Z,
    ecodes.ABS_RZ,
    ecodes.ABS_HAT0X,
    ecodes.ABS_HAT0Y,
}

MICRONTEK_REQUIRED_BUTTONS = {
    ecodes.BTN_TRIGGER,
    ecodes.BTN_THUMB,
    ecodes.BTN_THUMB2,
    ecodes.BTN_TOP,
}


def code_name(table: Dict[int, object], code: int) -> str:
    raw = table.get(code)
    if isinstance(raw, str):
        names: Iterable[str] = (raw,)
    elif isinstance(raw, (list, tuple)):
        names = (name for name in raw if isinstance(name, str))
    else:
        raise RuntimeError(f"Unsupported event code: {code}")

    canonical = sorted({canonical_event_name(name) for name in names})
    if not canonical:
        raise RuntimeError(f"Unsupported event code: {code}")
    if "BTN_TRIGGER" in canonical:
        return "BTN_TRIGGER"
    return canonical[0]


def drain(device: InputDevice) -> None:
    while True:
        try:
            if device.read_one() is None:
                return
        except BlockingIOError:
            return


def snapshot_axes(device: InputDevice) -> Dict[int, Tuple[int, int, int]]:
    axes: Dict[int, Tuple[int, int, int]] = {}
    for code in device.capabilities(absinfo=False).get(ecodes.EV_ABS, []):
        info = device.absinfo(code)
        axes[code] = (info.min, info.max, info.value)
    return axes


def normalized_from_baseline(value: int, minimum: int, maximum: int, baseline: int) -> float:
    if value >= baseline:
        span = max(1, maximum - baseline)
    else:
        span = max(1, baseline - minimum)
    return abs(value - baseline) / span


def settle(device: InputDevice) -> None:
    time.sleep(0.25)
    drain(device)


def wait_for_baseline(
    device: InputDevice,
    code: int,
    minimum: int,
    maximum: int,
    baseline: int,
) -> None:
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        ready, _, _ = select.select([device.fd], [], [], 0.25)
        if not ready:
            return
        for event in device.read():
            if event.type != ecodes.EV_ABS or event.code != code:
                continue
            if normalized_from_baseline(event.value, minimum, maximum, baseline) <= 0.20:
                return


def capture_axis_direction(
    device: InputDevice,
    label: str,
    forbidden_codes: set[int],
) -> Tuple[str, int, int]:
    settle(device)
    baselines = snapshot_axes(device)
    print(f"\nMove/press {label} once, hold briefly, then release it.", flush=True)

    candidates: Dict[int, Tuple[float, int, int, int, int]] = {}
    collection_deadline: float | None = None
    prompt_deadline = time.monotonic() + 30.0

    while time.monotonic() < prompt_deadline:
        timeout = 0.5
        if collection_deadline is not None:
            timeout = max(0.0, min(timeout, collection_deadline - time.monotonic()))
        ready, _, _ = select.select([device.fd], [], [], timeout)
        if not ready:
            if candidates and collection_deadline is not None and time.monotonic() >= collection_deadline:
                break
            continue

        for event in device.read():
            if event.type != ecodes.EV_ABS or event.code in forbidden_codes:
                continue
            baseline_info = baselines.get(event.code)
            if baseline_info is None:
                continue
            minimum, maximum, baseline = baseline_info
            excursion = normalized_from_baseline(event.value, minimum, maximum, baseline)
            if excursion < 0.65:
                continue

            sign = -1 if event.value < baseline else 1
            previous = candidates.get(event.code)
            if previous is None or excursion > previous[0]:
                candidates[event.code] = (excursion, sign, minimum, maximum, baseline)
            if collection_deadline is None:
                collection_deadline = time.monotonic() + 0.25

    if not candidates:
        raise RuntimeError(f"Timed out without capturing an axis for {label}")

    selected_code, selected = max(candidates.items(), key=lambda item: item[1][0])
    _excursion, sign, minimum, maximum, baseline = selected
    source_name = code_name(ecodes.ABS, selected_code)
    print(f"Captured {source_name} ({'negative' if sign < 0 else 'positive'} direction).", flush=True)
    wait_for_baseline(device, selected_code, minimum, maximum, baseline)
    return source_name, selected_code, sign


def capture_axis_pair(
    device: InputDevice,
    negative_label: str,
    positive_label: str,
    target: str,
    used_codes: set[int],
) -> Tuple[str, int]:
    for attempt in range(1, 4):
        negative_name, negative_code, negative_sign = capture_axis_direction(
            device, negative_label, used_codes
        )
        positive_name, positive_code, positive_sign = capture_axis_direction(
            device, positive_label, used_codes
        )

        if negative_code == positive_code and negative_sign == -positive_sign:
            print(f"Verified {negative_label}/{positive_label} on {negative_name}.", flush=True)
            return negative_name, negative_sign

        print(
            "The two directions did not form one opposite axis. "
            f"Retrying this pair ({attempt}/3).",
            flush=True,
        )

    raise RuntimeError(f"Could not verify a stable axis pair for {target}")


def wait_for_button_release(device: InputDevice, code: int) -> None:
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        ready, _, _ = select.select([device.fd], [], [], 0.25)
        if not ready:
            return
        for event in device.read():
            if event.type == ecodes.EV_KEY and event.code == code and event.value == 0:
                return


def capture_button(device: InputDevice, label: str, used_codes: set[int]) -> str:
    settle(device)
    print(f"\nPress {label} once, then release it.", flush=True)
    deadline = time.monotonic() + 30.0

    while time.monotonic() < deadline:
        ready, _, _ = select.select([device.fd], [], [], 0.5)
        if not ready:
            continue

        for event in device.read():
            if event.type != ecodes.EV_KEY or event.value != 1:
                continue
            if event.code in used_codes:
                print("That physical button was already captured. Press the requested button.", flush=True)
                continue

            source_name = code_name(ecodes.BTN, event.code)
            print(f"Captured {source_name}.", flush=True)
            wait_for_button_release(device, event.code)
            return source_name

    raise RuntimeError(f"Timed out without capturing a button for {label}")


def is_verified_microntek(device: InputDevice) -> bool:
    if "microntek" not in device.name.casefold():
        return False
    capabilities = device.capabilities(absinfo=False)
    axes = set(capabilities.get(ecodes.EV_ABS, []))
    buttons = set(capabilities.get(ecodes.EV_KEY, []))
    return MICRONTEK_REQUIRED_AXES.issubset(axes) and MICRONTEK_REQUIRED_BUTTONS.issubset(buttons)


def save_profile(profile_path: Path, profile: Dict[str, object]) -> None:
    profile = normalize_profile(profile)
    temporary = profile_path.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(profile, handle, indent=2, sort_keys=True)
        handle.write("\n")
    os.replace(temporary, profile_path)


def parse_int(value: str) -> int:
    return int(value, 0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="/etc/dragonrise-gamepad-fix/profile.json")
    parser.add_argument("--vendor", type=parse_int, default=0x0079)
    parser.add_argument("--product", type=parse_int, default=0x0006)
    parser.add_argument(
        "--force-interactive",
        action="store_true",
        help="ignore verified built-in profiles and calibrate every repaired control",
    )
    args = parser.parse_args()

    profile_path = Path(args.profile)
    with profile_path.open("r", encoding="utf-8") as handle:
        profile = normalize_profile(json.load(handle))

    print("Waiting for DragonRise 0079:0006 controller...", flush=True)
    device = wait_for_device(args.vendor, args.product)
    print(f"Found: {device.name} at {device.path}", flush=True)
    print("The controller MODE/ANALOG LED must be ON.", flush=True)

    try:
        device.grab()

        if not args.force_interactive and is_verified_microntek(device):
            profile = build_microntek_0079_0006_profile(profile)
            save_profile(profile_path, profile)
            print(
                "Applied verified Microntek 0079:0006 v2 profile: "
                "D-pad, right stick, and all four face buttons.",
                flush=True,
            )
            return 0

        print("No exact built-in fingerprint selected; starting verified pair calibration.", flush=True)
        used_axes: set[int] = set()
        used_buttons: set[int] = set()

        for negative_label, positive_label, target in AXIS_PAIRS:
            source_name, negative_sign = capture_axis_pair(
                device,
                negative_label,
                positive_label,
                target,
                used_axes,
            )
            source_code = ecodes.ecodes[source_name]
            used_axes.add(source_code)
            profile = update_axis_binding(profile, source_name, target, negative_sign)

        for label, target in BUTTON_STEPS:
            source_name = capture_button(device, label, used_buttons)
            source_code = ecodes.ecodes[source_name]
            used_buttons.add(source_code)
            profile = update_button_binding(profile, source_name, target)

        profile["selected_profile"] = "interactive-verified-v2"
        save_profile(profile_path, profile)
        print("\nCalibration saved. Every axis pair and all four face buttons were verified.", flush=True)
        return 0
    finally:
        try:
            device.ungrab()
        except OSError:
            pass
        device.close()


if __name__ == "__main__":
    sys.exit(main())
