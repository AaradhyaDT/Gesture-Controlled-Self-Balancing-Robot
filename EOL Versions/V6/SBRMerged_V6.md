# Gesture-Controlled Self-Balancing Robot — V6 Complete Code
This file contains every source file from the V6 directory (logs excluded).

## .gitignore
```text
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
dist/
build/

# ----------------------------
# Virtual Environment
# ----------------------------
.venv/
venv/
ENV/
env/

# ----------------------------
# IDE / Editor
# ----------------------------
.vscode/
.idea/
*.sublime-project
*.sublime-workspace

# ----------------------------
# OS / System files
# ----------------------------
Thumbs.db
.DS_Store
desktop.ini

# ----------------------------
# Logs
# ----------------------------
*.log

# ----------------------------
# Config & Secrets (optional)
# ----------------------------
config.json  # if you don't want to commit serial ports or personal settings

# ----------------------------
# Jupyter Notebooks checkpoints
# ----------------------------
.ipynb_checkpoints/

# ----------------------------
# Compiled / Temporary
# ----------------------------
*.tmp
*.temp

```

## README.md
```text
# V6 Gesture-Controlled SBR

This directory contains the updated Python application for the gestureâ€‘controlled
selfâ€‘balancing robot (version 6).

## Getting Started

1. **Install dependencies** (use virtualenv):
   ```ps1
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   *Note:* the code runs under Python 3.8+; the requirements file pins
   MediaPipe, OpenCV, and other packages used for hand detection and ML.

2. **Configure**: edit `config.json` as needed. The default map handles
   all basic motion gestures:
   ```json
   "gesture_map": {
     "FIST":        "F",
     "OPEN_PALM":   "B",
     "POINTING":    "S",
     "PEACE":       "B",
     "THUMB_UP":    "F",
     "THUMBS_DOWN": "B",
     "ROCK_SIGN":   "L",
     "CALL_ME":     "R",
     "OK":          "S",
     "UNKNOWN":     "S"
   }
   ```
   Forward/backward/left/right gestures are now supported; unmapped
   gestures default to stop.  You can also enable Bluetooth by setting
   `"bluetooth": { "enabled": true }` in the config.  The app will
   attempt to auto-detect `/dev/tty*` or `COM*` ports when run on Windows
   and fall back to the specified `serial_port` entry otherwise.

3. **Run the app** from workspace root or this folder:
   ```ps1
   python V6/main.py
   ```
   The program autoâ€‘detects the serial port (or Bluetooth adapter) and opens a
   camera window with a dashboard overlay showing detected landmarks,
   finger counts, ML classification, and the filtered command.

4. **Test gestures**:
   * Fist = forward
   * Open palm = backward
   * Rock sign = turn left
   * Callâ€‘me (thumbÂ +Â little finger) = turn right
   * No hand = emergency stop (robot balances)
   * Left hand fingers control **speed** (0â€“5)
   * Commands are stabilized via a 3â€‘frame filter to reduce jitter
     (see `gesture_stability.py`).

5. **Expand gestures** by adjusting `gesture_map` and/or the
   classifier.  The ML model lives in `ml_gesture.py` and can be retrained using
   the utilities in the earlier versions; see `train_gesture_model.py` in V5 for
   reference.  You can also remove or modify the stabilisation logic in
   `main.py` (search for the `GestureStability` usage) if you need lower
   latency.  Refer to `MergedV6.md` for full implementation details.

## Arduino Sketch

The firmware for the robot is unchanged from V6 and lives at the workspace
root as `SBR_6.ino`. It listens for singleâ€‘char commands over serial or
Bluetooth and drives the motors accordingly.  Upload this to the UNO+shield
using the Arduino IDE or `arduino-cli`.

Firmware lives at the workspace root as `SBR_6.ino`. Upload this to the
UNO+shield using the Arduino IDE or `arduino-cli`.

## Notes

- Serial packets are singleâ€‘char commands; the speed byte is intentionally
  omitted to avoid a flush bug on firmware v6.  Speed information is logged
  and shown on the dashboard but currently unused by the Arduino sketch.
- Leftâ€‘hand gestures adjust a `speed` variable which could be integrated
  in future firmware updates.
- The dashboard is invaluable for debugging ML misclassifications and
  verifying finger counts; it also displays a live FPS counter.
- For Bluetooth, the serial object will open `COMn` or `/dev/tty*` ports
  and is controlled via the `bluetooth` section of the configuration.
- See `MergedV6.md` for wiring diagrams, detailed changes, and extended notes.

### Troubleshooting

* **Camera won't open** â€“ make sure no other app (e.g. Zoom) is using it
  and that OpenCV can access the right device index; set `CAMERA_INDEX` in
  `camera_config.py` if needed.
* **Serial port not found** â€“ specify `"serial_port"` in `config.json` or
  disable Bluetooth if it's confusing the auto-detect logic.
* **ML model returns UNKNOWN frequently** â€“ retrain with more samples or
  set a lower confidence threshold in `ml_gesture.py`.

```

## SBR_6.3.ino
```c
/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code  â€“ V6.3 (merged & improved)
 *
 * This variant combines the mobileâ€‘joystick version ("robot.ino") with
 * the gestureâ€‘control V6 firmware; it also keeps all of the fixes that
 * were added in SBR_6.  The command reader accepts input from either the
 * HCâ€‘05 (SoftwareSerial) *or* the onâ€‘board USB serial, and is tolerant of
 * both singleâ€‘char packets and comma/number speed values.  Debug output
 * is sent to the USB serial port so you can watch what is received.
 *
 * The accelerometer offset is left at -6280 (as supplied by the user).
 * Other updates include I/D gain tuning from V6 and the motion_state
 * persistence logic.
 *
 * Command protocol (first character only):
 *   'F' = Forward
 *   'B' = Backward
 *   'L' = Turn Left
 *   'R' = Turn Right
 *   'S' = Stop (ramp to zero)
 */

#include <Wire.h>
#include <SoftwareSerial.h>

// -------------------------------------------------------
// HC-05 on CNC Shield V3 free pins D10(RX), D11(TX)
// -------------------------------------------------------
SoftwareSerial BT(10, 11);  // Arduino RX=10, TX=11

// -------------------------------------------------------
// MPU-6050
// -------------------------------------------------------
int gyro_address         = 0x68;
int acc_calibration_value = -6280;  // calibrated with accel_offsets.ino

// -------------------------------------------------------
// PID Gains â€“ V6 tuned values
// -------------------------------------------------------
float pid_p_gain = 16.4832;
float pid_i_gain = 0.8;      // reduced from 1.15 to reduce integral windup
float pid_d_gain = 45;       // increased from 26 for better damping

float turning_speed   = 900;   // differential speed for L/R turns
float max_target_speed = 1500;

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
char  motion_state = 'S';   // persists last valid command (default: Stop)
char  prev_state   = '\0'; // for debug prints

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

int   speed_m = 1000;     // max step rate (max 2500, keep at 1000 for safety)
float pickup  = 0.009;    // setpoint increment per loop when moving


// -------------------------------------------------------
// SETUP
// -------------------------------------------------------
void setup() {
  Serial.begin(9600);   // USB debug only â€“ not used for HC-05
  BT.begin(9600);       // HC-05 Bluetooth

  Wire.begin();
  TWBR = 12;            // 400kHz I2C

  // Timer 2 setup for stepper ISR
  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A   = 39;
  TCCR2A |= (1 << WGM21);

  // Wake MPU-6050
  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B); Wire.write(0x00);
  Wire.endTransmission();

  // Gyro full scale Â±250Â°/s
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  // Accel full scale Â±4g
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  // DLPF ~43Hz
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  // CNC Shield V3: X=D2/D5, Y=D3/D6, ENABLE=D8
  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);  // Enable stepper drivers (active LOW)

  // Gyro calibration â€“ 500 samples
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
  Serial.println("SBR V6.3 Ready");
}


// -------------------------------------------------------
// MAIN LOOP â€“ runs every 4ms (250Hz)
// -------------------------------------------------------
void loop() {

  // -------------------------------------------------------
  // Read input from either BT or USB serial
  // -------------------------------------------------------
  if (BT.available() || Serial.available()) {
    String buf = "";
    // drain software serial first if present
    while (BT.available()) {
      char c = BT.read();
      if (c == '\n' || c == '\r') break;
      buf += c;
      if (buf.length() > 16) break;
    }
    // if nothing came from BT, check USB serial (joystick app might use this)
    if (buf.length() == 0 && Serial.available()) {
      char c = Serial.read();
      // consume rest of line so we don't get stuck
      while (Serial.available() && Serial.peek() != '\n' && Serial.peek() != '\r')
        Serial.read();
      buf += c;
    }

    if (buf.length() > 0) {
      char incoming = buf.charAt(0);
      if (incoming == 'F' || incoming == 'B' || incoming == 'L' ||
          incoming == 'R' || incoming == 'S') {
        motion_state = incoming;
      }
      // optional debug echo
      if (motion_state != prev_state) {
        Serial.print("cmd=");
        Serial.println(motion_state);
        prev_state = motion_state;
      }
    }
  }

  // -------------------------------------------------------
  // ANGLE CALCULATION
  // -------------------------------------------------------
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

  // Complementary filter â€“ 99.96% gyro, 0.04% accel
  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // -------------------------------------------------------
  // PID CALCULATION
  // -------------------------------------------------------
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;

  // Output-based error correction for large deviations
  if (pid_output > 10 || pid_output < -10) {
    pid_error_temp += pid_output * 0.015;
  }

  pid_i_mem += pid_i_gain * pid_error_temp;
  pid_i_mem  = constrain(pid_i_mem, -speed_m, speed_m);

  pid_output = pid_p_gain * pid_error_temp
             + pid_i_mem
             + pid_d_gain * (pid_error_temp - pid_last_d_error);
  pid_output = constrain(pid_output, -speed_m, speed_m);

  pid_last_d_error = pid_error_temp;

  // Dead zone â€“ ignore tiny outputs
  if (pid_output > -5 && pid_output < 5) pid_output = 0;

  // Fall detection / safety reset
  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // -------------------------------------------------------
  // MOTION COMMANDS â€“ uses persistent motion_state
  // -------------------------------------------------------

  if (motion_state == 'L') {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }
  if (motion_state == 'R') {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }
  if (motion_state == 'F') {
    if (pid_setpoint > -2.5)             pid_setpoint -= pickup;
    if (pid_output > max_target_speed * -1) pid_setpoint -= pickup;
  }
  if (motion_state == 'B') {
    if (pid_setpoint < 2.5)          pid_setpoint += pickup;
    if (pid_output < max_target_speed) pid_setpoint += pickup;
  }
  if (motion_state == 'S') {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // -------------------------------------------------------
  // [FIX 4] Self-balance trim â€“ fabs() fix
  // -------------------------------------------------------
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // -------------------------------------------------------
  // MOTOR OUTPUT MAPPING â€“ nonlinear (asymptotic) step rate
  // -------------------------------------------------------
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

  // Hold until next 4ms tick
  while (loop_timer > micros());
  loop_timer += 4000;
}


// -------------------------------------------------------
// TIMER2 ISR â€“ Stepper pulse generation (~31.25kHz)
// -------------------------------------------------------
ISR(TIMER2_COMPA_vect) {
  // left motor (Y axis: STEP=D3, DIR=D6)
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

  // right motor (X axis: STEP=D2, DIR=D5)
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

## SBR_6.ino
```c
/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code  V6 Fixed
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Fixes from SBR_5 / SBR_6:
 *   [1] SoftwareSerial for HC-05 on D10/D11 (CNC Shield V3 safe pins)
 *   [2] Serial buffer flush  prevents stale command queuing in 4ms loop
 *   [3] motion_state persistence  command holds until next valid command arrives
 *   [4] fabs() fix on pid_setpoint float comparison (was == 0, dangerous)
 *   [5] SBR_6 PID gains applied (I=0.8, D=45)
 *   [6] Turning L/R re-enabled
 *   [7] Stop 'S' ramp re-enabled
 *   [8] self_balance_pid_setpoint only adjusts when truly stopped
 *
 * Command protocol (single char + newline from Python):
 *   'F' = Forward
 *   'B' = Backward
 *   'L' = Turn Left
 *   'R' = Turn Right
 *   'S' = Stop (ramp to zero)
 */

#include <Wire.h>
#include <SoftwareSerial.h>

// -------------------------------------------------------
// HC-05 on CNC Shield V3 free pins D10(RX), D11(TX)
// -------------------------------------------------------
SoftwareSerial BT(10, 11);  // Arduino RX=10, TX=11

// -------------------------------------------------------
// MPU-6050
// -------------------------------------------------------
int gyro_address         = 0x68;
int acc_calibration_value = -6280;  // Calibrate this for your specific MPU-6050

// -------------------------------------------------------
// PID Gains  V6 tuned values
// Increase D if oscillations grow. Decrease I if robot drifts/winds up.
// -------------------------------------------------------
float pid_p_gain = 16.4832;
float pid_i_gain = 0.8;      // reduced from 1.15 to reduce integral windup
float pid_d_gain = 45;       // increased from 26 for better damping

float turning_speed   = 900;   // differential speed for L/R turns
float max_target_speed = 1500;

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  motion_state = 'S';   // persists last valid command (default: Stop)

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

int   speed_m = 1000;     // max step rate (max 2500, keep at 1000 for safety)
float pickup  = 0.009;    // setpoint increment per loop when moving


// -------------------------------------------------------
// SETUP
// -------------------------------------------------------
void setup() {
  Serial.begin(9600);   // USB debug only  not used for HC-05
  BT.begin(9600);       // HC-05 Bluetooth

  Wire.begin();
  TWBR = 12;            // 400kHz I2C

  // Timer 2 setup for stepper ISR
  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A   = 39;
  TCCR2A |= (1 << WGM21);

  // Wake MPU-6050
  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B); Wire.write(0x00);
  Wire.endTransmission();

  // Gyro full scale 70/s
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  // Accel full scale g
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  // DLPF ~43Hz
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  // CNC Shield V3: X=D2/D5, Y=D3/D6, ENABLE=D8
  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);  // Enable stepper drivers (active LOW)

  // Gyro calibration  500 samples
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
  Serial.println("SBR V6 Ready");
}


// -------------------------------------------------------
// MAIN LOOP  runs every 4ms (250Hz)
// -------------------------------------------------------
void loop() {

  // -------------------------------------------------------
  // [FIX 1+2] Read BT serial â€“ read a whole line and use first char
  // -------------------------------------------------------
  // previous code tried to flush everything but the last byte, which
  // broke when Python started sending "F,3\n" (the comma and digit
  // ended up being flushed and the newline was read, so no command
  // ever made it through).  we now read until a newline and simply
  // look at the first character, which preserves backwards
  // compatibility with the old singleâ€‘char protocol.
  if (BT.available()) {
    String line = BT.readStringUntil('\n');
    if (line.length() > 0) {
      char incoming = line.charAt(0);
      if (incoming == 'F' || incoming == 'B' ||
          incoming == 'L' || incoming == 'R' ||
          incoming == 'S') {
        motion_state = incoming;
      }
    }
  }

  // -------------------------------------------------------
  // ANGLE CALCULATION
  // -------------------------------------------------------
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

  // Complementary filter  99.96% gyro, 0.04% accel
  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // -------------------------------------------------------
  // PID CALCULATION
  // -------------------------------------------------------
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;

  // Output-based error correction for large deviations
  if (pid_output > 10 || pid_output < -10) {
    pid_error_temp += pid_output * 0.015;
  }

  pid_i_mem += pid_i_gain * pid_error_temp;
  pid_i_mem  = constrain(pid_i_mem, -speed_m, speed_m);

  pid_output = pid_p_gain * pid_error_temp
             + pid_i_mem
             + pid_d_gain * (pid_error_temp - pid_last_d_error);
  pid_output = constrain(pid_output, -speed_m, speed_m);

  pid_last_d_error = pid_error_temp;

  // Dead zone  ignore tiny outputs
  if (pid_output > -5 && pid_output < 5) pid_output = 0;

  // Fall detection / safety reset
  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // -------------------------------------------------------
  // MOTION COMMANDS  uses persistent motion_state
  // -------------------------------------------------------

  // TURN LEFT
  if (motion_state == 'L') {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT
  if (motion_state == 'R') {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // FORWARD  ramp pid_setpoint negative (lean forward)
  if (motion_state == 'F') {
    if (pid_setpoint > -2.5)             pid_setpoint -= pickup;
    if (pid_output > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD  ramp pid_setpoint positive (lean back)
  if (motion_state == 'B') {
    if (pid_setpoint < 2.5)          pid_setpoint += pickup;
    if (pid_output < max_target_speed) pid_setpoint += pickup;
  }

  // STOP  ramp setpoint back to zero
  if (motion_state == 'S') {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // -------------------------------------------------------
  // [FIX 4] Self-balance trim  fabs() fix (was == 0, broken on floats)
  // Slowly adjusts balance point to correct for physical lean offset
  // -------------------------------------------------------
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // -------------------------------------------------------
  // MOTOR OUTPUT MAPPING  nonlinear (asymptotic) step rate
  // -------------------------------------------------------
  if (pid_output_left > 0)
    pid_output_left  = speed_m - (1.0 / (pid_output_left  + 9)) * 5500;
  else if (pid_output_left < 0)
    pid_output_left  = -speed_m - (1.0 / (pid_output_left - 9)) * 5500;

  if (pid_output_right > 0)
    pid_output_right = speed_m - (1.0 / (pid_output_right + 9)) * 5500;
  else if (pid_output_right < 0)
    pid_output_right = -speed_m - (1.0 / (pid_output_right - 9)) * 5500;

  // Convert to step pulse intervals
  if      (pid_output_left > 0)  left_motor = speed_m - pid_output_left;
  else if (pid_output_left < 0)  left_motor = -speed_m - pid_output_left;
  else                           left_motor = 0;

  if      (pid_output_right > 0)  right_motor = speed_m - pid_output_right;
  else if (pid_output_right < 0)  right_motor = -speed_m - pid_output_right;
  else                            right_motor = 0;

  throttle_left_motor  = left_motor;
  throttle_right_motor = right_motor;

  // Hold until next 4ms tick
  while (loop_timer > micros());
  loop_timer += 4000;
}


// -------------------------------------------------------
// TIMER2 ISR  Stepper pulse generation (~31.25kHz)
// CNC Shield V3 pin mapping:
//   Left motor  = Y axis: STEP=D3 (PORTD bit3), DIR=D6 (PORTD bit6)
//   Right motor = X axis: STEP=D2 (PORTD bit2), DIR=D5 (PORTD bit5)
// -------------------------------------------------------
ISR(TIMER2_COMPA_vect) {

  // --- LEFT MOTOR (Y axis: STEP=D3, DIR=D6) ---
  throttle_counter_left_motor++;
  if (throttle_counter_left_motor > throttle_left_motor_memory) {
    throttle_counter_left_motor = 0;
    throttle_left_motor_memory  = throttle_left_motor;
    if (throttle_left_motor_memory < 0) {
      PORTD &= 0b10111111;          // D6 LOW = reverse direction
      throttle_left_motor_memory *= -1;
    } else {
      PORTD |= 0b01000000;          // D6 HIGH = forward direction
    }
  } else if (throttle_counter_left_motor == 1) {
    PORTD |= 0b00001000;            // D3 HIGH = step pulse start
  } else if (throttle_counter_left_motor == 2) {
    PORTD &= 0b11110111;            // D3 LOW  = step pulse end
  }

  // --- RIGHT MOTOR (X axis: STEP=D2, DIR=D5) ---
  throttle_counter_right_motor++;
  if (throttle_counter_right_motor > throttle_right_motor_memory) {
    throttle_counter_right_motor = 0;
    throttle_right_motor_memory  = throttle_right_motor;
    if (throttle_right_motor_memory < 0) {
      PORTD |= 0b00100000;          // D5 HIGH = reverse direction
      throttle_right_motor_memory *= -1;
    } else {
      PORTD &= 0b11011111;          // D5 LOW  = forward direction
    }
  } else if (throttle_counter_right_motor == 1) {
    PORTD |= 0b00000100;            // D2 HIGH = step pulse start
  } else if (throttle_counter_right_motor == 2) {
    PORTD &= 0b11111011;            // D2 LOW  = step pulse end
  }
}

```

## accel_offsets.ino
```c
///////////////////////////////////////////////////////////////////////////////////////
//Terms of use
///////////////////////////////////////////////////////////////////////////////////////
//THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
//IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
//FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
//AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
//LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
//OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
//THE SOFTWARE.
///////////////////////////////////////////////////////////////////////////////////////
#include <Wire.h>

byte error, MPU_6050_found, nunchuck_found, lowByte, highByte;
int address;
int nDevices;

void setup()
{
  Wire.begin();
  TWBR = 12;
  Serial.begin(9600);
}

void loop()
{
  Serial.println("Scanning I2C bus...");

  nDevices = 0;
  for(address = 1; address < 127; address++ )
  {
    Wire.beginTransmission(address);
    error = Wire.endTransmission();

    if (error == 0)
    {
      Serial.print("I2C device found at address 0x");
      if (address<16)Serial.print("0");
      Serial.println(address,HEX);
      nDevices++;
      if(address == 0x68 || address == 0x69){
        Serial.println("This could be a MPU-6050");
        Wire.beginTransmission(address);
        Wire.write(0x75);
        Wire.endTransmission();
        Serial.println("Send Who am I request...");
        Wire.requestFrom(address, 1);
        while(Wire.available() < 1);
        lowByte = Wire.read();
        if(lowByte == 0x68){
          Serial.print("Who Am I responce is ok: 0x");
          Serial.println(lowByte, HEX);
        }
        else{
          Serial.print("Wrong Who Am I responce: 0x");
          if (lowByte<16)Serial.print("0");
          Serial.println(lowByte, HEX);
        }
        if(lowByte == 0x68 && address == 0x68){
          MPU_6050_found = 1;
          Serial.println("Starting Gyro....");
          set_gyro_registers();
        }
      }
      if(address == 0x52){
        Serial.println("This could be a Nunchuck");
        Serial.println("Trying to initialise the device...");
        Wire.beginTransmission(0x52);
        Wire.write(0xF0);
        Wire.write(0x55);
        Wire.endTransmission();
        delay(20);
        Wire.beginTransmission(0x52);
        Wire.write(0xFB);
        Wire.write(0x00);
        Wire.endTransmission();
        delay(20);
        Serial.println("Sending joystick data request...");
        Wire.beginTransmission(0x52);
        Wire.write(0x00);
        Wire.endTransmission();
        Wire.requestFrom(0x52,1);
        while(Wire.available() < 1);
        lowByte = Wire.read();
        if(lowByte > 100 && lowByte < 160){
          Serial.print("Data response normal: ");
          Serial.println(lowByte);
          nunchuck_found = 1;
        }
        else{
          Serial.print("Data response is not normal: ");
          Serial.println(lowByte);
        }
      }
    }
    else if (error==4)
    {
      Serial.print("Unknown error at address 0x");
      if (address<16)
        Serial.print("0");
      Serial.println(address,HEX);
    }    
  }
  if (nDevices == 0)
    Serial.println("No I2C devices found\n");
  else
    Serial.println("done\n");
  if(MPU_6050_found){
    Serial.print("Balance value: ");
    Wire.beginTransmission(0x68);
    Wire.write(0x3F);
    Wire.endTransmission();
    Wire.requestFrom(0x68,2);
    Serial.println((Wire.read()<<8|Wire.read())*-1);
    delay(20);
    Serial.println("Printing raw gyro values");
    for(address = 0; address < 20; address++ ){
      Wire.beginTransmission(0x68);
      Wire.write(0x43);
      Wire.endTransmission();
      Wire.requestFrom(0x68,6);
      while(Wire.available() < 6);
      Serial.print("Gyro X = "); 
      Serial.print(Wire.read()<<8|Wire.read());
      Serial.print(" Gyro Y = "); 
      Serial.print(Wire.read()<<8|Wire.read());
      Serial.print(" Gyro Z = "); 
      Serial.println(Wire.read()<<8|Wire.read());
    }
    Serial.println("");
  }
  else Serial.println("No MPU-6050 device found at address 0x68");

  if(nunchuck_found){
    Serial.println("Printing raw Nunchuck values");
    for(address = 0; address < 20; address++ ){ 
      Wire.beginTransmission(0x52);
      Wire.write(0x00);
      Wire.endTransmission();
      Wire.requestFrom(0x52,2);
      while(Wire.available() < 2);
      Serial.print("Joystick X = "); 
      Serial.print(Wire.read());
      Serial.print(" Joystick y = ");
      Serial.println(Wire.read());
      delay(100);
    }
  }
  else Serial.println("No Nunchuck device found at address 0x52");
  while(1);
}

void set_gyro_registers(){
  //Setup the MPU-6050
  Wire.beginTransmission(0x68);                                     //Start communication with the address found during search.
  Wire.write(0x6B);                                                         //We want to write to the PWR_MGMT_1 register (6B hex)
  Wire.write(0x00);                                                         //Set the register bits as 00000000 to activate the gyro
  Wire.endTransmission();                                                   //End the transmission with the gyro.
  
  Wire.beginTransmission(0x68);                                     //Start communication with the address found during search.
  Wire.write(0x1B);                                                         //We want to write to the GYRO_CONFIG register (1B hex)
  Wire.write(0x00);                                                         //Set the register bits as 00000000 (250dps full scale)
  Wire.endTransmission();                                                   //End the transmission with the gyro

  Wire.beginTransmission(0x68);                                     //Start communication with the address found during search.
  Wire.write(0x1C);                                                         //We want to write to the ACCEL_CONFIG register (1A hex)
  Wire.write(0x08);                                                         //Set the register bits as 00001000 (+/- 4g full scale range)
  Wire.endTransmission();                                                   //End the transmission with the gyro

  Wire.beginTransmission(0x68);                                     //Start communication with the address found during search
  Wire.write(0x1A);                                                         //We want to write to the CONFIG register (1A hex)
  Wire.write(0x03);                                                         //Set the register bits as 00000011 (Set Digital Low Pass Filter to ~43Hz)
  Wire.endTransmission();                                                   //End the transmission with the gyro 
}

```

## camera_config.py
```python
import cv2
import json
import os

# load configuration relative to this module's directory so the script
# can be executed from the workspace root (the prior version failed if
# cwd != V6)
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
# load config with support for C-style comments (/* ... */ and //)
with open(CONFIG_PATH) as f:
    raw = f.read()
    # remove multi-line comments
    import re
    stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
    # remove single-line comments
    stripped = re.sub(r"//.*", "", stripped)
    CONFIG = json.loads(stripped)

WINDOW_NAME = "Hand Debug"
ASPECT_RATIO = 16 / 9

_last_size = None

def init_camera():
    cap = cv2.VideoCapture(CONFIG["camera"]["index"])

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CONFIG["camera"]["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CONFIG["camera"]["height"])

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    # Initial window size (16:9)
    cv2.resizeWindow(
        WINDOW_NAME,
        CONFIG["camera"]["width"],
        CONFIG["camera"]["height"]
    )

    return cap


def enforce_aspect_ratio():
    """
    Call this ONCE per frame from main loop
    """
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

    # Decide which dimension user changed
    if abs(expected_h - h) > abs(expected_w - w):
        cv2.resizeWindow(WINDOW_NAME, w, expected_h)
    else:
        cv2.resizeWindow(WINDOW_NAME, expected_w, h)


```

## config.json
```json
{
  "serial": {
    "baud": 9600,
    "port": null          /* e.g. "COM4" for outgoing HCâ€‘05 */
  },

  "bluetooth": {
    "enabled": true,
    "baud": 9600,
    "name": "HC-05",
    "port": "COM4"     /* add your outgoing Bluetooth COM port here */
  },

  "camera": {
    "index": 0,
    "width": 640,
    "height": 360,
    "fps": 60
  },

  "gesture_map": {
    "FIST":        "F",
    "OPEN_PALM":   "B",
    "POINTING":    "S",
    "PEACE":       "B",
    "THUMB_UP":    "F",
    "THUMBS_DOWN": "B",
    "ROCK_SIGN":   "L",
    "CALL_ME":     "R",
    "OK":          "S",
    "UNKNOWN":     "S"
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

## dashboard.py
```python
import cv2

def draw_dashboard(frame, data: dict):
    """
    Draw dashboard with selective info:
    - Left hand: show all keys, but only 'speed' is mandatory; ignore 'CMD'
    - Right hand: show all keys, but only 'CMD' is mandatory; ignore 'speed'
    """
    h, w = frame.shape[:2]

    font = cv2.FONT_HERSHEY_DUPLEX
    scale = max(0.3, h / 800 * 0.8)
    thickness = 1
    line_h = int(h * 0.05)

    x = int(w * 0.01)
    y = int(h * 0.06)

    for hand, values in data.items():
        if not isinstance(values, dict):
            continue

        filtered_values = {}
        for k, v in values.items():
            if hand.lower() == "left" and k.lower() == "cmd":
                continue  # skip CMD for left hand
            if hand.lower() == "right" and k.lower() == "speed":
                continue  # skip speed for right hand
            filtered_values[k] = v

        if not filtered_values:
            continue

        # Build text
        parts = [hand]
        for k, v in filtered_values.items():
            parts.append(f"{k}: {v}")
        text = " | ".join(parts)

        # Draw text
        cv2.putText(
            frame,
            text,
            (x, y),
            font,
            scale,
            (0, 0, 0),
            thickness,
            cv2.LINE_AA
        )

        y += line_h

```

## gesture_logic.py
```python
import json

with open("config.json") as f:
    CONFIG = json.load(f)


def count_fingers(lm, hand_label):
    """Count extended fingers. Used for LEFT hand speed only."""
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb: side-aware
    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers


def gesture_to_cmd(ml_gesture_label: str) -> str:
    """
    Map ML gesture label 10 single char command.
    Uses config.json gesture_map.
    Falls back to 'S' (stop) for unknown gestures.
    """
    return CONFIG["gesture_map"].get(ml_gesture_label, "S")


def speed_from_fingers(fingers: list) -> int:
    """
    Left hand finger count 10 speed level 0	6.
    0 fingers = speed 0, 5 fingers = speed 5.
    """
    return min(sum(fingers), 5)

```

## gesture_stability.py
```python
from collections import deque
import json

with open("config.json") as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical gestures before confirming.
    Prevents flicker from noisy gesture detection.
    """

    def __init__(self):
        self.buffer = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"  # last stable command

    def update(self, cmd: str) -> str:
        """
        Update buffer. Returns confirmed cmd if stable, else last confirmed.
        """
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            self.confirmed = cmd
        return self.confirmed

```

## hand_detector.py
```python
import mediapipe as mp

mpHands = mp.solutions.hands
mpDraw = mp.solutions.drawing_utils

class HandDetector:
    def __init__(self):
        self.hands = mpHands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.5
        )

    def detect(self, imgRGB):
        return self.hands.process(imgRGB)

    def draw(self, frame, hand_landmarks):
        mpDraw.draw_landmarks(
            frame,
            hand_landmarks,
            mpHands.HAND_CONNECTIONS
        )

```

## logger_config.py
```python
import logging
from logging.handlers import RotatingFileHandler

LOG_FILE = "gesture.log"

def get_logger():
    logger = logging.getLogger("GESTURE_CTRL")
    logger.setLevel(logging.INFO)

    # Prevent duplicate handlers
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s.%(msecs)03d | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    # Console Handler
    ch = logging.StreamHandler()
    ch.setFormatter(formatter)

    # File Handler (auto-rotating, safe)
    fh = RotatingFileHandler(
        LOG_FILE,
        maxBytes=2 * 1024 * 1024,   # 2MB
        backupCount=3
    )
    fh.setFormatter(formatter)

    logger.addHandler(ch)
    logger.addHandler(fh)

    return logger

```

## main.py
```python
import cv2
import json
import warnings
import os

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm import SerialComm
from hand_detector import HandDetector
from gesture_logic import count_fingers, gesture_to_cmd, speed_from_fingers
from gesture_stability import GestureStability
from ml_gesture import MLGesture
from dashboard import draw_dashboard
from logger_config import get_logger

logger = get_logger()

# ----------------------------
# Load configuration
# ----------------------------
# prefer the config file located beside this module; the script is
# ordinarily invoked from the repository root, which has its own
# (different) config.json and was the source of the COM7 confusion.
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
config = {}

if os.path.exists(CONFIG_FILE):
    try:
        # allow ``/* ... */`` and ``//`` comments; strip them before parsing
        raw = open(CONFIG_FILE, "r").read()
        # remove multi-line comments
        import re
        stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
        # remove single-line comments
        stripped = re.sub(r"//.*", "", stripped)
        config = json.loads(stripped)
        logger.info(f"Loaded configuration from {CONFIG_FILE}")
    except Exception as e:
        logger.warning(f"Failed to load {CONFIG_FILE}: {e}")
        config = {}
else:
    logger.warning(f"{CONFIG_FILE} not found. Using defaults.")

# ----------------------------
# Initialize Serial / Bluetooth
# ----------------------------
use_bt = config.get("bluetooth", {}).get("enabled", False)
serial_comm = SerialComm(logger, use_bluetooth=use_bt)
serial_comm.connect(config)

# ----------------------------
# Initialize Camera
# ----------------------------
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed")
    exit(1)

# ----------------------------
# Initialize Hand Detection & Logic
# ----------------------------
detector = HandDetector()
stability = GestureStability()
ml = MLGesture()

prev_packet = ""
speed = 0

logger.info("System started")

# ----------------------------
# Main Loop
# ----------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd = None

    if result.multi_hand_landmarks:
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            # MediaPipe handedness
            raw_label = result.multi_handedness[i].classification[0].label

            # Flip for user perspective
            user_label = "Right" if raw_label == "Left" else "Left"

            # ----------------------------
            # Finger-based logic (existing)
            # ----------------------------
            fingers = count_fingers(hand.landmark, raw_label)

            # ----------------------------
            # ML Gesture recognition (NEW, robust)
            # ----------------------------
            ml_gesture = ml.classify(hand.landmark)

            # ----------------------------
            # Role separation
            # ----------------------------
            if user_label == "Right":
                # right hand drives commands; mapping comes from gesture_map
                cmd = gesture_to_cmd(ml_gesture)
                # fallback: if ML classifier misses but all five fingers are
                # visible, consider it a backward gesture (preserves old
                # behaviour for open-palm misclassification).
                if sum(fingers) == 5 and cmd == "S":
                    cmd = "B"
                # no longer restrict to F/B â€“ left/right turns and other
                # gestures are now supported via the configuration map.
                stable_cmd = stability.update(cmd)
                if stable_cmd:
                    gesture_cmd = stable_cmd
            else:
                speed = speed_from_fingers(fingers)

            # ----------------------------
            # Dashboard data
            # ----------------------------
            hand_data[user_label] = {
                "Fingers": fingers,
                "ML Gesture": ml_gesture,
                # show final filtered command, not raw mapping
                "CMD": cmd if user_label == "Right" else "-",
                "Speed": speed if user_label == "Left" else "-"
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        # ----------------------------
        # Send serial packet (only if changed)
        # ----------------------------
        # firmware v6 only looks at the first character, so send
        # ``<cmd>\n``.  dropping the speed byte avoids the flush bug
        # where the Arduino would end up reading the trailing newline
        # instead of the command.
        if gesture_cmd:
            packet = gesture_cmd  # single char, no speed

            if packet != prev_packet:
                serial_comm.send(packet + "\n")
                logger.info(f"Command sent: {packet}")
                prev_packet = packet
    else:
        # no hand visible -> enforce stop so robot balances
        gesture_cmd = "S"
        speed = 0
        if prev_packet != "S":
            serial_comm.send("S\n")
            logger.info("Command sent: S (no hand)")
            prev_packet = "S"

    # ----------------------------
    # UI
    # ----------------------------
    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

# ----------------------------
# Cleanup
# ----------------------------
cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")
```

## ml_gesture.py
```python
import math

class MLGesture:
    """Robust gesture classifier for BOTH hands using MediaPipe landmarks"""

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm):
        """
        Returns [thumb, index, middle, ring, pinky]
        1 = extended, 0 = folded
        """

        fingers = []

        wrist = lm[0]

        # ---- THUMB (distance-based, works for both hands) ----
        thumb_tip = lm[4]
        thumb_mcp = lm[2]

        thumb_extended = self._dist(wrist, thumb_tip) > self._dist(wrist, thumb_mcp)
        fingers.append(1 if thumb_extended else 0)

        # ---- OTHER FINGERS (vertical test) ----
        fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

        return fingers

    def classify(self, lm):
        fingers = self.get_fingers(lm)

        # ---- FAST PATTERN MATCHING ----
        if fingers == [1, 1, 1, 1, 1]:
            return "OPEN_PALM"

        if fingers == [0, 0, 0, 0, 0]:
            return "FIST"

        if fingers == [0, 1, 1, 0, 0]:
            return "PEACE"
        
        # THUMBS DOWN
        if fingers == [1, 0, 0, 0, 0] and lm[4].y > lm[0].y:
            return "THUMBS_DOWN"

        if fingers == [1, 0, 0, 0, 0]:
            return "THUMB_UP"

        if fingers == [0, 1, 0, 0, 1]:
            return "ROCK_SIGN"

        if fingers == [1, 0, 0, 0, 1]:
            return "CALL_ME"

        if fingers == [0, 1, 0, 0, 0]:
            return "POINTING"

        # ---- OK gesture (thumb touching index) ----
        if self._dist(lm[4], lm[8]) < 0.002:
            return "OK"

        return "UNKNOWN"

```

## requirements.txt
```text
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

## robot.ino
```c
#include <Wire.h>

int gyro_address = 0x68;
int acc_calibration_value = -6280;                            //Enter the accelerometer calibration value

//Various settings
float pid_p_gain = 16.4832;
float pid_i_gain = 1.15;
float pid_d_gain = 26;
float turning_speed = 900;                                    //Turning speed (900)
float max_target_speed = 1500;                                //Max target speed (1500)

byte start, received_byte, low_bat;

int left_motor, throttle_left_motor, throttle_counter_left_motor, throttle_left_motor_memory;
int right_motor, throttle_right_motor, throttle_counter_right_motor, throttle_right_motor_memory;
int battery_voltage;
int receive_counter;
int gyro_pitch_data_raw, gyro_yaw_data_raw, accelerometer_data_raw;

long gyro_yaw_calibration_value, gyro_pitch_calibration_value;

unsigned long loop_timer;

float angle_gyro, angle_acc, angle, self_balance_pid_setpoint;
float pid_error_temp, pid_i_mem, pid_setpoint, gyro_input, pid_output, pid_last_d_error;
float pid_output_left, pid_output_right;
int speed_m = 1000; //max 2500
float pickup = 0.009; 

void setup() {
  Serial.begin(9600);
  Wire.begin();
  TWBR = 12;

  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A = 39;
  TCCR2A |= (1 << WGM21);

  //By default the MPU-6050 sleeps. So we have to wake it up.
  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B);
  Wire.write(0x00);
  Wire.endTransmission();
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B);
  Wire.write(0x00);
  Wire.endTransmission();

  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C);
  Wire.write(0x08);
  Wire.endTransmission();
  //Set some filtering to improve the raw data.
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A);
  Wire.write(0x03);
  Wire.endTransmission();
  // internally CNC shiled pins are connected to 2,3,5,6 for step and dir
  pinMode(2, OUTPUT);                                                       //Configure digital poort 2 as output
  pinMode(3, OUTPUT);                                                       //Configure digital poort 3 as output
  pinMode(5, OUTPUT);                                                       //Configure digital poort 5 as output
  pinMode(6, OUTPUT);                                                       //Configure digital poort 6 as output

  for (receive_counter = 0; receive_counter < 500; receive_counter++) {     //Create 500 loops
    if (receive_counter % 15 == 0)digitalWrite(13, !digitalRead(13));       //Change the state of the LED every 15 loops to make the LED blink fast
    Wire.beginTransmission(gyro_address);                                   //Start communication with the gyro
    Wire.write(0x43);                                                       //Start reading the Who_am_I register 75h
    Wire.endTransmission();                                                 //End the transmission
    Wire.requestFrom(gyro_address, 4);                                      //Request 2 bytes from the gyro
    gyro_yaw_calibration_value += Wire.read() << 8 | Wire.read();           //Combine the two bytes to make one integer
    gyro_pitch_calibration_value += Wire.read() << 8 | Wire.read();         //Combine the two bytes to make one integer
    delayMicroseconds(3700);                                                //Wait for 3700 microseconds to simulate the main program loop time
  }
  gyro_pitch_calibration_value /= 500;                                      //Divide the total value by 500 to get the avarage gyro offset
  gyro_yaw_calibration_value /= 500;                                        //Divide the total value by 500 to get the avarage gyro offset

  loop_timer = micros() + 4000;                                             //Set the loop_timer variable at the next end loop time

}

///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
//Main program loop
///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
void loop() {
  if (Serial.available()) {                                                 //If there is serial data available
    received_byte = Serial.read();                                                //Reset the receive_counter variable
  }

  ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
  //Angle calculations
  ///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////
  Wire.beginTransmission(gyro_address);                                     //Start communication with the gyro
  Wire.write(0x3F);                                                         //Start reading at register 3F
  Wire.endTransmission();                                                   //End the transmission
  Wire.requestFrom(gyro_address, 2);                                        //Request 2 bytes from the gyro
  accelerometer_data_raw = Wire.read() << 8 | Wire.read();                  //Combine the two bytes to make one integer
  accelerometer_data_raw += acc_calibration_value;                          //Add the accelerometer calibration value
  if (accelerometer_data_raw > 8200) {
    accelerometer_data_raw = 8200;          //Prevent division by zero by limiting the acc data to +/-8200;
  }
  if (accelerometer_data_raw < -8200) {
    accelerometer_data_raw = -8200;        //Prevent division by zero by limiting the acc data to +/-8200;
  }

  angle_acc = asin((float)accelerometer_data_raw / 8200.0) * 57.296;        //Calculate the current angle according to the accelerometer

  if (start == 0 && angle_acc > -0.5 && angle_acc < 0.5) {                  //If the accelerometer angle is almost 0
    angle_gyro = angle_acc;                                                 //Load the accelerometer angle in the angle_gyro variable
    start = 1;                                                              //Set the start variable to start the PID controller
  }

  Wire.beginTransmission(gyro_address);                                     //Start communication with the gyro
  Wire.write(0x43);                                                         //Start reading at register 43
  Wire.endTransmission();                                                   //End the transmission
  Wire.requestFrom(gyro_address, 4);                                        //Request 4 bytes from the gyro
  gyro_yaw_data_raw = Wire.read() << 8 | Wire.read();                       //Combine the two bytes to make one integer
  gyro_pitch_data_raw = Wire.read() << 8 | Wire.read();                     //Combine the two bytes to make one integer

  gyro_pitch_data_raw -= gyro_pitch_calibration_value;                      //Add the gyro calibration value
  angle_gyro += gyro_pitch_data_raw * 0.000031;                             //Calculate the traveled during this loop angle and add this to the angle_gyro variable

  gyro_yaw_data_raw -= gyro_yaw_calibration_value;                          //Add the gyro calibration value
  //  angle_gyro -= gyro_yaw_data_raw * 0.0000003;                          //Compensate the gyro offset when the robot is rotating

  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;                    //Correct the drift of the gyro angle with the accelerometer angle
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;
  if (pid_output > 10 || pid_output < -10) {
    pid_error_temp += pid_output * 0.015 ;
  }

  pid_i_mem += pid_i_gain * pid_error_temp;
  if (pid_i_mem > speed_m) {
    pid_i_mem = speed_m;
  }
  else if (pid_i_mem < -speed_m) {
    pid_i_mem = -speed_m;
  }
  //Calculate the PID output value
  pid_output = pid_p_gain * pid_error_temp + pid_i_mem + pid_d_gain * (pid_error_temp - pid_last_d_error);
  if (pid_output > speed_m) {
    pid_output = speed_m;
  }
  else if (pid_output < -speed_m) {
    pid_output = -speed_m;
  }

  pid_last_d_error = pid_error_temp;

  if (pid_output < 5 && pid_output > -5) {
    pid_output = 0;
  }

  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem = 0;
    start = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left = pid_output;
  pid_output_right = pid_output;

  if (received_byte == 82) {
    pid_output_left += turning_speed;
    pid_output_right -= turning_speed;
  }
  if (received_byte == 76) {
    pid_output_left -= turning_speed;
    pid_output_right += turning_speed;
  }

  if (received_byte == 70) {
    if (pid_setpoint > -2.5) {
      pid_setpoint -= pickup;
    }
    if (pid_output > max_target_speed * -1) {
      pid_setpoint -= pickup;
    }
  }
  if (received_byte == 66) {
    if (pid_setpoint < 2.5) {
      pid_setpoint += pickup;
    }
    if (pid_output < max_target_speed) {
      pid_setpoint += pickup;
    }
  }

  if (received_byte == 83) {
    if (pid_setpoint > 0.5) {
      pid_setpoint -= pickup;
    }
    else if (pid_setpoint < -0.5) {
      pid_setpoint += pickup;
    }
    else pid_setpoint = 0;
  }
  if (pid_setpoint == 0) {
    if (pid_output < 0) {
      self_balance_pid_setpoint += 0.0015;
    }
    if (pid_output > 0) {
      self_balance_pid_setpoint -= 0.0015;
    }
  }
  if (pid_output_left > 0) {
    pid_output_left = speed_m - (1 / (pid_output_left + 9)) * 5500;
  }
  else if (pid_output_left < 0) {
    pid_output_left = -speed_m - (1 / (pid_output_left - 9)) * 5500;
  }

  if (pid_output_right > 0) {
    pid_output_right = speed_m - (1 / (pid_output_right + 9)) * 5500;
  }
  else if (pid_output_right < 0) {
    pid_output_right = -speed_m - (1 / (pid_output_right - 9)) * 5500;
  }

  //Calculate the needed pulse time for the left and right stepper motor controllers
  if (pid_output_left > 0) {
    left_motor = speed_m - pid_output_left;
  }
  else if (pid_output_left < 0) {
    left_motor = -speed_m - pid_output_left;
  }
  else {
    left_motor = 0;
  }

  if (pid_output_right > 0) {
    right_motor = speed_m - pid_output_right;
  }
  else if (pid_output_right < 0) {
    right_motor = -speed_m - pid_output_right;
  }
  else {
    right_motor = 0;
  }
  //Serial.println(left_motor);
  throttle_left_motor = left_motor;
  throttle_right_motor = right_motor;
  while (loop_timer > micros());
  loop_timer += 4000;
}


ISR(TIMER2_COMPA_vect) {
  //Left motor pulse calculations
  throttle_counter_left_motor ++;
  if (throttle_counter_left_motor > throttle_left_motor_memory) {
    throttle_counter_left_motor = 0;
    throttle_left_motor_memory = throttle_left_motor;
    if (throttle_left_motor_memory < 0) {
      PORTD &= 0b10111111;
      throttle_left_motor_memory *= -1;
    }
    else PORTD |= 0b01000000;
  }
  else if (throttle_counter_left_motor == 1) {
    PORTD |= 0b00001000;
  }
  else if (throttle_counter_left_motor == 2) {
    PORTD &= 0b11110111;
  }

  //right motor pulse calculations
  throttle_counter_right_motor ++;
  if (throttle_counter_right_motor > throttle_right_motor_memory) {
    throttle_counter_right_motor = 0;
    throttle_right_motor_memory = throttle_right_motor;
    if (throttle_right_motor_memory < 0) {
      PORTD |= 0b00100000;
      throttle_right_motor_memory *= -1;
    }
    else PORTD &= 0b11011111;
  }
  else if (throttle_counter_right_motor == 1) {
    PORTD |= 0b00000100;           //Set output 2 high to create a pulse for the stepper controller
  }
  else if (throttle_counter_right_motor == 2) {
    PORTD &= 0b11111011;
  }
}

```

## serial_comm.py
```python
# serial_comm.py
import serial
import serial.tools.list_ports
import time
import logging

class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger = logger
        self.ser = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config=None):
        """
        Connect to the Arduino/ESP32 serial port.
        If config is None, tries to auto-detect.

        when using Bluetooth the outgoing device ("COM4" in the
        user's case) must be supplied.  previously the code only
        looked for a topâ€‘level ``bluetooth_port`` key which is not
        present in the JSON file, so the wrong port was being opened
        and the HCâ€‘05 never saw any commands.
        """
        if config is None:
            config = {"serial": {"port": None, "baud": 9600},
                      "bluetooth": {"port": None, "baud": 9600}}

        if self.use_bluetooth:
            # allow both a topâ€‘level key (legacy) and a nested port value
            port = config.get("bluetooth_port") or \
                   config.get("bluetooth", {}).get("port")
            baud = config.get("bluetooth", {}).get("baud", 9600)
            self.logger.info(f"bluetooth enabled, config port={port!r}")
        else:
            port = config.get("serial", {}).get("port")
            baud = config.get("serial", {}).get("baud", 9600)
            self.logger.info(f"serial enabled, config port={port!r}")

        # Auto-detect if port is None
        if not port:
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if not ports:
                self.logger.error("No serial ports found")
                return
            port = ports[0]  # pick the first one
            self.logger.info(f"Auto-detected serial port: {port}")

        try:
            self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0)
            time.sleep(2)  # allow Arduino to reset
            self.logger.info(f"Connected to {port} at {baud} baud")
        except Exception as e:
            self.logger.error(f"Failed to connect to {port}: {e}")
            self.ser = None

    def send(self, packet: str):
        """
        Send a raw packet to the connected device.

        The Arduino V6 firmware expects a *single character* command
        followed by a newline (``F,B,L,R,S``).  Previous versions used a
        commaâ€‘separated speed byte; that format will now cause the
        EHâ€‘05 handler to flush everything but the last character and end
        up reading a newline, so nothing is acted upon.  The caller is
        responsible for appending the trailing ``\n``.
        """
        if not self.ser or not self.ser.is_open:
            self.logger.debug("Serial not connected, skipping packet")
            return

        try:
            self.ser.write(packet.encode())
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send packet: {e}")
            return

        # acknowledgement behaviour unused by V6; keep stub for future
        start = time.time()
        while time.time() - start < 0.1:
            if self.ser.in_waiting:
                try:
                    response = self.ser.read().decode(errors="ignore")
                except Exception:
                    break
                if 'A' in response:
                    return
        # don't warn here, the firmware doesn't currently send acks

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial connection closed")

```

