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

2. **Configure**: edit `config.json` as needed. For initial testing the file
   is pre‑populated with a limited gesture map:
   ```json
   "gesture_map": {
     "FIST": "F",
     "OPEN_PALM": "B",
     "POINTING": "S",
     ...
   }
   ```
   Only forward/backward commands are emitted; everything else becomes stop.

3. **Run the app** from workspace root or this folder:
   ```ps1
   python V6/main.py
   ```
   The program auto‑detects the serial port and opens a camera window with a
   dashboard overlay.

4. **Test gestures**:
   * Fist = forward
   * Open palm = backward
   * No hand = emergency stop (robot balances)

5. **Expand gestures** by adjusting `gesture_map` and removing the filter block
   in `main.py` (see comments). Refer to `MergedV6.md` for full implementation
   details.

## Arduino Sketch

Firmware lives at the workspace root as `SBR_6.ino`. Upload this to the
UNO+shield using the Arduino IDE or `arduino-cli`.

## Notes

- Serial packets are single‑char commands; speed is logged but not used yet.
- The dashboard helps debug ML classification and finger counts.
- See `MergedV6.md` for wiring diagrams, detailed changes, and extended notes.
