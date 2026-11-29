import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

import statuslight  # noqa: E402


class StatusLightTests(unittest.TestCase):
    def test_colors_are_portalbase_dimmed(self):
        self.assertEqual(statuslight.scaled("connecting"), (0, 0, 10))
        self.assertEqual(statuslight.scaled("fetching"), (15, 10, 0))
        self.assertEqual(statuslight.scaled("received"), (0, 10, 0))
        self.assertEqual(statuslight.scaled("error"), (10, 0, 0))

    def test_unknown_state_is_off(self):
        self.assertEqual(statuslight.scaled("noe annet"), (0, 0, 0))

    def test_light_without_hardware_never_fails(self):
        light = statuslight.Light()
        light.set("received")
        self.assertEqual(light.state, "received")
        light._off_at = 0
        light.tick()
        self.assertEqual(light.state, "off")
        light.set("error")
        light.tick()
        self.assertEqual(light.state, "error")


if __name__ == "__main__":
    unittest.main()
