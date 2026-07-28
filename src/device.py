#!/usr/bin/env python3
"""Shared evdev device discovery."""

from __future__ import annotations

import time
from typing import Optional

from evdev import InputDevice, ecodes, list_devices


def is_candidate(device: InputDevice, vendor: int, product: int) -> bool:
    if device.info.vendor != vendor or device.info.product != product:
        return False
    if "DragonRise Fixed" in device.name:
        return False

    capabilities = device.capabilities(absinfo=False)
    return ecodes.EV_ABS in capabilities and ecodes.EV_KEY in capabilities


def find_device(vendor: int, product: int) -> Optional[InputDevice]:
    for path in list_devices():
        try:
            device = InputDevice(path)
        except (FileNotFoundError, PermissionError, OSError):
            continue

        try:
            if is_candidate(device, vendor, product):
                return device
        except OSError:
            pass

        device.close()
    return None


def wait_for_device(vendor: int, product: int, interval_seconds: float = 1.0) -> InputDevice:
    while True:
        device = find_device(vendor, product)
        if device is not None:
            return device
        time.sleep(interval_seconds)
