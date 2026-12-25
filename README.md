# Gesture-Controlled Self-Balancing Robot

<img src="docs/logo.svg" alt="Gesture-Controlled-Self-Balancing-Robot logo" width="120">

<p align="center">
  <img src="docs/demo.gif" width="440" alt="Hardware demo: a raised hand signals to a laptop camera while the two-wheeled robot drives across a classroom floor and turns"><br>
  Hand gestures, read by a laptop camera, drive and turn the robot. <a href="https://aaradhyadt.github.io/assets/videos/GCSBR_working_demo.mp4">Watch the full video</a>.
</p>

This repository contains the code, documentation, and firmware for a
gesture‑controlled self‑balancing robot (SBR). The project has progressed
through multiple numbered versions; the current stable release is **V7**.

> Final update: the repository has been refreshed for the V7 stable release, with updated documentation, testing guidance, and a finalized project layout.

## Version History

| Version | Python app | Arduino firmware | Key change |
|---------|-----------|-----------------|------------|
| V3.1–3  | V3.x      | —               | Early prototype, basic balancing |
| V4      | V4        | —               | Gesture recognition added |
| V4.1    | V4.1      | —               | Minor gesture improvements |
| V5      | V5        | SBR_5.ino       | ML classifier, training utility |
| V6      | V6        | SBR_6.ino       | Finger-count protocol, BT control |
| V6.5    | V6.5      | SBR_6.6.ino     | On-spot spin commands (O/X) |
| V6.6    | V6.6      | SBR_6.6.ino     | BT port retry, silent-drop fix |
| V6.7    | V6.6      | SBR_6.7.ino     | Dual-source input (BT + USB fallback) |
| V6.8    | V6.6      | SBR_6_8.ino     | Turning/spin speed tuning, output clamp |
| **V7**  | **V6.6**  | **SBR_7.ino (V6.9)** | **Differential ramp-down, integrator bleed — current stable** |

> All 6.x firmware versions are EOL and archived under `EOL Versions/`.
> The active firmware is `SBR_7.ino` (internally versioned V6.9).


## Repository Layout & Improvements (V7)

```
Gesture-Controlled-Self-Balancing-Robot/
├── README.md
├── LICENSE
├── SECURITY.md
├── requirements.txt
├── block_diagram_V7.svg
├── V7/                        # Current stable version
│   ├── main.py
│   ├── config.json
│   ├── camera_config.py
│   ├── dashboard.py
│   ├── gesture_logic.py
│   ├── gesture_stability.py
│   ├── hand_detector.py
│   ├── logger_config.py
│   ├── ml_gesture.py
│   ├── serial_comm.py
│   ├── accel_offsets/
│   │   └── accel_offsets.ino  # Run once before flashing firmware
│   ├── SBR_7/
│   │   └── SBR_7.ino          # Active Arduino firmware (V6.9 internally)
│   ├── SBR_Hardware_V7.md     # Hardware and wiring reference (NEW)
│   ├── SBRMerged_V7.md        # Full merged code and documentation
│   ├── README.md              # Quickstart and V7-specific guide (NEW)
│   └── tests/                 # Automated and closed-loop Python tests (NEW)
│       ├── test_gesture_logic.py
│       ├── test_gesture_stability.py
│       ├── test_main_closed_loop.py
│       ├── mock_serial_comm.py
│       └── run_all_tests.py   # Run all tests at once
├── EOL Versions/              # Archived — not maintained
│   ├── V3.1..3/
│   ├── V4/
│   ├── V4.1/
│   ├── V5/
│   ├── V6/
│   ├── V6.5/
│   ├── V6.6/
│   ├── SBR_6.6/
│   │   └── SBR_6.6.ino
│   ├── SBR_6.7/
│   │   └── SBR_6.7.ino
│   ├── SBR_6.8/
│   │   └── SBR_6_8.ino
│   ├── SBR_6.9/
│   │   └── SBR_6_9.ino
│   └── Testing/
│       ├── 000TEST.py
│       ├── main.py
│       └── Testing_2/
│           ├── main.py
│           ├── SBR_5.ino
│           ├── SBR_6.ino
│           └── ...
├── Simulation/
│   ├── Matlab Simulation/
│   │   └── SBR.m              # Physics simulation faithful to V7 firmware
│   └── Proteus Simulation/
│       ├── SBR.pdsprj
│       └── Backup Of SBR.pdsbak
├── .gitignore
├── .venv/                     # Python virtual environment (if present)
└── .vscode/                   # VS Code settings (if present)
```

## System Architecture

![System Block Diagram](block_diagram_V7.svg)

The diagram above shows the full signal flow from webcam input through the
Python gesture pipeline, over Bluetooth to the Arduino, through the
complementary filter and PID controller, and out to the NEMA-17 stepper motors.


## Getting Started & Testing (V7)

1. Create and activate a Python virtual environment (Python 3.10+):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Calibrate the accelerometer once** (only needed when hardware changes):
   ```
   Upload V7/accel_offsets/accel_offsets.ino → open Serial Monitor at 9600 baud
   Note the "Balance value:" output → enter it as acc_calibration_value in SBR_7.ino
   ```

3. Upload `V7/SBR_7/SBR_7.ino` to the Arduino UNO via Arduino IDE or `arduino-cli`.

4. Adjust `V7/config.json` — set your HC-05 COM port, gesture map, and camera index.


5. Run the Python application:
  ```powershell
  python V7/main.py
  ```
  A camera window opens showing landmark detection, the dashboard overlay, and filtered robot commands. The program retries the configured BT port for up to 3 attempts before falling back to auto-detect.

### Automated & Closed-Loop Testing (NEW)
- All core logic is now covered by automated Python unit tests in `V7/tests/`.
- Closed-loop simulation (gesture → command → serial) is tested using a mock serial interface.
- To run all tests:
  ```powershell
  python V7/tests/run_all_tests.py
  ```
- For true hardware-in-the-loop, connect the robot and run `main.py` as above. For automated feedback parsing, add a log parser or feedback handler as needed.


## Development & Testing Notes

- Gesture classification is handled in `ml_gesture.py`. Retraining uses V5's
  `train_gesture_model.py` with new samples.
- `gesture_stability.py` now strictly requires the buffer to be full (default 6 frames) and all values identical before confirming a new command. Adjust `stability_frames` in `config.json` for lower latency (faster response) or higher for more stability.
- The dashboard overlay (`dashboard.py`) shows finger array, ML label, confirmed
  command, and left-hand speed level — invaluable for debugging.
- Serial communication uses a single integer byte per command. The byte values
  are defined in both `main.py` (`CMD_BYTES`) and `SBR_7.ino`.
- V7 firmware key fixes: differential ramp-down (`current_differential` stepped
  at 15 units/loop) and integrator bleed (`pid_i_mem *= 0.95`) on turn exit —
  prevents the topple-after-turn bug present in all 6.x versions.

## Simulation

### MATLAB (`Simulation/Matlab Simulation/SBR.m`)

Physics-based simulation faithful to `SBR_7.ino`. Models the full closed-loop
system using the exact PID gains (`Kp=16.4832, Ki=0.8, Kd=45`), 4 ms loop
timing, the firmware's nonlinear asymptotic stepper mapping, V6.9 differential
ramp, integrator bleed, `pid_setpoint` ramp via `pickup`, and self-balance trim.

```matlab
run('Simulation/Matlab Simulation/SBR.m')
```

Outputs four plots: tilt response, setpoint ramp, PID output + differential,
and left/right motor throttle — with gesture command regions colour-coded.

### Proteus (`Simulation/Proteus Simulation/`)

Circuit-level simulation of the hardware connections. Open `SBR.pdsprj` in
Proteus to verify wiring before physical assembly.


## Troubleshooting & Test Coverage


| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| Robot topples after turning | Using EOL 6.x firmware | Flash `SBR_7.ino` |
| BT connects to wrong COM port | HC-05 not powered before script | Power robot first, then run `main.py` |
| Camera not detected | Wrong index | Set `camera.index` in `config.json` |
| Gestures jittery | `stability_frames` too low | Increase to 8–10 in `config.json` |
| Robot leans at rest | Accelerometer not calibrated | Run `accel_offsets.ino`, update `acc_calibration_value` |
| Python logic fails | Test failures in V7/tests/ | Run `python V7/tests/run_all_tests.py` and check output |

> When reporting bugs, include your `config.json` and the version directory you
> are working from.


## Project Files & Media

Additional files including demo videos, dataset samples, circuit diagrams, and
build documentation:

📁 [**Google Drive – Project Files**](https://drive.google.com/drive/folders/1td3fyFp3xL9dN7N9Xha0JUdF03g4J187?usp=sharing)

## License & Contact

MIT License — see [LICENSE](LICENSE) for details.

For questions or collaboration, open an issue in the repository.