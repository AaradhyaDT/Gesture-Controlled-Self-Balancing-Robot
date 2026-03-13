# V6 Gesture-Controlled SBR

This directory contains the updated Python application for the gesture‑controlled
self‑balancing robot (version 6).

## Getting Started

1. **Install dependencies** (use virtualenv):
   ```ps1
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   *Note:* the code runs under Python 3.8+; the requirements file pins
   MediaPipe, OpenCV, and other packages used for hand detection and ML.

2. **Configure**: edit `config.json` as needed. The default map handles
   all basic motion gestures:
   ```json
   "gesture_map": {
     "FIST":        "F",
     "OPEN_PALM":   "B",
     "POINTING":    "S",
     "PEACE":       "B",
     "THUMB_UP":    "F",
     "THUMBS_DOWN": "B",
     "ROCK_SIGN":   "L",
     "CALL_ME":     "R",
     "OK":          "S",
     "UNKNOWN":     "S"
   }
   ```
   Forward/backward/left/right gestures are now supported; unmapped
   gestures default to stop.  You can also enable Bluetooth by setting
   `"bluetooth": { "enabled": true }` in the config.  The app will
   attempt to auto-detect `/dev/tty*` or `COM*` ports when run on Windows
   and fall back to the specified `serial_port` entry otherwise.

3. **Run the app** from workspace root or this folder:
   ```ps1
   python V6/main.py
   ```
   The program auto‑detects the serial port (or Bluetooth adapter) and opens a
   camera window with a dashboard overlay showing detected landmarks,
   finger counts, ML classification, and the filtered command.

4. **Test gestures**:
   * Fist = forward
   * Open palm = backward
   * Rock sign = turn left
   * Call‑me (thumb + little finger) = turn right
   * No hand = emergency stop (robot balances)
   * Left hand fingers control **speed** (0–5)
   * Commands are stabilized via a 3‑frame filter to reduce jitter
     (see `gesture_stability.py`).

5. **Expand gestures** by adjusting `gesture_map` and/or the
   classifier.  The ML model lives in `ml_gesture.py` and can be retrained using
   the utilities in the earlier versions; see `train_gesture_model.py` in V5 for
   reference.  You can also remove or modify the stabilisation logic in
   `main.py` (search for the `GestureStability` usage) if you need lower
   latency.  Refer to `MergedV6.md` for full implementation details.

## Arduino Sketch

The firmware for the robot is unchanged from V6 and lives at the workspace
root as `SBR_6.ino`. It listens for single‑char commands over serial or
Bluetooth and drives the motors accordingly.  Upload this to the UNO+shield
using the Arduino IDE or `arduino-cli`.

Firmware lives at the workspace root as `SBR_6.ino`. Upload this to the
UNO+shield using the Arduino IDE or `arduino-cli`.

## Notes

- Serial packets are single‑char commands; the speed byte is intentionally
  omitted to avoid a flush bug on firmware v6.  Speed information is logged
  and shown on the dashboard but currently unused by the Arduino sketch.
- Left‑hand gestures adjust a `speed` variable which could be integrated
  in future firmware updates.
- The dashboard is invaluable for debugging ML misclassifications and
  verifying finger counts; it also displays a live FPS counter.
- For Bluetooth, the serial object will open `COMn` or `/dev/tty*` ports
  and is controlled via the `bluetooth` section of the configuration.
- See `MergedV6.md` for wiring diagrams, detailed changes, and extended notes.

### Troubleshooting

* **Camera won't open** – make sure no other app (e.g. Zoom) is using it
  and that OpenCV can access the right device index; set `CAMERA_INDEX` in
  `camera_config.py` if needed.
* **Serial port not found** – specify `"serial_port"` in `config.json` or
  disable Bluetooth if it's confusing the auto-detect logic.
* **ML model returns UNKNOWN frequently** – retrain with more samples or
  set a lower confidence threshold in `ml_gesture.py`.
