#!/usr/bin/env python3
"""Permanent evdev/uinput remapper for DragonRise 0079:0006 controllers."""

from __future__ import annotations

import argparse
import errno
import json
import select
import signal
import sys
import time
from pathlib import Path
from typing import Any, Dict

from evdev import AbsInfo, UInput, ecodes

from device import find_device
from mapping import digital_trigger, normalize_profile, scale_hat, scale_stick

RUNNING = True
VERSION = "2.0.0"

OUTPUT_CAPABILITIES = {
    ecodes.EV_KEY: [
        ecodes.BTN_SOUTH,
        ecodes.BTN_EAST,
        ecodes.BTN_NORTH,
        ecodes.BTN_WEST,
        ecodes.BTN_TL,
        ecodes.BTN_TR,
        ecodes.BTN_SELECT,
        ecodes.BTN_START,
        ecodes.BTN_MODE,
        ecodes.BTN_THUMBL,
        ecodes.BTN_THUMBR,
    ],
    ecodes.EV_ABS: [
        (ecodes.ABS_X, AbsInfo(0, -32768, 32767, 0, 0, 0)),
        (ecodes.ABS_Y, AbsInfo(0, -32768, 32767, 0, 0, 0)),
        (ecodes.ABS_RX, AbsInfo(0, -32768, 32767, 0, 0, 0)),
        (ecodes.ABS_RY, AbsInfo(0, -32768, 32767, 0, 0, 0)),
        (ecodes.ABS_Z, AbsInfo(0, 0, 255, 0, 0, 0)),
        (ecodes.ABS_RZ, AbsInfo(0, 0, 255, 0, 0, 0)),
        (ecodes.ABS_HAT0X, AbsInfo(0, -1, 1, 0, 0, 0)),
        (ecodes.ABS_HAT0Y, AbsInfo(0, -1, 1, 0, 0, 0)),
    ],
}

REQUIRED_AXIS_TARGETS = {
    "ABS_X",
    "ABS_Y",
    "ABS_RX",
    "ABS_RY",
    "ABS_HAT0X",
    "ABS_HAT0Y",
}

REQUIRED_FACE_TARGETS = {
    "BTN_SOUTH",
    "BTN_EAST",
    "BTN_WEST",
    "BTN_NORTH",
}


def parse_int(value: str) -> int:
    return int(value, 0)


def name_to_code(name: str) -> int:
    try:
        return ecodes.ecodes[name]
    except KeyError as error:
        raise ValueError(f"Unknown Linux input event name: {name}") from error


def handle_signal(_signum: int, _frame: object) -> None:
    global RUNNING
    RUNNING = False


def load_profile(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        profile = normalize_profile(json.load(handle))

    axis_targets = {binding["target"] for binding in profile["axis_bindings"].values()}
    missing_axes = REQUIRED_AXIS_TARGETS - axis_targets
    if missing_axes:
        raise ValueError(f"profile is not calibrated; missing axis targets: {sorted(missing_axes)}")

    button_targets = set(profile["button_bindings"].values())
    missing_faces = REQUIRED_FACE_TARGETS - button_targets
    if missing_faces:
        raise ValueError(f"profile is not calibrated; missing face targets: {sorted(missing_faces)}")

    return profile


def source_axis_info(device: Any, code: int) -> tuple[int, int, int]:
    info = device.absinfo(code)
    midpoint = (info.min + info.max) // 2
    center = info.value
    span = max(1, info.max - info.min)
    if abs(center - midpoint) > span * 0.20:
        center = midpoint
    return info.min, info.max, center


def initialize_virtual_device(virtual: UInput) -> None:
    for code in (
        ecodes.ABS_X,
        ecodes.ABS_Y,
        ecodes.ABS_RX,
        ecodes.ABS_RY,
        ecodes.ABS_Z,
        ecodes.ABS_RZ,
        ecodes.ABS_HAT0X,
        ecodes.ABS_HAT0Y,
    ):
        virtual.write(ecodes.EV_ABS, code, 0)
    virtual.syn()


def run_connected(device: Any, profile: Dict[str, Any]) -> None:
    capabilities = device.capabilities(absinfo=False)
    supported_abs = set(capabilities.get(ecodes.EV_ABS, []))
    supported_keys = set(capabilities.get(ecodes.EV_KEY, []))

    axis_bindings = {
        name_to_code(source): {
            "target": name_to_code(binding["target"]),
            "invert": bool(binding.get("invert", False)),
        }
        for source, binding in profile["axis_bindings"].items()
        if name_to_code(source) in supported_abs
    }
    button_bindings = {
        name_to_code(source): name_to_code(target)
        for source, target in profile["button_bindings"].items()
        if name_to_code(source) in supported_keys
    }
    axis_info = {code: source_axis_info(device, code) for code in axis_bindings}

    virtual = UInput(
        events=OUTPUT_CAPABILITIES,
        name="Xbox 360 Controller (DragonRise Fixed)",
        vendor=0x045E,
        product=0x028E,
        version=0x0200,
        bustype=ecodes.BUS_USB,
        phys="dragonrise-gamepad-fix/input0",
    )

    try:
        device.grab()
        initialize_virtual_device(virtual)
        print(f"Connected: {device.name} ({device.path})", flush=True)
        print(f"Virtual device: {virtual.device.path}", flush=True)
        print(f"Selected profile: {profile.get('selected_profile', 'unknown')}", flush=True)

        while RUNNING:
            ready, _, _ = select.select([device.fd], [], [], 0.5)
            if not ready:
                continue

            for event in device.read():
                if event.type == ecodes.EV_SYN:
                    if event.code == ecodes.SYN_REPORT:
                        virtual.syn()
                    continue

                if event.type == ecodes.EV_ABS:
                    binding = axis_bindings.get(event.code)
                    if binding is None:
                        continue

                    target = binding["target"]
                    minimum, maximum, center = axis_info[event.code]
                    invert = binding["invert"]

                    if target in (ecodes.ABS_HAT0X, ecodes.ABS_HAT0Y):
                        output_value = scale_hat(event.value, minimum, maximum, center, invert)
                    else:
                        output_value = scale_stick(event.value, minimum, maximum, center, invert)

                    virtual.write(ecodes.EV_ABS, target, output_value)
                    continue

                if event.type == ecodes.EV_KEY:
                    target = button_bindings.get(event.code)
                    if target is None:
                        continue

                    if target in (ecodes.ABS_Z, ecodes.ABS_RZ):
                        virtual.write(ecodes.EV_ABS, target, digital_trigger(event.value))
                    else:
                        virtual.write(ecodes.EV_KEY, target, event.value)
    finally:
        try:
            device.ungrab()
        except OSError:
            pass
        virtual.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="/etc/dragonrise-gamepad-fix/profile.json")
    parser.add_argument("--vendor", type=parse_int, default=0x0079)
    parser.add_argument("--product", type=parse_int, default=0x0006)
    args = parser.parse_args()

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    profile = load_profile(Path(args.profile))
    print(f"DragonRise gamepad fix v{VERSION} service started.", flush=True)

    while RUNNING:
        print("Waiting for DragonRise 0079:0006 controller...", flush=True)
        device = None
        while RUNNING and device is None:
            device = find_device(args.vendor, args.product)
            if device is None:
                time.sleep(1.0)
        if not RUNNING or device is None:
            break
        try:
            run_connected(device, profile)
        except OSError as error:
            if error.errno not in (errno.ENODEV, errno.EIO, errno.ENXIO):
                raise
            print("Controller disconnected; waiting for reconnection.", flush=True)
        finally:
            device.close()
        time.sleep(0.5)

    return 0


if __name__ == "__main__":
    sys.exit(main())
