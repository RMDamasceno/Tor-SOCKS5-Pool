import unittest

from stem.control import Controller, EventType


class StemApiCompatibilityTests(unittest.TestCase):
    def test_controller_and_event_types_are_importable(self):
        self.assertIsNotNone(Controller)
        self.assertIsNotNone(EventType.STREAM)
        self.assertIsNotNone(EventType.CIRC)


if __name__ == "__main__":
    unittest.main()
