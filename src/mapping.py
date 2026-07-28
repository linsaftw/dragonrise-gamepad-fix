#!/usr/bin/env python3
"""Pure mapping helpers for DragonRise gamepad remapping."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict

STICK_MIN = -32768
STICK_MAX = 32767
TRIGGER_MIN = 0
TRIGGER_MAX = 255


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))


def scale_stick(
    value: int,
    source_min: int,
    source_max: int,
    source_center: int,
    invert: bool,
) -> int:
    """Scale one source absolute axis to the signed Xbox stick range."""
    if source_min >= source_center or source_center >= source_max:
        source_center = (source_min + source_max) // 2

    if value >= source_center:
        denominator = max(1, source_max - source_center)
        result = round((value - source_center) * STICK_MAX / denominator)
    else:
        denominator = max(1, source_center - source_min)
        result = round((value - source_center) * -STICK_MIN / denominator)

    result = clamp(result, STICK_MIN, STICK_MAX)
    if invert:
        result = -result
    return clamp(result, STICK_MIN, STICK_MAX)


def scale_hat(
    value: int,
    source_min: int,
    source_max: int,
    source_center: int,
    invert: bool,
) -> int:
    """Convert a source axis to a digital hat value in {-1, 0, 1}."""
    negative_span = max(1, source_center - source_min)
    positive_span = max(1, source_max - source_center)

    if value < source_center - max(1, round(negative_span * 0.35)):
        result = -1
    elif value > source_center + max(1, round(positive_span * 0.35)):
        result = 1
    else:
        result = 0

    return -result if invert else result


def digital_trigger(pressed: int) -> int:
    return TRIGGER_MAX if pressed else TRIGGER_MIN


def update_axis_binding(
    profile: Dict[str, Any],
    source_code: str,
    target_code: str,
    source_sign_for_negative_target: int,
) -> Dict[str, Any]:
    """Bind a physical negative direction to one canonical negative direction."""
    if source_sign_for_negative_target not in (-1, 1):
        raise ValueError("source sign must be -1 or 1")

    updated = deepcopy(profile)
    axis_bindings = updated.setdefault("axis_bindings", {})

    for existing_source in list(axis_bindings):
        if existing_source == source_code:
            del axis_bindings[existing_source]
            continue
        if axis_bindings[existing_source].get("target") == target_code:
            del axis_bindings[existing_source]

    axis_bindings[source_code] = {
        "target": target_code,
        "invert": source_sign_for_negative_target == 1,
    }
    return updated


def update_button_binding(
    profile: Dict[str, Any],
    source_code: str,
    target_code: str,
) -> Dict[str, Any]:
    """Replace one canonical button target while preserving unrelated controls."""
    updated = deepcopy(profile)
    button_bindings = updated.setdefault("button_bindings", {})

    for existing_source in list(button_bindings):
        if existing_source == source_code:
            del button_bindings[existing_source]
            continue
        if button_bindings[existing_source] == target_code:
            del button_bindings[existing_source]

    button_bindings[source_code] = target_code
    return updated
