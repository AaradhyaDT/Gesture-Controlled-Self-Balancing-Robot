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
