# Security Policy

## Project Overview

This security policy applies to the **Gesture-Controlled Self-Balancing Robot (SBR)** project,
a gesture-controlled self-balancing robot using MediaPipe/OpenCV for hand detection and
Arduino-based motor control firmware.


## Supported Versions

The following versions are currently supported for security updates and bug fixes:

| Version | Status        | Supported          |
| ------- | ------------- | ------------------ |
| V7      | Current Stable| :white_check_mark: |
| V6      | Maintained    | :white_check_mark: |
| V5      | Beta          | :white_check_mark: |
| V4.1    | Legacy Stable | :white_check_mark: |
| V4.0    | Superseded    | :x:                |
| V3.1..3 | Legacy        | :x:                |
| < V3.1  | Unsupported   | :x:                |

> **Recommended version:** Use `V7/` for the latest features, closed-loop testing, and security improvements.
> `V6` and `V4.1` remain supported for critical fixes.

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please follow the steps below:

1. **Do not open a public GitHub issue** for security vulnerabilities.
2. **Contact the project maintainer directly** via the contact details in the README, or open a **private GitHub security advisory** in this repository.
3. Include the following in your report:
   - Which version is affected (`V4.1`, `V5`, `V6`, etc.)
   - A description of the vulnerability and potential impact
   - Steps to reproduce (if applicable)
   - Any suggested fixes or mitigations

## What to Expect

- You will receive an acknowledgement within **72 hours** of submitting a report.
- The maintainer will investigate and provide a status update within **7 days**.
- If the vulnerability is **accepted**, a fix will be prioritized based on severity and a patched version will be released.
- If the vulnerability is **declined**, a clear explanation will be provided.

## Scope


This project involves:
- **Python application** (`V4–V7`): MediaPipe, OpenCV, serial communication, automated and closed-loop testing (V7+)
- **Arduino firmware** (`SBR_6.ino`, `SBR_7.ino` and variants): motor control, Bluetooth (HC-05), MPU-6050
- **Configuration files** (`config.json`): serial port, gesture mappings, Bluetooth settings


Security concerns most relevant to this project include:
- Unauthorized Bluetooth command injection to the robot
- Unsafe serial port handling
- Dependency vulnerabilities in `requirements.txt` packages
- Incomplete test coverage or bypassed logic in automated/closed-loop tests (V7+)


## Notes

- The HC-05 Bluetooth module uses a default PIN (`1234`). It is strongly recommended to change this via AT commands before deploying in any shared or public environment.
- Serial commands are single-character and unencrypted by design; do not use this system in security-critical environments without additional safeguards.
- V7+ includes automated and closed-loop Python tests. Ensure that any changes to security-relevant logic are covered by tests in `V7/tests/` and that test mocks do not bypass real security checks.
