import unittest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from gesture_stability import GestureStability

class TestGestureStability(unittest.TestCase):
    def test_stability(self):
        gs = GestureStability()
        # Feed 5 unstable commands, then 6 stable 'F' commands
        for cmd in ['B', 'L', 'R', 'O', 'X']:
            gs.update(cmd)
        for _ in range(6):
            result = gs.update('F')
        self.assertEqual(result, 'F')
        # Now switch to 'B' and confirm stability
        for _ in range(6):
            result = gs.update('B')
        self.assertEqual(result, 'B')
        # If not enough stable frames, should hold last confirmed
        gs = GestureStability()
        # Feed less than stability_frames of 'L', confirmed should remain 'S'
        for _ in range(5):
            gs.update('L')
        self.assertEqual(gs.confirmed, 'S')
        # The 6th 'L' should confirm 'L'
        gs.update('L')
        self.assertEqual(gs.confirmed, 'L')

if __name__ == "__main__":
    unittest.main()
