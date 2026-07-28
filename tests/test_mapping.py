#!/usr/bin/env python3

import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mapping import (  # noqa: E402
    digital_trigger,
    scale_hat,
    scale_stick,
    update_axis_binding,
    update_button_binding,
)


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
    def test_negative(self) -> None:
        self.assertEqual(-1, scale_hat(0, 0, 255, 127, False))

    def test_center(self) -> None:
        self.assertEqual(0, scale_hat(127, 0, 255, 127, False))

    def test_positive(self) -> None:
        self.assertEqual(1, scale_hat(255, 0, 255, 127, False))

    def test_inversion(self) -> None:
        self.assertEqual(1, scale_hat(0, 0, 255, 127, True))


class DigitalTriggerTest(unittest.TestCase):
    def test_pressed(self) -> None:
        self.assertEqual(255, digital_trigger(1))

    def test_released(self) -> None:
        self.assertEqual(0, digital_trigger(0))


class ProfileUpdateTest(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = {
            "axis_bindings": {
                "ABS_RX": {"target": "ABS_RX", "invert": False},
                "ABS_RY": {"target": "ABS_RY", "invert": False},
            },
            "button_bindings": {
                "BTN_TRIGGER": "BTN_SOUTH",
                "BTN_TOP": "BTN_NORTH",
            },
        }

    def test_axis_target_is_unique(self) -> None:
        updated = update_axis_binding(self.profile, "ABS_Z", "ABS_RX", -1)
        targets = [binding["target"] for binding in updated["axis_bindings"].values()]
        self.assertEqual(1, targets.count("ABS_RX"))

    def test_axis_positive_source_is_inverted(self) -> None:
        updated = update_axis_binding(self.profile, "ABS_Z", "ABS_RX", 1)
        self.assertTrue(updated["axis_bindings"]["ABS_Z"]["invert"])

    def test_button_target_is_unique(self) -> None:
        updated = update_button_binding(self.profile, "BTN_THUMB2", "BTN_SOUTH")
        targets = list(updated["button_bindings"].values())
        self.assertEqual(1, targets.count("BTN_SOUTH"))


    def test_observed_axis_rotation_is_repaired(self) -> None:
        profile = self.profile
        profile = update_axis_binding(profile, "ABS_HAT0X", "ABS_HAT0Y", -1)
        profile = update_axis_binding(profile, "ABS_RY", "ABS_HAT0X", -1)
        profile = update_axis_binding(profile, "ABS_RX", "ABS_RY", -1)
        profile = update_axis_binding(profile, "ABS_HAT0Y", "ABS_RX", -1)
        self.assertEqual("ABS_RX", profile["axis_bindings"]["ABS_HAT0Y"]["target"])

    def test_observed_face_rotation_is_repaired(self) -> None:
        profile = {
            "axis_bindings": {},
            "button_bindings": {
                "BTN_TRIGGER": "BTN_SOUTH",
                "BTN_THUMB": "BTN_EAST",
                "BTN_THUMB2": "BTN_WEST",
                "BTN_TOP": "BTN_NORTH",
            },
        }
        profile = update_button_binding(profile, "BTN_THUMB2", "BTN_SOUTH")
        profile = update_button_binding(profile, "BTN_TOP", "BTN_WEST")
        profile = update_button_binding(profile, "BTN_TRIGGER", "BTN_NORTH")
        self.assertEqual("BTN_EAST", profile["button_bindings"]["BTN_THUMB"])

    def test_original_profile_is_not_mutated(self) -> None:
        original = copy.deepcopy(self.profile)
        update_button_binding(self.profile, "BTN_THUMB2", "BTN_SOUTH")
        self.assertEqual(original, self.profile)


if __name__ == "__main__":
    unittest.main()
