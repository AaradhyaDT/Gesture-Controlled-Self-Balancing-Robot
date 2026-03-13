# Self-Balancing Robot (SBR) Project

This repository contains the code, documentation, and firmware for a
gesture‑controlled self‑balancing robot (SBR). Over the years, the project has
progressed through multiple numbered versions; each version lives in its own
subdirectory (`V3.1..3`, `V4`, `V5`, `V6`, `V7`, etc.) and typically represents a
stable snapshot of the Python application, configuration, and accompanying
Arduino sketch.

## Repository Layout

```
Gesture-Controlled-Self-Balancing-Robot/
├── README.md
├── LICENSE
├── SECURITY.md
├── requirements.txt
├── block_diagram_V7.svg
├── V7/                        # Latest stable version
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
│   ├── accel_offsets.ino
│   ├── accel_offsets/
│   │   └── accel_offsets.ino
│   ├── SBR_7/
│   │   └── SBR_7.ino         # Arduino firmware for V7
│   └── ... (other support files)
├── EOL Versions/              # Older and experimental versions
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
│       ├── ... (other scripts)
│       └── Testing_2/
│           ├── main.py
│           ├── SBR_5.ino
│           ├── SBR_6.ino
│           └── ...
├── Simulation/
│   ├── Matlab Simulation/
│   │   └── SBR.m
│   └── Proteus Simulation/
│       ├── SBR.pdsprj
│       ├── Backup Of SBR.pdsbak
│       └── ...
├── .gitignore
├── .venv/                     # Python virtual environment (if present)
├── .vscode/                   # VS Code settings (if present)
└── __pycache__/               # Python bytecode cache
```

Each version directory contains a small Python application that uses
MediaPipe/OpenCV for hand detection, a configuration file (`config.json`),
and helper modules such as `gesture_logic.py`, `hand_detector.py`, and a
`main.py` entry point. The `requirements.txt` file in the root lists the
Python dependencies for all versions.

## Getting Started (Latest Version)

The most up‑to‑date code lives in `V7/`. See `V7/README.md` for full
instructions, but in brief:

1. Create and activate a Python virtual environment (Python 3.8+):
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```

2. Adjust `V7/config.json` to map gestures to robot commands and enable
   Bluetooth if needed. The default configuration supports forward,
   backward, left, right, spin, and stop gestures.

3. Run the application from the workspace root or inside the version folder:
   ```powershell
   python V7/main.py
   ```
   A camera window will open showing landmark detection, the dashboard overlay,
   and filtered robot commands. The program auto‑detects `COM*`/`tty*` serial
   ports or Bluetooth adapters; override the port in the config if required.

4. Upload the Arduino sketch (`SBR_7/SBR_7.ino`) to an UNO+shield using the Arduino
  IDE or `arduino-cli`. The firmware listens for single‑character commands
  and drives the motors accordingly. V7 firmware supports dual-source input (Bluetooth primary, USB fallback), increased turning/spin speed, PID tuning corrections, and accelerometer calibration.

## Older Versions & Testing Branches

- **V6/** – previous stable version with finger-count gesture protocol.
- **V5/** – contains the previous gesture‑recognition code and a separate
  training utility (`train_gesture_model.py`). Useful for retraining or
  comparing classifier behaviour.
- **V4/** and **V3.1..3/** – earlier iterations, retained for reference.
- **Testing/** and **Testing_2/** – various experimental scripts, dataset
  collection tools, and alternate configurations. These are not guaranteed to
  be stable.

If you are unsure which version to work with, start in `V7/` unless you have a
specific reason to explore earlier code or training utilities.

## Development Notes

* Gesture classification is handled in `ml_gesture.py` and can be retrained
  with new samples (see V5's training scripts).
* Gesture stability filtering (`gesture_stability.py`) smooths noisy input; you
  can adjust or remove it for lower latency.
* The dashboard overlay (`dashboard.py`) is invaluable for debugging and
  demonstrates landmark positions, finger counts, and class probabilities.
* Serial communication is deliberately kept simple: commands are single
  characters. Speed values are logged but not yet consumed by the firmware.
* The configuration files are JSON and support customizing the gesture map,
  camera index, serial port, and Bluetooth settings.
* V7 firmware (`SBR_7/SBR_7.ino`) adds dual-source input (Bluetooth/USB), higher turning/spin speeds, improved PID tuning, and an accelerometer calibration tool (`accel_offsets.ino`).

## System Architecture

![System Block Diagram](block_diagram_V7.svg)

The diagram above shows the full signal flow from webcam input through the Python gesture pipeline, over Bluetooth to the Arduino, through the complementary filter and PID controller, and out to the NEMA-17 stepper motors.

## Simulation

### MATLAB Simulation (`Simulation/Matlab Simulation/SBR.m`)

A physics-based simulation of the self-balancing dynamics. Models the full closed-loop system including:

- **Plant**: nonlinear inverted-pendulum dynamics with real mass distribution (body, fan, battery, controller)
- **Sensor model**: accelerometer and gyro noise with a complementary filter (α = 0.98)
- **Actuator model**: motor resistance, back-EMF, torque constant, gear ratio, deadzone, and friction
- **Controller**: PID + feedforward on tilt angle, integral windup clamped to ±3
- **Disturbance**: 0.4 Nm sinusoidal external force
- **Safety**: simulation halts and flags a fall if tilt exceeds ±30°

Run in MATLAB or Octave:
```matlab
run('Simulation/Matlab Simulation/SBR.m')
```

Outputs: tilt response, motor voltage command, and motor torque plots, plus console metrics (overshoot, settling time, energy usage).

### Proteus Simulation (`Simulation/Proteus Simulation/`)

The `.pdsprj` project simulates hardware connections and verifies circuit behaviour. Backups are included in the same directory.

## Troubleshooting

Refer to the `V7/README.md` troubleshooting section for common issues such as
camera access errors, serial port detection failures, and ML misclassifications.

> **Tip:** when submitting bug reports or asking for help, mention which
> version directory you are working with and include the contents of your
> `config.json`.

## Project Files & Media

Additional project files including demo videos, dataset samples, circuit diagrams, and build documentation are available on Google Drive:

📁 [**Google Drive – Project Files**](https://drive.google.com/drive/folders/1td3fyFp3xL9dN7N9Xha0JUdF03g4J187?usp=sharing)

## 📄 License & Contact

For questions or collaboration, reach out to the project maintainer or open an
issue in the repository.

MIT License — see [LICENSE](LICENSE) for details.