# Self-Balancing Robot (SBR) Project

This repository contains the code, documentation, and firmware for a
gesture‑controlled self‑balancing robot (SBR). Over the years, the project has
progressed through multiple numbered versions; each version lives in its own
subdirectory (`V3.1..3`, `V4`, `V5`, `V6`, `V7`, etc.) and typically represents a
stable snapshot of the Python application, configuration, and accompanying
Arduino sketch.

## Repository Layout

```
SBR/                  ← workspace root
├── README.md          ← you are here
├── SBR_7/             ← current Arduino firmware (version 7) (see SBR_7/SBR_7.ino)
├── ...other sketches  ← older / variant `.ino` files at root
├── V3.1..3/           ← legacy Python applications
├── V4/                ← Python code for version 4
├── V5/                ← Python code for version 5
├── V6/                ← Python code for version 6
├── V7/                ← Python code for version 7 (latest)
├── Testing/           ← experimental branches and utilities
├── Testing_2/         ← additional experiments
└── Proteus Simulation/← Proteus project files for circuit simulation
```

Each version directory contains a small Python application that uses
MediaPipe/OpenCV for hand detection, a configuration file (`config.json`),
and helper modules such as `gesture_logic.py`, `hand_detector.py`, and a
`main.py` entry point. The `requirements.txt` file in each folder lists the
Python dependencies pinning the appropriate package versions.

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

## Proteus Simulation

The `Proteus Simulation/` folder contains a `.pdsprj` project for simulating
hardware connections and verifying circuit behaviour. Backups are included in
the same directory.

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