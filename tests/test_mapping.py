#!/usr/bin/env python3

import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mapping import (  # noqa: E402
    build_microntek_0079_0006_profile,
    canonical_event_name,
    digital_trigger,
    normalize_profile,
    scale_hat,
    scale_stick,
    update_axis_binding,
    update_button_binding,
)


def base_profile() -> dict:
    return {
        "profile_version": 2,
        "selected_profile": "base-v2",
        "axis_bindings": {
            "ABS_X": {"target": "ABS_X", "invert": False},
            "ABS_Y": {"target": "ABS_Y", "invert": False},
        },
        "button_bindings": {
            "BTN_TOP2": "BTN_TL",
            "BTN_PINKIE": "BTN_TR",
            "BTN_BASE": "ABS_Z",
            "BTN_BASE2": "ABS_RZ",
            "BTN_BASE3": "BTN_SELECT",
            "BTN_BASE4": "BTN_START",
            "BTN_BASE5": "BTN_THUMBL",
            "BTN_BASE6": "BTN_THUMBR",
        },
    }


class ScaleStickTest(unittest.TestCase):
    def test_center_is_zero(self) -> None:
        self.assertEqual(0, scale_stick(127, 0, 255, 127, False))

    def test_negative_extreme(self) -> None:
        self.assertEqual(-32768, scale_stick(0, 0, 255, 127, False))

    def test_positive_extreme(self) -> None:
        self.assertEqual(32767, scale_stick(255, 0, 255, 127, False))

    def test_inversion(self) -> None:
        self.assertEqual(32767, scale_stick(0, 0, 255, 127, True))


class ScaleHatTest(unittest.TestCase):
    def test_byte_range_negative(self) -> None:
        self.assertEqual(-1, scale_hat(0, 0, 255, 127, False))

    def test_byte_range_center(self) -> None:
        self.assertEqual(0, scale_hat(127, 0, 255, 127, False))

    def test_byte_range_positive(self) -> None:
        self.assertEqual(1, scale_hat(255, 0, 255, 127, False))

    def test_discrete_hat_negative_extreme_is_not_lost(self) -> None:
        self.assertEqual(-1, scale_hat(-1, -1, 1, 0, False))

    def test_discrete_hat_positive_extreme_is_not_lost(self) -> None:
        self.assertEqual(1, scale_hat(1, -1, 1, 0, False))

    def test_discrete_hat_center(self) -> None:
        self.assertEqual(0, scale_hat(0, -1, 1, 0, False))

    def test_inversion(self) -> None:
        self.assertEqual(1, scale_hat(-1, -1, 1, 0, True))


class DigitalTriggerTest(unittest.TestCase):
    def test_pressed(self) -> None:
        self.assertEqual(255, digital_trigger(1))

    def test_released(self) -> None:
        self.assertEqual(0, digital_trigger(0))


class CanonicalNameTest(unittest.TestCase):
    def test_joystick_alias_becomes_trigger(self) -> None:
        self.assertEqual("BTN_TRIGGER", canonical_event_name("BTN_JOYSTICK"))

    def test_xbox_a_alias_becomes_south(self) -> None:
        self.assertEqual("BTN_SOUTH", canonical_event_name("BTN_A"))


class ProfileUpdateTest(unittest.TestCase):
    def test_axis_target_is_unique(self) -> None:
        profile = update_axis_binding(base_profile(), "ABS_Z", "ABS_RX", -1)
        targets = [binding["target"] for binding in profile["axis_bindings"].values()]
        self.assertEqual(1, targets.count("ABS_RX"))

    def test_axis_positive_source_is_inverted(self) -> None:
        profile = update_axis_binding(base_profile(), "ABS_Z", "ABS_RX", 1)
        self.assertTrue(profile["axis_bindings"]["ABS_Z"]["invert"])

    def test_button_target_is_unique(self) -> None:
        profile = update_button_binding(base_profile(), "BTN_THUMB2", "BTN_SOUTH")
        self.assertEqual(1, list(profile["button_bindings"].values()).count("BTN_SOUTH"))

    def test_joystick_alias_replaces_trigger_instead_of_coexisting(self) -> None:
        profile = {
            "axis_bindings": {},
            "button_bindings": {"BTN_TRIGGER": "BTN_SOUTH"},
        }
        updated = update_button_binding(profile, "BTN_JOYSTICK", "BTN_NORTH")
        self.assertEqual({"BTN_TRIGGER": "BTN_NORTH"}, updated["button_bindings"])

    def test_original_profile_is_not_mutated(self) -> None:
        profile = base_profile()
        original = copy.deepcopy(profile)
        update_button_binding(profile, "BTN_THUMB2", "BTN_SOUTH")
        self.assertEqual(original, profile)


class MicrontekPresetTest(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = build_microntek_0079_0006_profile(base_profile())

    def test_verified_axis_sources(self) -> None:
        actual = {
            source: binding["target"]
            for source, binding in self.profile["axis_bindings"].items()
        }
        expected = {
            "ABS_X": "ABS_X",
            "ABS_Y": "ABS_Y",
            "ABS_Z": "ABS_RX",
            "ABS_RZ": "ABS_RY",
            "ABS_HAT0X": "ABS_HAT0X",
            "ABS_HAT0Y": "ABS_HAT0Y",
        }
        self.assertEqual(expected, actual)

    def test_verified_face_button_sources(self) -> None:
        actual = {
            source: self.profile["button_bindings"][source]
            for source in ("BTN_THUMB2", "BTN_THUMB", "BTN_TOP", "BTN_TRIGGER")
        }
        expected = {
            "BTN_THUMB2": "BTN_SOUTH",
            "BTN_THUMB": "BTN_EAST",
            "BTN_TOP": "BTN_NORTH",
            "BTN_TRIGGER": "BTN_WEST",
        }
        self.assertEqual(expected, actual)

    def test_preset_name(self) -> None:
        self.assertEqual(
            "microntek-usb-joystick-0079-0006-v2",
            self.profile["selected_profile"],
        )

    def test_no_joystick_alias_is_persisted(self) -> None:
        self.assertNotIn("BTN_JOYSTICK", self.profile["button_bindings"])


class NormalizeProfileTest(unittest.TestCase):
    def test_conflicting_aliases_are_rejected(self) -> None:
        profile = {
            "axis_bindings": {},
            "button_bindings": {
                "BTN_TRIGGER": "BTN_SOUTH",
                "BTN_JOYSTICK": "BTN_NORTH",
            },
        }
        with self.assertRaises(ValueError):
            normalize_profile(profile)


if __name__ == "__main__":
    unittest.main()
