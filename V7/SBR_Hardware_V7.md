# SBR V7 Hardware and Connection Reference

## 1. Hardware Components

### Main Control & Processing
- **Arduino UNO** (main controller)
- **CNC Shield V3** (motor driver shield for Arduino UNO)

### Motion
- **2 × NEMA-17 Stepper Motors** (drive wheels)
- **2 × DRV8825 Stepper Motor Drivers** (plugged into CNC Shield V3, X and Y slots)

### Sensing
- **MPU-6050 IMU** (gyroscope + accelerometer, I2C interface)

### Communication
- **HC-05 Bluetooth Module** (wireless serial communication)

### Power
- **Battery** (suitable for motors and Arduino, e.g., 2S/3S LiPo)

### Other
- **Wheels, Chassis, Connectors, Wires**

---

## 2. Hardware Connections

| Component         | Arduino Pin / Shield | Notes                                  |
|-------------------|---------------------|----------------------------------------|
| CNC Shield V3     | Arduino UNO         | Plugs directly on top                  |
| NEMA-17 Motors    | CNC Shield X, Y     | X = Right motor, Y = Left motor        |
| DRV8825 Drivers   | CNC Shield X, Y     | Inserted into X and Y slots            |
| MPU-6050          | A4 (SDA), A5 (SCL)  | I2C bus, 3.3V power                    |
| HC-05 Bluetooth   | D10 (RX), D11 (TX)  | SoftwareSerial, 5V power               |
| Battery           | VIN, GND            | Power for Arduino and motors           |

**CNC Shield Step/Dir Pins:**
- Left Motor (Y): STEP = D3, DIR = D6
- Right Motor (X): STEP = D2, DIR = D5
- DRV8825 Enable: D8 (active LOW)

---

## 3. Software-Hardware Mapping

### Command Protocol (Python → Arduino)
- **Serial/Bluetooth:** Single raw integer byte
- **Command Mapping:**
    - 70 = Forward (0 fingers)
    - 66 = Backward (1 finger)
    - 76 = Turn Left (2 fingers)
    - 82 = Turn Right (3 fingers)
    - 79 = Rotate CW (4 fingers)
    - 88 = Rotate CCW (5 fingers)
    - 83 = Emergency Stop (no hand)

### Python Software (V7)
- **Hand Detection:** MediaPipe (via OpenCV)
- **Gesture Mapping:** Finger count → command (see config.json)
- **Serial/Bluetooth:** Uses pyserial to send command bytes
- **Configurable Ports:** Set in config.json (Bluetooth/Serial)

### Arduino Firmware (V6.9)
- **Receives command bytes via Bluetooth (primary) or USB Serial (fallback)**
- **Executes motion based on received command**
- **PID control for self-balancing**
- **MPU-6050 for angle feedback**

---

## 4. Reference Diagrams

### I2C Bus
- **MPU-6050**: A4 (SDA), A5 (SCL)

### Bluetooth
- **HC-05**: D10 (RX), D11 (TX)

### Stepper Motors
- **CNC Shield X, Y slots**: Connect to NEMA-17 motors

---

## 5. Notes
- **Calibrate MPU-6050** using accel_offsets.ino before first use or after hardware changes.
- **Set correct Bluetooth COM port** in config.json for Python script.
- **Power**: Ensure battery can supply required current for both motors and Arduino.
- **Emergency Stop**: No hand detected triggers E-Stop (byte 83).

---

**Date:** March 13, 2026

---

*This file documents all hardware and connection details for SBR V7. For full code and logic, see SBRMerged_V7.md.*
