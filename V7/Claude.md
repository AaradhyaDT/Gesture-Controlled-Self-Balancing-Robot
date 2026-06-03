# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project
Gesture-Controlled Self-Balancing Robot (GCSBR) - V7 firmware (final stable)

## Hardware
- MPU6050 (I2C, addr 0x68) — IMU for pitch/roll
- TB6612FNG — dual motor driver
- HC-05 — Bluetooth SPP for gesture commands
- Arduino (AVR) platform

## Architecture
- PID control loop for self-balancing
- Watchdog timer fix for I2C freeze recovery
- Setpoint clamping to prevent motor oscillation
- Gesture commands received via Bluetooth serial

## Commands
- Build: Arduino IDE / arduino-cli
- Upload: arduino-cli upload

## Quick Start
1. Install prerequisites:
   - Arduino IDE or arduino-cli
   - AVR core (e.g., `arduino:avr`)
   - USB driver for your board and HC-05 Bluetooth
2. From `V7/` directory:
   - `arduino-cli compile --fqbn arduino:avr:uno .`
   - `arduino-cli upload -p COMx --fqbn arduino:avr:uno .`
3. Power hardware, pair HC-05, and test on a stable surface.

## Important Notes
- V7 is final stable release
- I2C freeze issue resolved via watchdog timer
- PID gains tuned: do not change without testing
- Raw handedness label used for gesture recognition (not display)