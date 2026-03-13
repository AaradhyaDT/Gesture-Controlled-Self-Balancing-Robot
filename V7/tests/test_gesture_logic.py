
import unittest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from gesture_logic import fingers_to_cmd, speed_from_fingers

class TestGestureLogic(unittest.TestCase):
    def test_fingers_to_cmd(self):
        # 0-5 fingers, based on config.json mapping
        self.assertEqual(fingers_to_cmd([0,0,0,0,0]), "F")
        self.assertEqual(fingers_to_cmd([1,0,0,0,0]), "B")
        self.assertEqual(fingers_to_cmd([1,1,0,0,0]), "R")
        self.assertEqual(fingers_to_cmd([1,1,1,0,0]), "L")
        self.assertEqual(fingers_to_cmd([1,1,1,1,0]), "O")
        self.assertEqual(fingers_to_cmd([1,1,1,1,1]), "X")

    def test_speed_from_fingers(self):
        self.assertEqual(speed_from_fingers([0,0,0,0,0]), 0)
        self.assertEqual(speed_from_fingers([1,0,0,0,0]), 1)
        self.assertEqual(speed_from_fingers([1,1,0,0,0]), 2)
        self.assertEqual(speed_from_fingers([1,1,1,0,0]), 3)
        self.assertEqual(speed_from_fingers([1,1,1,1,0]), 4)
        self.assertEqual(speed_from_fingers([1,1,1,1,1]), 5)

if __name__ == "__main__":
    unittest.main()
