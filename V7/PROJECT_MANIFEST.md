# SBR V7 Project Manifest

This file summarizes the contents and purpose of each file and folder in the V7 directory for easy onboarding, migration, or use with Claude.ai.

## Top-Level Files
| File/Folder         | Purpose |
|---------------------|---------|
| main.py             | Main entry point for gesture control pipeline |
| config.json         | All configuration: serial, Bluetooth, camera, gesture mapping |
| camera_config.py    | Camera initialization and config logic |
| dashboard.py        | Dashboard overlay for visual feedback |
| gesture_logic.py    | Finger array to command mapping, speed logic |
| gesture_stability.py| Debounce logic for stable gesture recognition |
| hand_detector.py    | MediaPipe-based hand detection wrapper |
| logger_config.py    | Logging setup for the Python app |
| ml_gesture.py       | ML-based gesture classification (dashboard only) |
| serial_comm.py      | Serial/Bluetooth communication with Arduino |
| README.md           | Quickstart and usage guide for V7 only |
| SBR_Hardware_V7.md  | Hardware and wiring reference for V7 |
| SBRMerged_V7.md     | Full merged code and documentation |

## Subfolders
| Folder              | Purpose |
|---------------------|---------|
| accel_offsets/      | Arduino sketch for IMU calibration |
| SBR_7/              | Arduino firmware for the robot (SBR_7.ino) |
| tests/              | Automated and closed-loop Python tests |

## tests/ Subfolder
| File                | Purpose |
|---------------------|---------|
| test_gesture_logic.py| Unit tests for gesture logic functions |
| test_gesture_stability.py| Unit tests for gesture stability/debounce |
| test_main_closed_loop.py| Simulates full gesture-to-command-to-serial flow |
| mock_serial_comm.py | Mock serial interface for closed-loop tests |
| run_all_tests.py    | Runs all tests in the tests/ folder |

---

**For full hardware and code details, see SBR_Hardware_V7.md and SBRMerged_V7.md.**
