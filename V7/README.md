# SBR V7 — Quickstart & Overview

This folder contains all code, configuration, and documentation for the Gesture-Controlled Self-Balancing Robot, Version 7.

## Quickstart

### 1. Hardware Setup
- Assemble hardware as described in SBR_Hardware_V7.md
- Calibrate MPU-6050 using accel_offsets.ino if needed
- Upload SBR_7/SBR_7.ino to Arduino UNO

### 2. Python Environment
- Create and activate a virtual environment (optional but recommended):
  ```
  python -m venv .venv
  .venv\Scripts\activate  # Windows
  ```
- Install dependencies:
  ```
  pip install -r ../../requirements.txt
  ```

### 3. Configuration
- Edit config.json to set the correct Bluetooth COM port and camera index if needed

### 4. Running the Gesture Control
- Run the main Python script:
  ```
  python main.py
  ```
- Show your hand to the camera. The robot will respond to finger gestures as mapped in config.json.

### 5. Testing
- Run unit tests:
  ```
  python -m unittest discover tests
  ```

## Folder Structure
- `main.py` — Main entry point for gesture control
- `*.py` — Supporting modules (hand detection, gesture logic, etc.)
- `config.json` — All settings for serial, Bluetooth, camera, and gesture mapping
- `SBR_7/` — Arduino firmware for the robot
- `accel_offsets.ino` — IMU calibration sketch
- `SBR_Hardware_V7.md` — Hardware and wiring reference
- `SBRMerged_V7.md` — Full merged code and documentation
- `tests/` — Python unit tests

---
For full hardware details, see SBR_Hardware_V7.md. For code details, see SBRMerged_V7.md.
