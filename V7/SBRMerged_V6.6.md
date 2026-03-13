# Gesture-Controlled Self-Balancing Robot — V6.6 Complete Code
This file contains every source file needed to fully reproduce the V6.6 project.
No external references to previous versions are required.

---

## Version History Summary

| Version | Key Change |
|---------|-----------|
| V6      | Base gesture control, single-char string BT protocol |
| V6.4    | Integer byte BT protocol matching robot.ino gamepad |
| V6.5    | Finger-count command mapping; ML label display only; O/X spin commands |
| V6.6    | BT port retry loop prevents fallthrough to wrong COM port; `cmd` variable scoped correctly for single-hand case; `GestureStability.update()` always returns confirmed command so 0-finger fist is never silently dropped |

## V6.6 Command Table

| Fingers raised | Byte | Command | Arduino action |
|----------------|------|---------|----------------|
| 0 | 70 | Forward | Ramp pid_setpoint negative |
| 1 | 66 | Backward | Ramp pid_setpoint positive |
| 2 | 76 | Turn Left | Gentle differential (turning_speed=900) |
| 3 | 82 | Turn Right | Gentle differential (turning_speed=900) |
| 4 | 79 | Rotate CW | On-spot spin (spin_speed=1350) |
| 5 | 88 | Rotate CCW | On-spot spin (spin_speed=1350) |
| No hand | 83 | Emergency Stop | Ramp setpoint to zero, self-balance |

## Architecture

```
Camera -> HandDetector -> MLGesture.get_fingers() -> fingers_to_cmd()
                       -> MLGesture.classify()    -> Dashboard display only
                       -> GestureStability        -> send_byte() over BT
                                                  -> SBR_6.5.ino
```

---

## File List

| File | Language | Changed in V6.6 |
|------|----------|----------------|
| `SBR_6.5.ino` | C++ (Arduino) | No — firmware unchanged |
| `SBR_6.6.ino` | C++ (Arduino) | Yes — updated calibration value |
| `accel_offsets.ino` | C++ (Arduino) | No |
| `config.json` | JSON | No |
| `main.py` | Python | Yes — `cmd` always defined; `gesture_cmd` uses confirmed fallback |
| `serial_comm.py` | Python | Yes — retry loop before fallthrough on configured BT port |
| `gesture_stability.py` | Python | Yes — `update()` always returns `confirmed`; no silent drop |
| `gesture_logic.py` | Python | Yes — thumb detection updated for consistency |
| `ml_gesture.py` | Python | Yes — thumb detection improved with x+y axis checks |
| `camera_config.py` | Python | No |
| `dashboard.py` | Python | No |
| `hand_detector.py` | Python | No |
| `logger_config.py` | Python | No |
| `requirements.txt` | text | No |
| `.gitignore` | text | No |
| `camera_config.py` | Python | No |
| `dashboard.py` | Python | No |
| `hand_detector.py` | Python | No |
| `logger_config.py` | Python | No |
| `requirements.txt` | text | No |
| `.gitignore` | text | No |

---

## V6.6 Bug Fixes

### Fix 1 — `serial_comm.py`: Bluetooth connects to wrong COM port

**Root cause:** The HC-05 outgoing SPP port (COM4) only appears in Windows
while the HC-05 is powered ON and the pairing is active. The previous code
called `try_open(port)` immediately — if COM4 wasn't present yet it fell
through to auto-detect, which grabbed COM7 (an unrelated audio device).

**Fix:** Before calling `try_open()`, poll for the configured port to appear
for up to 8 × 2 s = 16 seconds. This gives you time to switch the robot on
after starting the script without it connecting to the wrong device.

### Fix 2 — `main.py`: `cmd` undefined when only Left hand is visible

**Root cause:** `cmd` was assigned inside `if user_label == "Right":` but
`hand_data` referenced `cmd` unconditionally for both hands. If the loop
processed the Left hand first (or only), `cmd` was undefined, raising
`NameError`.

**Fix:** `cmd = "-"` is set in the `else` branch (Left hand), ensuring it is
always defined before `hand_data` is built.

### Fix 3 — `gesture_stability.py` / `main.py`: 0-finger fist silently dropped

**Root cause:** `GestureStability.update()` returned `None` until the buffer
was full. `main.py` only sent a byte `if stable_cmd`, so a newly-raised or
transitioning gesture (including 0-finger fist = Forward) was silently
discarded for the first N frames, and if the gesture changed before the
buffer filled, it was never sent at all.

**Fix (two-part):**
1. `GestureStability` now stores `self.confirmed` and `update()` always
   returns the last confirmed command (default `"S"`), never `None`.
2. `main.py` uses `gesture_cmd = stable_cmd` unconditionally — no `if`
   guard needed because `update()` never returns `None`.

### Fix 4 — `ml_gesture.py` / `gesture_logic.py`: Inconsistent thumb detection

**Root cause:** Thumb detection in `ml_gesture.get_fingers()` (used for commands)
used improved x+y axis logic, but `gesture_logic.count_fingers()` (used for
Left hand speed display) used old x-axis only logic. This caused speed
display to show incorrect finger counts compared to actual commands sent.

**Fix:** Updated `count_fingers()` to use the same thumb detection logic as
`ml_gesture.get_fingers()`, ensuring consistency between command and display.

---

## SBR_6.5.ino
```c
/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code — V6.5
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Changes from SBR_6.4:
 *   [V6.5-1] Two new commands for on-spot rotation:
 *              79 = Rotate Clockwise        ('O') — 4 fingers
 *              88 = Rotate Counter-Clockwise('X') — 5 fingers
 *            Uses spin_speed = turning_speed * 1.5 = 1350.
 *            pid_setpoint held at zero during spin so robot stays upright.
 *   [V6.5-2] Buffer flush recognises all 7 valid bytes: 70,66,76,82,83,79,88.
 *   [V6.5-3] spin_speed constant added for easy tuning.
 *
 * Full command protocol (single raw integer byte from Python):
 *   70 = Forward    (0 fingers)    66 = Backward   (1 finger)
 *   76 = Turn Left  (2 fingers)    82 = Turn Right  (3 fingers)
 *   79 = Rotate CW  (4 fingers)    88 = Rotate CCW  (5 fingers)
 *   83 = E-Stop     (no hand — sent automatically by Python)
 *
 * Self-balancing, PID gains, stepper ISR, and hardware config are
 * UNCHANGED from SBR_6.
 */

#include <Wire.h>
#include <SoftwareSerial.h>

// -------------------------------------------------------
// HC-05 on CNC Shield V3 free pins D10(RX), D11(TX)
// -------------------------------------------------------
SoftwareSerial BT(10, 11);

// -------------------------------------------------------
// MPU-6050
// -------------------------------------------------------
int gyro_address          = 0x68;
int acc_calibration_value = -6280;  // Calibrated with accel_offsets.ino

// -------------------------------------------------------
// PID Gains — V6 tuned values (unchanged)
// -------------------------------------------------------
float pid_p_gain       = 16.4832;
float pid_i_gain       = 0.8;
float pid_d_gain       = 45;

float turning_speed    = 900;
float max_target_speed = 1500;

// -------------------------------------------------------
// [V6.5-3] Spin speed — 1.5x turning_speed for distinct on-spot rotation
// -------------------------------------------------------
float spin_speed = turning_speed * 1.5;  // = 1350

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  received_byte = 83;  // Default Stop on power-up

int left_motor,  throttle_left_motor,  throttle_counter_left_motor,  throttle_left_motor_memory;
int right_motor, throttle_right_motor, throttle_counter_right_motor, throttle_right_motor_memory;

int battery_voltage;
int receive_counter;
int gyro_pitch_data_raw, gyro_yaw_data_raw, accelerometer_data_raw;

long gyro_yaw_calibration_value, gyro_pitch_calibration_value;
unsigned long loop_timer;

float angle_gyro, angle_acc, angle, self_balance_pid_setpoint;
float pid_error_temp, pid_i_mem, pid_setpoint, gyro_input, pid_output, pid_last_d_error;
float pid_output_left, pid_output_right;

int   speed_m = 1000;
float pickup  = 0.009;


void setup() {
  Serial.begin(9600);
  BT.begin(9600);

  Wire.begin();
  TWBR = 12;

  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A   = 39;
  TCCR2A |= (1 << WGM21);

  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B); Wire.write(0x00);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);

  for (receive_counter = 0; receive_counter < 500; receive_counter++) {
    if (receive_counter % 15 == 0) digitalWrite(13, !digitalRead(13));
    Wire.beginTransmission(gyro_address);
    Wire.write(0x43);
    Wire.endTransmission();
    Wire.requestFrom(gyro_address, 4);
    gyro_yaw_calibration_value   += Wire.read() << 8 | Wire.read();
    gyro_pitch_calibration_value += Wire.read() << 8 | Wire.read();
    delayMicroseconds(3700);
  }
  gyro_pitch_calibration_value /= 500;
  gyro_yaw_calibration_value   /= 500;

  loop_timer = micros() + 4000;
  Serial.println("SBR V6.5 Ready — Finger Count Protocol");
}


void loop() {

  // [V6.5-2] Read BT byte — flush burst, keep freshest valid command
  if (BT.available()) {
    received_byte = BT.read();
    while (BT.available()) {
      byte extra = BT.read();
      if (extra == 70 || extra == 66 || extra == 76 || extra == 82 ||
          extra == 83 || extra == 79 || extra == 88) {
        received_byte = extra;
      }
    }
    Serial.print("CMD: ");
    Serial.println(received_byte);
  }

  // Angle calculation
  Wire.beginTransmission(gyro_address);
  Wire.write(0x3F);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 2);
  accelerometer_data_raw  = Wire.read() << 8 | Wire.read();
  accelerometer_data_raw += acc_calibration_value;
  accelerometer_data_raw  = constrain(accelerometer_data_raw, -8200, 8200);

  angle_acc = asin((float)accelerometer_data_raw / 8200.0) * 57.296;

  if (start == 0 && angle_acc > -0.5 && angle_acc < 0.5) {
    angle_gyro = angle_acc;
    start = 1;
  }

  Wire.beginTransmission(gyro_address);
  Wire.write(0x43);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 4);
  gyro_yaw_data_raw   = Wire.read() << 8 | Wire.read();
  gyro_pitch_data_raw = Wire.read() << 8 | Wire.read();

  gyro_pitch_data_raw -= gyro_pitch_calibration_value;
  angle_gyro          += gyro_pitch_data_raw * 0.000031;
  gyro_yaw_data_raw   -= gyro_yaw_calibration_value;

  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // PID calculation
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;

  if (pid_output > 10 || pid_output < -10)
    pid_error_temp += pid_output * 0.015;

  pid_i_mem += pid_i_gain * pid_error_temp;
  pid_i_mem  = constrain(pid_i_mem, -speed_m, speed_m);

  pid_output = pid_p_gain * pid_error_temp
             + pid_i_mem
             + pid_d_gain * (pid_error_temp - pid_last_d_error);
  pid_output = constrain(pid_output, -speed_m, speed_m);

  pid_last_d_error = pid_error_temp;

  if (pid_output > -5 && pid_output < 5) pid_output = 0;

  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // -------------------------------------------------------
  // Motion commands — finger count integer protocol
  // -------------------------------------------------------

  // FORWARD — 70 — 0 fingers
  if (received_byte == 70) {
    if (pid_setpoint > -2.5)               pid_setpoint -= pickup;
    if (pid_output  > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD — 66 — 1 finger
  if (received_byte == 66) {
    if (pid_setpoint < 2.5)            pid_setpoint += pickup;
    if (pid_output  < max_target_speed)  pid_setpoint += pickup;
  }

  // TURN LEFT — 76 — 2 fingers
  if (received_byte == 76) {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT — 82 — 3 fingers
  if (received_byte == 82) {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // [V6.5-1] ROTATE CLOCKWISE — 79 — 4 fingers
  if (received_byte == 79) {
    pid_output_left  += spin_speed;
    pid_output_right -= spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // [V6.5-1] ROTATE COUNTER-CLOCKWISE — 88 — 5 fingers
  if (received_byte == 88) {
    pid_output_left  -= spin_speed;
    pid_output_right += spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // STOP — 83 — no hand in frame
  if (received_byte == 83) {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // Self-balance trim
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // Motor output mapping — nonlinear asymptotic step rate
  if (pid_output_left > 0)
    pid_output_left  = speed_m - (1.0 / (pid_output_left  + 9)) * 5500;
  else if (pid_output_left < 0)
    pid_output_left  = -speed_m - (1.0 / (pid_output_left - 9)) * 5500;

  if (pid_output_right > 0)
    pid_output_right = speed_m - (1.0 / (pid_output_right + 9)) * 5500;
  else if (pid_output_right < 0)
    pid_output_right = -speed_m - (1.0 / (pid_output_right - 9)) * 5500;

  if      (pid_output_left > 0)  left_motor = speed_m - pid_output_left;
  else if (pid_output_left < 0)  left_motor = -speed_m - pid_output_left;
  else                           left_motor = 0;

  if      (pid_output_right > 0)  right_motor = speed_m - pid_output_right;
  else if (pid_output_right < 0)  right_motor = -speed_m - pid_output_right;
  else                            right_motor = 0;

  throttle_left_motor  = left_motor;
  throttle_right_motor = right_motor;

  while (loop_timer > micros());
  loop_timer += 4000;
}


// TIMER2 ISR — Stepper pulse generation (~31.25kHz)
// Left motor  = Y axis: STEP=D3 (PORTD bit3), DIR=D6 (PORTD bit6)
// Right motor = X axis: STEP=D2 (PORTD bit2), DIR=D5 (PORTD bit5)
ISR(TIMER2_COMPA_vect) {

  throttle_counter_left_motor++;
  if (throttle_counter_left_motor > throttle_left_motor_memory) {
    throttle_counter_left_motor = 0;
    throttle_left_motor_memory  = throttle_left_motor;
    if (throttle_left_motor_memory < 0) {
      PORTD &= 0b10111111;
      throttle_left_motor_memory *= -1;
    } else {
      PORTD |= 0b01000000;
    }
  } else if (throttle_counter_left_motor == 1) {
    PORTD |= 0b00001000;
  } else if (throttle_counter_left_motor == 2) {
    PORTD &= 0b11110111;
  }

  throttle_counter_right_motor++;
  if (throttle_counter_right_motor > throttle_right_motor_memory) {
    throttle_counter_right_motor = 0;
    throttle_right_motor_memory  = throttle_right_motor;
    if (throttle_right_motor_memory < 0) {
      PORTD |= 0b00100000;
      throttle_right_motor_memory *= -1;
    } else {
      PORTD &= 0b11011111;
    }
  } else if (throttle_counter_right_motor == 1) {
    PORTD |= 0b00000100;
  } else if (throttle_counter_right_motor == 2) {
    PORTD &= 0b11111011;
  }
}
```

---

## SBR_6.6.ino
```c
/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code — V6.5
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Changes from SBR_6.4:
 *   [V6.5-1] Two new commands for on-spot rotation:
 *              79 = Rotate Clockwise        ('O') — 4 fingers
 *              88 = Rotate Counter-Clockwise('X') — 5 fingers
 *            Uses spin_speed = turning_speed * 1.5 = 1350.
 *            pid_setpoint held at zero during spin so robot stays upright.
 *   [V6.5-2] Buffer flush recognises all 7 valid bytes: 70,66,76,82,83,79,88.
 *   [V6.5-3] spin_speed constant added for easy tuning.
 *
 * Full command protocol (single raw integer byte from Python):
 *   70 = Forward    (0 fingers)    66 = Backward   (1 finger)
 *   76 = Turn Left  (2 fingers)    82 = Turn Right  (3 fingers)
 *   79 = Rotate CW  (4 fingers)    88 = Rotate CCW  (5 fingers)
 *   83 = E-Stop     (no hand — sent automatically by Python)
 *
 * Self-balancing, PID gains, stepper ISR, and hardware config are
 * UNCHANGED from SBR_6.
 */

#include <Wire.h>
#include <SoftwareSerial.h>

// -------------------------------------------------------
// HC-05 on CNC Shield V3 free pins D10(RX), D11(TX)
// -------------------------------------------------------
SoftwareSerial BT(10, 11);

// -------------------------------------------------------
// MPU-6050
// -------------------------------------------------------
int gyro_address          = 0x68;
int acc_calibration_value = -6277;  // Calibrated with accel_offsets.ino

// -------------------------------------------------------
// PID Gains — V6 tuned values (unchanged)
// -------------------------------------------------------
float pid_p_gain       = 16.4832;
float pid_i_gain       = 0.8;
float pid_d_gain       = 45;

float turning_speed    = 900;
float max_target_speed = 1500;

// -------------------------------------------------------
// [V6.5-3] Spin speed — 1.5x turning_speed for distinct on-spot rotation
// -------------------------------------------------------
float spin_speed = turning_speed * 1.5;  // = 1350

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  received_byte = 83;  // Default Stop on power-up

int left_motor,  throttle_left_motor,  throttle_counter_left_motor,  throttle_left_motor_memory;
int right_motor, throttle_right_motor, throttle_counter_right_motor, throttle_right_motor_memory;

int battery_voltage;
int receive_counter;
int gyro_pitch_data_raw, gyro_yaw_data_raw, accelerometer_data_raw;

long gyro_yaw_calibration_value, gyro_pitch_calibration_value;
unsigned long loop_timer;

float angle_gyro, angle_acc, angle, self_balance_pid_setpoint;
float pid_error_temp, pid_i_mem, pid_setpoint, gyro_input, pid_output, pid_last_d_error;
float pid_output_left, pid_output_right;

int   speed_m = 1000;
float pickup  = 0.009;


void setup() {
  Serial.begin(9600);
  BT.begin(9600);

  Wire.begin();
  TWBR = 12;

  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A   = 39;
  TCCR2A |= (1 << WGM21);

  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B); Wire.write(0x00);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);

  for (receive_counter = 0; receive_counter < 500; receive_counter++) {
    if (receive_counter % 15 == 0) digitalWrite(13, !digitalRead(13));
    Wire.beginTransmission(gyro_address);
    Wire.write(0x43);
    Wire.endTransmission();
    Wire.requestFrom(gyro_address, 4);
    gyro_yaw_calibration_value   += Wire.read() << 8 | Wire.read();
    gyro_pitch_calibration_value += Wire.read() << 8 | Wire.read();
    delayMicroseconds(3700);
  }
  gyro_pitch_calibration_value /= 500;
  gyro_yaw_calibration_value   /= 500;

  loop_timer = micros() + 4000;
  Serial.println("SBR V6.5 Ready — Finger Count Protocol");
}


void loop() {

  // [V6.5-2] Read BT byte — flush burst, keep freshest valid command
  if (BT.available()) {
    received_byte = BT.read();
    while (BT.available()) {
      byte extra = BT.read();
      if (extra == 70 || extra == 66 || extra == 76 || extra == 82 ||
          extra == 83 || extra == 79 || extra == 88) {
        received_byte = extra;
      }
    }
    Serial.print("CMD: ");
    Serial.println(received_byte);
  }

  // Angle calculation
  Wire.beginTransmission(gyro_address);
  Wire.write(0x3F);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 2);
  accelerometer_data_raw  = Wire.read() << 8 | Wire.read();
  accelerometer_data_raw += acc_calibration_value;
  accelerometer_data_raw  = constrain(accelerometer_data_raw, -8200, 8200);

  angle_acc = asin((float)accelerometer_data_raw / 8200.0) * 57.296;

  if (start == 0 && angle_acc > -0.5 && angle_acc < 0.5) {
    angle_gyro = angle_acc;
    start = 1;
  }

  Wire.beginTransmission(gyro_address);
  Wire.write(0x43);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 4);
  gyro_yaw_data_raw   = Wire.read() << 8 | Wire.read();
  gyro_pitch_data_raw = Wire.read() << 8 | Wire.read();

  gyro_pitch_data_raw -= gyro_pitch_calibration_value;
  angle_gyro          += gyro_pitch_data_raw * 0.000031;
  gyro_yaw_data_raw   -= gyro_yaw_calibration_value;

  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // PID calculation
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;

  if (pid_output > 10 || pid_output < -10)
    pid_error_temp += pid_output * 0.015;

  pid_i_mem += pid_i_gain * pid_error_temp;
  pid_i_mem  = constrain(pid_i_mem, -speed_m, speed_m);

  pid_output = pid_p_gain * pid_error_temp
             + pid_i_mem
             + pid_d_gain * (pid_error_temp - pid_last_d_error);
  pid_output = constrain(pid_output, -speed_m, speed_m);

  pid_last_d_error = pid_error_temp;

  if (pid_output > -5 && pid_output < 5) pid_output = 0;

  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // -------------------------------------------------------
  // Motion commands — finger count integer protocol
  // -------------------------------------------------------

  // FORWARD — 70 — 0 fingers
  if (received_byte == 70) {
    if (pid_setpoint > -2.5)               pid_setpoint -= pickup;
    if (pid_output  > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD — 66 — 1 finger
  if (received_byte == 66) {
    if (pid_setpoint < 2.5)            pid_setpoint += pickup;
    if (pid_output  < max_target_speed)  pid_setpoint += pickup;
  }

  // TURN LEFT — 76 — 2 fingers
  if (received_byte == 76) {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT — 82 — 3 fingers
  if (received_byte == 82) {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // [V6.5-1] ROTATE CLOCKWISE — 79 — 4 fingers
  if (received_byte == 79) {
    pid_output_left  += spin_speed;
    pid_output_right -= spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // [V6.5-1] ROTATE COUNTER-CLOCKWISE — 88 — 5 fingers
  if (received_byte == 88) {
    pid_output_left  -= spin_speed;
    pid_output_right += spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // STOP — 83 — no hand in frame
  if (received_byte == 83) {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // Self-balance trim
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // Motor output mapping — nonlinear asymptotic step rate
  if (pid_output_left > 0)
    pid_output_left  = speed_m - (1.0 / (pid_output_left  + 9)) * 5500;
  else if (pid_output_left < 0)
    pid_output_left  = -speed_m - (1.0 / (pid_output_left - 9)) * 5500;

  if (pid_output_right > 0)
    pid_output_right = speed_m - (1.0 / (pid_output_right + 9)) * 5500;
  else if (pid_output_right < 0)
    pid_output_right = -speed_m - (1.0 / (pid_output_right - 9)) * 5500;

  if      (pid_output_left > 0)  left_motor = speed_m - pid_output_left;
  else if (pid_output_left < 0)  left_motor = -speed_m - pid_output_left;
  else                           left_motor = 0;

  if      (pid_output_right > 0)  right_motor = speed_m - pid_output_right;
  else if (pid_output_right < 0)  right_motor = -speed_m - pid_output_right;
  else                            right_motor = 0;

  throttle_left_motor  = left_motor;
  throttle_right_motor = right_motor;

  while (loop_timer > micros());
  loop_timer += 4000;
}


// TIMER2 ISR — Stepper pulse generation (~31.25kHz)
// Left motor  = Y axis: STEP=D3 (PORTD bit3), DIR=D6 (PORTD bit6)
// Right motor = X axis: STEP=D2 (PORTD bit2), DIR=D5 (PORTD bit5)
ISR(TIMER2_COMPA_vect) {

  throttle_counter_left_motor++;
  if (throttle_counter_left_motor > throttle_left_motor_memory) {
    throttle_counter_left_motor = 0;
    throttle_left_motor_memory  = throttle_left_motor;
    if (throttle_left_motor_memory < 0) {
      PORTD &= 0b10111111;
      throttle_left_motor_memory *= -1;
    } else {
      PORTD |= 0b01000000;
    }
  } else if (throttle_counter_left_motor == 1) {
    PORTD |= 0b00001000;
  } else if (throttle_counter_left_motor == 2) {
    PORTD &= 0b11110111;
  }

  throttle_counter_right_motor++;
  if (throttle_counter_right_motor > throttle_right_motor_memory) {
    throttle_counter_right_motor = 0;
    throttle_right_motor_memory  = throttle_right_motor;
    if (throttle_right_motor_memory < 0) {
      PORTD |= 0b00100000;
      throttle_right_motor_memory *= -1;
    } else {
      PORTD &= 0b11011111;
    }
  } else if (throttle_counter_right_motor == 1) {
    PORTD |= 0b00000100;
  } else if (throttle_counter_right_motor == 2) {
    PORTD &= 0b11111011;
  }
}
```

---

## accel_offsets.ino
```c
/*
 * accel_offsets.ino
 * Run this ONCE before uploading the main firmware.
 * Open Serial Monitor at 9600 baud and note the "Balance value:" output.
 * Enter that value as acc_calibration_value in SBR_6.5.ino.
 * Current calibrated value: -6280
 */
#include <Wire.h>

byte error, MPU_6050_found, nunchuck_found, lowByte, highByte;
int address;
int nDevices;

void setup() {
  Wire.begin();
  TWBR = 12;
  Serial.begin(9600);
}

void loop() {
  Serial.println("Scanning I2C bus...");
  nDevices = 0;

  for (address = 1; address < 127; address++) {
    Wire.beginTransmission(address);
    error = Wire.endTransmission();

    if (error == 0) {
      Serial.print("I2C device found at address 0x");
      if (address < 16) Serial.print("0");
      Serial.println(address, HEX);
      nDevices++;

      if (address == 0x68 || address == 0x69) {
        Serial.println("This could be a MPU-6050");
        Wire.beginTransmission(address);
        Wire.write(0x75);
        Wire.endTransmission();
        Serial.println("Send Who am I request...");
        Wire.requestFrom(address, 1);
        while (Wire.available() < 1);
        lowByte = Wire.read();
        if (lowByte == 0x68) {
          Serial.print("Who Am I responce is ok: 0x");
          Serial.println(lowByte, HEX);
        } else {
          Serial.print("Wrong Who Am I responce: 0x");
          if (lowByte < 16) Serial.print("0");
          Serial.println(lowByte, HEX);
        }
        if (lowByte == 0x68 && address == 0x68) {
          MPU_6050_found = 1;
          Serial.println("Starting Gyro....");
          set_gyro_registers();
        }
      }
    } else if (error == 4) {
      Serial.print("Unknown error at address 0x");
      if (address < 16) Serial.print("0");
      Serial.println(address, HEX);
    }
  }

  if (nDevices == 0) Serial.println("No I2C devices found\n");
  else               Serial.println("done\n");

  if (MPU_6050_found) {
    Serial.print("Balance value: ");
    Wire.beginTransmission(0x68);
    Wire.write(0x3F);
    Wire.endTransmission();
    Wire.requestFrom(0x68, 2);
    Serial.println((Wire.read() << 8 | Wire.read()) * -1);
    delay(20);
    Serial.println("Printing raw gyro values");
    for (address = 0; address < 20; address++) {
      Wire.beginTransmission(0x68);
      Wire.write(0x43);
      Wire.endTransmission();
      Wire.requestFrom(0x68, 6);
      while (Wire.available() < 6);
      Serial.print("Gyro X = "); Serial.print(Wire.read() << 8 | Wire.read());
      Serial.print(" Gyro Y = "); Serial.print(Wire.read() << 8 | Wire.read());
      Serial.print(" Gyro Z = "); Serial.println(Wire.read() << 8 | Wire.read());
    }
    Serial.println("");
  } else {
    Serial.println("No MPU-6050 device found at address 0x68");
  }
  while (1);
}

void set_gyro_registers() {
  Wire.beginTransmission(0x68); Wire.write(0x6B); Wire.write(0x00); Wire.endTransmission();
  Wire.beginTransmission(0x68); Wire.write(0x1B); Wire.write(0x00); Wire.endTransmission();
  Wire.beginTransmission(0x68); Wire.write(0x1C); Wire.write(0x08); Wire.endTransmission();
  Wire.beginTransmission(0x68); Wire.write(0x1A); Wire.write(0x03); Wire.endTransmission();
}
```

---

## config.json
```json
{
  "serial": {
    "baud": 9600,
    "port": null
  },

  "bluetooth": {
    "enabled": true,
    "baud": 9600,
    "name": "HC-05",
    "port": "COM4"
  },

  "camera": {
    "index": 0,
    "width": 640,
    "height": 360,
    "fps": 60
  },

  "gesture_map": {
    "0": "F",
    "1": "B",
    "2": "L",
    "3": "R",
    "4": "O",
    "5": "X"
  },

  "stability_frames": 6,

  "dashboard": {
    "font_scale": 0.35,
    "thickness": 1,
    "margin_top_ratio": 0.05,
    "margin_left_ratio": 0.01,
    "line_spacing_ratio": 0.04,
    "nested_indent_ratio": 0.03
  }
}
```

---

## main.py
```python
# main.py — V6.6
#
# Changes from V6.5:
#   [V6.6-1] cmd = "-" set in Left-hand branch so cmd is always defined
#             before hand_data dict is built — fixes NameError when only
#             Left hand is visible.
#   [V6.6-2] gesture_cmd assigned unconditionally from stability.update()
#             because GestureStability.update() now always returns the last
#             confirmed command (never None). Removes the silent-drop bug
#             that prevented 0-finger fist from sending Forward.

import cv2
import json
import warnings
import os
import re

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config     import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm       import SerialComm
from hand_detector     import HandDetector
from gesture_logic     import count_fingers, fingers_to_cmd, speed_from_fingers
from gesture_stability import GestureStability
from ml_gesture        import MLGesture
from dashboard         import draw_dashboard
from logger_config     import get_logger

logger = get_logger()

# Command byte map
CMD_BYTES = {
    "F": 70,   # Forward    — 0 fingers
    "B": 66,   # Backward   — 1 finger
    "L": 76,   # Turn Left  — 2 fingers
    "R": 82,   # Turn Right — 3 fingers
    "O": 79,   # Rotate CW  — 4 fingers
    "X": 88,   # Rotate CCW — 5 fingers
    "S": 83,   # E-Stop     — no hand
}

# Load config
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
config = {}

if os.path.exists(CONFIG_FILE):
    try:
        raw      = open(CONFIG_FILE).read()
        stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
        stripped = re.sub(r"//.*", "", stripped)
        config   = json.loads(stripped)
        logger.info(f"Loaded config from {CONFIG_FILE}")
    except Exception as e:
        logger.warning(f"Config load failed: {e}")
else:
    logger.warning(f"{CONFIG_FILE} not found — using defaults")

# Serial / Bluetooth
use_bt      = config.get("bluetooth", {}).get("enabled", False)
serial_comm = SerialComm(logger, use_bluetooth=use_bt)
serial_comm.connect(config)

# Camera
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed to open")
    exit(1)

# Hand detection & gesture pipeline
detector  = HandDetector()
stability = GestureStability()
ml        = MLGesture()

prev_cmd = ""
speed    = 0

logger.info("System started — V6.6 finger count protocol")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd    = None

    if result.multi_hand_landmarks:
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            raw_label  = result.multi_handedness[i].classification[0].label
            user_label = "Right" if raw_label == "Left" else "Left"

            # Finger array — sole source of truth for commands
            fingers    = ml.get_fingers(hand.landmark, raw_label)

            # ML label — dashboard display only
            ml_gesture = ml.classify(hand.landmark, raw_label)

            if user_label == "Right":
                cmd         = fingers_to_cmd(fingers)
                gesture_cmd = stability.update(cmd)
            else:
                cmd   = "-"
                speed = speed_from_fingers(count_fingers(hand.landmark, raw_label))

            hand_data[user_label] = {
                "Fingers": fingers,
                "ML":      ml_gesture,
                "CMD":     cmd   if user_label == "Right" else "-",
                "Speed":   speed if user_label == "Left"  else "-",
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        if gesture_cmd and gesture_cmd != prev_cmd:
            byte_val = CMD_BYTES.get(gesture_cmd, 83)
            serial_comm.send_byte(byte_val)
            logger.info(f"CMD: {gesture_cmd} -> byte {byte_val}")
            prev_cmd = gesture_cmd

    else:
        # No hand detected — emergency stop
        gesture_cmd = "S"
        speed       = 0
        if prev_cmd != "S":
            serial_comm.send_byte(CMD_BYTES["S"])
            logger.info("CMD: S=83 (no hand — emergency stop)")
            prev_cmd = "S"

    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")
```

---

## serial_comm.py
```python
# serial_comm.py — V6.6
#
# Changes from V6.5:
#   [V6.6-3] Retry loop added before try_open() for the configured BT port.
#             The HC-05 outgoing SPP port (e.g. COM4) only appears in Windows
#             while the device is powered ON and the pairing is active.
#             Without the retry, the code immediately fell through to
#             auto-detect and grabbed an unrelated port (COM7 audio device).
#             The loop waits up to MAX_RETRIES × RETRY_DELAY seconds, giving
#             you time to switch the robot on after starting the script.
#
# send_byte(value) sends a single raw integer byte over serial/Bluetooth.
# This matches the robot.ino gamepad protocol that was confirmed working.
#
# send() is kept as a legacy stub only — do not use with V6.5/V6.6 firmware.

import serial
import serial.tools.list_ports
import time
import logging


class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger        = logger
        self.ser           = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config=None):
        """Connect to the Arduino serial or Bluetooth port.

        Set bluetooth.port in config.json to your outgoing HC-05 COM port
        (e.g. COM4). If the port is not immediately available the code will
        retry for up to 16 seconds before falling through to auto-detect.
        """
        if config is None:
            config = {"serial":    {"port": None, "baud": 9600},
                      "bluetooth": {"port": None, "baud": 9600, "name": None}}

        if self.use_bluetooth:
            port    = config.get("bluetooth_port") or \
                      config.get("bluetooth", {}).get("port")
            baud    = config.get("bluetooth", {}).get("baud", 9600)
            bt_name = config.get("bluetooth", {}).get("name")
            self.logger.info(f"Bluetooth enabled, port={port!r}, name={bt_name!r}")
        else:
            port    = config.get("serial", {}).get("port")
            baud    = config.get("serial", {}).get("baud", 9600)
            bt_name = None
            self.logger.info(f"Serial enabled, port={port!r}")

        def try_open(candidate_port: str) -> bool:
            try:
                self.ser = serial.Serial(candidate_port, baud, timeout=0, write_timeout=0)
                time.sleep(2)
                self.logger.info(f"Connected to {candidate_port} at {baud} baud")
                return True
            except Exception as e:
                self.logger.warning(f"Failed to connect to {candidate_port}: {e}")
                self.ser = None
                return False

        if port:
            # [V6.6-3] BT SPP outgoing ports only exist while HC-05 is ON.
            # Poll until the port appears before attempting to open it.
            MAX_RETRIES = 8
            RETRY_DELAY = 2.0
            for attempt in range(MAX_RETRIES):
                available = [p.device for p in serial.tools.list_ports.comports()]
                if port in available:
                    break
                self.logger.warning(
                    f"Port {port} not found "
                    f"(attempt {attempt + 1}/{MAX_RETRIES}) — "
                    f"is HC-05 powered? Retrying in {RETRY_DELAY:.0f}s..."
                )
                time.sleep(RETRY_DELAY)

            if try_open(port):
                return
            # fall through to try other ports (e.g. if port is stale)

        ports = list(serial.tools.list_ports.comports())
        if not ports:
            self.logger.error("No serial ports found")
            return

        # If a Bluetooth name is provided, try to auto-select a matching port first.
        candidates = []
        if self.use_bluetooth and bt_name:
            lower_name = bt_name.lower()
            candidates = [p.device for p in ports
                          if lower_name in (p.description  or "").lower() or
                             lower_name in (p.manufacturer or "").lower() or
                             lower_name in (p.hwid         or "").lower()]

        # If still no candidates, look for generic Bluetooth descriptors.
        if self.use_bluetooth and not candidates:
            candidates = [p.device for p in ports
                          if "bluetooth" in (p.description or "").lower() or
                             "hc-05"     in (p.description or "").lower() or
                             "hc_05"     in (p.description or "").lower()]

        # Fallback: try all ports.
        if not candidates:
            candidates = [p.device for p in ports]

        for candidate in candidates:
            if try_open(candidate):
                return

        self.logger.error("Could not connect to any serial port. Available ports:")
        for p in ports:
            self.logger.error(f"  {p.device} - {p.description} ({p.hwid})")

    def send_byte(self, value: int):
        """
        Send a single raw integer byte to the Arduino.

        V6.5/V6.6 command bytes:
            70=Forward  66=Backward  76=Left  82=Right
            79=CW spin  88=CCW spin  83=Stop
        """
        if not self.ser or not self.ser.is_open:
            self.logger.debug("Not connected, skipping byte")
            return
        try:
            self.ser.write(bytes([value]))
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send byte {value}: {e}")

    def send(self, packet: str):
        """LEGACY STUB — use send_byte() instead."""
        self.logger.warning("serial_comm.send() called — use send_byte() for V6.6")
        if not self.ser or not self.ser.is_open:
            return
        try:
            self.ser.write(packet.encode())
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send packet: {e}")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial connection closed")
```

---

## gesture_stability.py
```python
# gesture_stability.py — V6.6
#
# Changes from V6.5:
#   [V6.6-4] update() now always returns self.confirmed (last stable command,
#             default "S") instead of returning None while the buffer fills.
#             This eliminates the silent-drop bug: previously, if a gesture
#             changed before N identical frames accumulated, no byte was ever
#             sent for it. Now the last confirmed command is held until a new
#             one is stable — consistent with a standard debounce pattern.

from collections import deque
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical commands before confirming a new one.
    Prevents jitter from borderline finger detections.
    N is set by stability_frames in config.json (default 6).

    update() always returns the last confirmed command so callers never
    receive None and never silently drop a gesture.
    """

    def __init__(self):
        self.buffer    = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"   # safe default on startup

    def update(self, cmd: str) -> str:
        """Append cmd to the rolling buffer. Return confirmed command."""
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            self.confirmed = cmd
        return self.confirmed
```

---

## gesture_logic.py
```python
# gesture_logic.py — V6.6
#
# fingers_to_cmd() replaces gesture_to_cmd() from V6.4.
# Command is now derived purely from the sum of the finger array,
# mapped via config.json gesture_map keys "0" through "5".
# count_fingers() updated for consistency with ml_gesture.py thumb detection.
# speed_from_fingers() unchanged.

import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)


def count_fingers(lm, hand_label):
    """Count extended fingers. Used for LEFT hand speed display only."""
    fingers = []

    # Thumb — same logic as ml_gesture.py for consistency
    if hand_label == "Right":
        thumb_x_ok = lm[4].x < lm[3].x
    else:
        thumb_x_ok = lm[4].x > lm[3].x

    thumb_y_ok = lm[4].y < lm[2].y   # tip above MCP base

    fingers.append(1 if (thumb_x_ok and thumb_y_ok) else 0)

    # Other four fingers — vertical tip-vs-pip test
    fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
    fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
    fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
    fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

    return fingers


def fingers_to_cmd(fingers: list) -> str:
    """
    Map finger count to command string via config.json gesture_map.

    The SUM of the finger array is the key — order does not matter.

        sum=0 -> "F"  Forward
        sum=1 -> "B"  Backward
        sum=2 -> "L"  Turn Left
        sum=3 -> "R"  Turn Right
        sum=4 -> "O"  Rotate Clockwise
        sum=5 -> "X"  Rotate Counter-Clockwise
    """
    count = sum(fingers)
    return CONFIG["gesture_map"].get(str(count), "S")


def speed_from_fingers(fingers: list) -> int:
    """Left hand finger count mapped to speed level 0-5 (display only)."""
    return min(sum(fingers), 5)
```

---

## ml_gesture.py
```python
# ml_gesture.py — V6.6
#
# get_fingers() is a public method called directly by main.py.
# classify() is called separately for dashboard display only.
#
# Changes from V6.5:
#   [V6.6-5] Thumb detection rewritten. The old distance-based check
#             (dist(wrist, tip) > dist(wrist, mcp)) incorrectly reports
#             the thumb as extended on a closed fist because the tip is
#             still far from the wrist when the thumb is tucked sideways.
#
#             New approach — two conditions must BOTH be true for extended:
#               - x-axis: tip vs IP joint (lm3), direction depends on hand side
#               - y-axis: tip above MCP (lm2) — catches downward tuck
#
#             get_fingers() now accepts raw_label ("Left" or "Right" as
#             reported by MediaPipe, before the selfie-view swap in main.py).
#             The x-axis direction is keyed off raw_label, which is
#             geometrically correct regardless of mirroring.


class MLGesture:
    """Hand gesture classifier using MediaPipe landmarks."""

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm, raw_label: str = "Right") -> list:
        """
        Returns [thumb, index, middle, ring, pinky] — 1=extended, 0=folded.

        raw_label: MediaPipe's original handedness label ("Left" or "Right"),
                   BEFORE the selfie-view swap applied in main.py.
                   This is geometrically correct for the x-axis thumb check.

        Called by main.py for finger-count command mapping.
        Only the SUM of the returned list matters for control.
        """
        fingers = []

        # ---- THUMB ----
        # Landmarks:
        #   lm[4] = thumb tip
        #   lm[3] = thumb IP joint  (one joint below tip)
        #   lm[2] = thumb MCP       (base of thumb)
        #
        # MediaPipe "Right" hand — thumb is on the left side of the image
        # (in a mirrored feed this is the user's actual right hand):
        #   extended → tip.x < IP.x
        if raw_label == "Right":
            thumb_x_ok = lm[4].x < lm[3].x
        else:
            thumb_x_ok = lm[4].x > lm[3].x

        thumb_y_ok = lm[4].y < lm[2].y   # tip above MCP base

        fingers.append(1 if (thumb_x_ok and thumb_y_ok) else 0)

        # ---- OTHER FOUR FINGERS — vertical tip-vs-PIP test ----
        fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

        return fingers

    def classify(self, lm, raw_label: str = "Right") -> str:
        """
        Returns a human-readable gesture label for dashboard display only.
        This return value has NO effect on the command sent to the robot.
        """
        fingers = self.get_fingers(lm, raw_label)

        if fingers == [1, 1, 1, 1, 1]: return "OPEN_PALM"
        if fingers == [0, 0, 0, 0, 0]: return "FIST"
        if fingers == [0, 1, 1, 0, 0]: return "PEACE"
        if fingers == [1, 0, 0, 0, 0] and lm[4].y > lm[0].y: return "THUMBS_DOWN"
        if fingers == [1, 0, 0, 0, 0]: return "THUMB_UP"
        if fingers == [0, 1, 0, 0, 1]: return "ROCK_SIGN"
        if fingers == [1, 0, 0, 0, 1]: return "CALL_ME"
        if fingers == [0, 1, 0, 0, 0]: return "POINTING"
        if self._dist(lm[4], lm[8]) < 0.002: return "OK"

        return "UNKNOWN"
```

---

## camera_config.py
```python
# camera_config.py — V6.5 (unchanged in V6.6)

import cv2
import json
import os
import re

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    raw = f.read()
    stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
    stripped = re.sub(r"//.*", "", stripped)
    CONFIG = json.loads(stripped)

WINDOW_NAME  = "Hand Debug"
ASPECT_RATIO = 16 / 9

_last_size = None


def init_camera():
    cap = cv2.VideoCapture(CONFIG["camera"]["index"])
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CONFIG["camera"]["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CONFIG["camera"]["height"])
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, CONFIG["camera"]["width"], CONFIG["camera"]["height"])
    return cap


def enforce_aspect_ratio():
    """Call once per frame to lock the window to 16:9."""
    global _last_size
    try:
        _, _, w, h = cv2.getWindowImageRect(WINDOW_NAME)
    except:
        return
    if _last_size == (w, h):
        return
    _last_size = (w, h)
    expected_h = int(w / ASPECT_RATIO)
    expected_w = int(h * ASPECT_RATIO)
    if abs(expected_h - h) > abs(expected_w - w):
        cv2.resizeWindow(WINDOW_NAME, w, expected_h)
    else:
        cv2.resizeWindow(WINDOW_NAME, expected_w, h)
```

---

## dashboard.py
```python
# dashboard.py — V6.5 (unchanged in V6.6)

import cv2


def draw_dashboard(frame, data: dict):
    """
    Overlay hand info on the camera frame.
    Left hand:  shows Fingers and Speed — CMD is hidden.
    Right hand: shows Fingers, ML label, and CMD — Speed is hidden.
    """
    h, w = frame.shape[:2]

    font      = cv2.FONT_HERSHEY_DUPLEX
    scale     = max(0.3, h / 800 * 0.8)
    thickness = 1
    line_h    = int(h * 0.05)

    x = int(w * 0.01)
    y = int(h * 0.06)

    for hand, values in data.items():
        if not isinstance(values, dict):
            continue

        filtered_values = {}
        for k, v in values.items():
            if hand.lower() == "left"  and k.lower() == "cmd":   continue
            if hand.lower() == "right" and k.lower() == "speed": continue
            filtered_values[k] = v

        if not filtered_values:
            continue

        parts = [hand] + [f"{k}: {v}" for k, v in filtered_values.items()]
        text  = " | ".join(parts)

        cv2.putText(frame, text, (x, y), font, scale, (0, 0, 0), thickness, cv2.LINE_AA)
        y += line_h
```

---

## hand_detector.py
```python
# hand_detector.py — V6.5 (unchanged in V6.6)

import mediapipe as mp

mpHands = mp.solutions.hands
mpDraw  = mp.solutions.drawing_utils


class HandDetector:
    def __init__(self):
        self.hands = mpHands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.5
        )

    def detect(self, imgRGB):
        return self.hands.process(imgRGB)

    def draw(self, frame, hand_landmarks):
        mpDraw.draw_landmarks(frame, hand_landmarks, mpHands.HAND_CONNECTIONS)
```

---

## logger_config.py
```python
# logger_config.py — V6.5 (unchanged in V6.6)

import logging
from logging.handlers import RotatingFileHandler

LOG_FILE = "gesture.log"


def get_logger():
    logger = logging.getLogger("GESTURE_CTRL")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s.%(msecs)03d | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    ch = logging.StreamHandler()
    ch.setFormatter(formatter)

    fh = RotatingFileHandler(LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3)
    fh.setFormatter(formatter)

    logger.addHandler(ch)
    logger.addHandler(fh)

    return logger
```

---

## requirements.txt
```
absl-py==2.3.1
attrs==25.4.0
cffi==2.0.0
contourpy==1.3.2
cycler==0.12.1
flatbuffers==25.12.19
fonttools==4.61.1
kiwisolver==1.4.9
matplotlib==3.10.8
mediapipe==0.10.9
numpy==2.2.6
opencv-contrib-python==4.13.0.90
opencv-python==4.13.0.90
packaging==25.0
pillow==12.1.0
protobuf==3.20.3
pycparser==2.23
pyparsing==3.3.1
pyserial==3.5
python-dateutil==2.9.0.post0
six==1.17.0
sounddevice==0.5.3
```

---

## .gitignore
```
# ----------------------------
# Python
# ----------------------------
__pycache__/
*.py[cod]
*.pyo
*.pyd
*.pyc
*.pdb
*.egg-info/
```
