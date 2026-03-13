# Merged_Tests_V7.md

This file contains all relevant test scripts, mock classes, and the test runner for the V7 system, merged for easy review and portability.

---

## mock_serial_comm.py
```python
class MockSerialComm:
    def __init__(self, logger=None, use_bluetooth=False):
        self.sent_bytes = []
        self.logger = logger
        self.use_bluetooth = use_bluetooth
        self.connected = False
    def connect(self, config=None):
        self.connected = True
        if self.logger:
            self.logger.info("MockSerialComm connected")
    def send_byte(self, value: int):
        self.sent_bytes.append(value)
        if self.logger:
            self.logger.info(f"Mock sent byte: {value}")
    def close(self):
        self.connected = False
        if self.logger:
            self.logger.info("MockSerialComm closed")
```

---

## run_all_tests.py
```python
import unittest

if __name__ == "__main__":
    loader = unittest.TestLoader()
    suite = loader.discover('.', pattern='test_*.py')
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(suite)
```

---

## test_gesture_stability.py
```python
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
```

---

## test_gesture_logic.py
```python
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
```

---

## test_main_closed_loop.py
```python
import unittest
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from gesture_logic import fingers_to_cmd
from tests.mock_serial_comm import MockSerialComm

class TestMainClosedLoop(unittest.TestCase):
    def test_command_flow(self):
        # Simulate main.py logic: gesture -> command -> serial
        mock_serial = MockSerialComm()
        # Simulate 0-5 fingers
        for n in range(6):
            fingers = [1]*n + [0]*(5-n)
            cmd = fingers_to_cmd(fingers)
            # Map to byte (as in main.py)
            CMD_BYTES = {"F":70, "B":66, "L":76, "R":82, "O":79, "X":88, "S":83}
            byte_val = CMD_BYTES.get(cmd, 83)
            mock_serial.send_byte(byte_val)
        # Check that all expected bytes were sent
        self.assertEqual(mock_serial.sent_bytes, [70,66,76,82,79,88])

if __name__ == "__main__":
    unittest.main()
```

---

All test and mock code above is merged for reference and review. To run tests, use the original .py files in this folder.
