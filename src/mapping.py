#!/usr/bin/env python3
"""Pure profile and value-mapping helpers."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict

STICK_MIN = -32768
STICK_MAX = 32767
TRIGGER_MIN = 0
TRIGGER_MAX = 255
PROFILE_VERSION = 2

# Linux input exposes several symbolic aliases for the same numeric code.
# Persist one stable spelling so an alias can never create duplicate dict keys
# that later overwrite each other when converted back to numeric event codes.
EVENT_NAME_ALIASES = {
    "BTN_JOYSTICK": "BTN_TRIGGER",
    "BTN_A": "BTN_SOUTH",
    "BTN_B": "BTN_EAST",
    "BTN_X": "BTN_NORTH",
    "BTN_Y": "BTN_WEST",
}


def canonical_event_name(name: str) -> str:
    return EVENT_NAME_ALIASES.get(name, name)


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
    if source_min >= source_center or source_center >= source_max:
        source_center = (source_min + source_max) // 2

    if value < source_center:
        span = max(1, source_center - source_min)
        excursion = (source_center - value) / span
        result = -1 if excursion >= 0.35 else 0
    elif value > source_center:
        span = max(1, source_max - source_center)
        excursion = (value - source_center) / span
        result = 1 if excursion >= 0.35 else 0
    else:
        result = 0

    return -result if invert else result


def digital_trigger(pressed: int) -> int:
    return TRIGGER_MAX if pressed else TRIGGER_MIN


def normalize_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    """Return a canonical v2 profile and reject conflicting alias duplicates."""
    updated = deepcopy(profile)
    normalized_axes: Dict[str, Dict[str, Any]] = {}
    for source, binding in updated.get("axis_bindings", {}).items():
        canonical_source = canonical_event_name(source)
        canonical_target = canonical_event_name(binding["target"])
        normalized = {
            "target": canonical_target,
            "invert": bool(binding.get("invert", False)),
        }
        previous = normalized_axes.get(canonical_source)
        if previous is not None and previous != normalized:
            raise ValueError(f"Conflicting axis alias bindings for {canonical_source}")
        normalized_axes[canonical_source] = normalized

    normalized_buttons: Dict[str, str] = {}
    for source, target in updated.get("button_bindings", {}).items():
        canonical_source = canonical_event_name(source)
        canonical_target = canonical_event_name(target)
        previous = normalized_buttons.get(canonical_source)
        if previous is not None and previous != canonical_target:
            raise ValueError(f"Conflicting button alias bindings for {canonical_source}")
        normalized_buttons[canonical_source] = canonical_target

    updated["profile_version"] = PROFILE_VERSION
    updated["axis_bindings"] = normalized_axes
    updated["button_bindings"] = normalized_buttons
    return updated


def update_axis_binding(
    profile: Dict[str, Any],
    source_code: str,
    target_code: str,
    source_sign_for_negative_target: int,
) -> Dict[str, Any]:
    """Bind a physical negative direction to one canonical negative direction."""
    if source_sign_for_negative_target not in (-1, 1):
        raise ValueError("source sign must be -1 or 1")

    source_code = canonical_event_name(source_code)
    target_code = canonical_event_name(target_code)
    updated = deepcopy(profile)
    rewritten: Dict[str, Dict[str, Any]] = {}

    for existing_source, binding in updated.get("axis_bindings", {}).items():
        canonical_source = canonical_event_name(existing_source)
        canonical_target = canonical_event_name(binding["target"])
        if canonical_source == source_code or canonical_target == target_code:
            continue
        rewritten[canonical_source] = {
            "target": canonical_target,
            "invert": bool(binding.get("invert", False)),
        }

    rewritten[source_code] = {
        "target": target_code,
        "invert": source_sign_for_negative_target == 1,
    }
    updated["profile_version"] = PROFILE_VERSION
    updated["axis_bindings"] = rewritten
    return updated


def update_button_binding(
    profile: Dict[str, Any],
    source_code: str,
    target_code: str,
) -> Dict[str, Any]:
    """Replace one canonical button target while preserving unrelated controls."""
    source_code = canonical_event_name(source_code)
    target_code = canonical_event_name(target_code)
    updated = deepcopy(profile)
    rewritten: Dict[str, str] = {}

    for existing_source, existing_target in updated.get("button_bindings", {}).items():
        canonical_source = canonical_event_name(existing_source)
        canonical_target = canonical_event_name(existing_target)
        if canonical_source == source_code or canonical_target == target_code:
            continue
        rewritten[canonical_source] = canonical_target

    rewritten[source_code] = target_code
    updated["profile_version"] = PROFILE_VERSION
    updated["button_bindings"] = rewritten
    return updated


def build_microntek_0079_0006_profile(base_profile: Dict[str, Any]) -> Dict[str, Any]:
    """Build the verified Microntek USB Joystick profile captured on Kubuntu."""
    profile = normalize_profile(base_profile)

    profile = update_axis_binding(profile, "ABS_HAT0Y", "ABS_HAT0Y", -1)
    profile = update_axis_binding(profile, "ABS_HAT0X", "ABS_HAT0X", -1)
    profile = update_axis_binding(profile, "ABS_RZ", "ABS_RY", -1)
    profile = update_axis_binding(profile, "ABS_Z", "ABS_RX", -1)

    profile = update_button_binding(profile, "BTN_THUMB2", "BTN_SOUTH")
    profile = update_button_binding(profile, "BTN_THUMB", "BTN_EAST")
    profile = update_button_binding(profile, "BTN_TOP", "BTN_WEST")
    profile = update_button_binding(profile, "BTN_TRIGGER", "BTN_NORTH")

    profile["selected_profile"] = "microntek-usb-joystick-0079-0006-v2"
    return normalize_profile(profile)
