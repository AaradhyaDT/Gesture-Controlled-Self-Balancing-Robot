/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code — V6.8
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Version History:
 *   V6.5  — Two new on-spot rotation commands (79=CW, 88=CCW); spin_speed constant; 7-byte flush.
 *   V6.6  — Updated acc_calibration_value to -6277; turning_speed raised to 1000.
 *   V6.7  — Dual-source input (BT primary, USB fallback); safe power-up default; fabs() trim guard.
 *   V6.8  — [NEW] Fix: L/R/O/X commands caused immediate fall.
 *              Root cause: turning_speed (1000) and spin_speed (1500) were added directly to
 *              pid_output_left/right BEFORE the nonlinear motor mapping, pushing those values
 *              far beyond ±speed_m (1000). The asymptotic formula
 *                  speed_m - (1 / (pid_output + 9)) * 5500
 *              produces garbage (negative or enormous step rates) for inputs >> speed_m,
 *              causing one motor to lurch at full speed while the other stalls — the robot
 *              topples instantly.
 *
 *              Fixes applied:
 *              [V6.8-1] turning_speed reduced from 1000 → 400.
 *                       spin_speed  reduced from 1500 → 600.
 *                       These are conservative starting values; increase in steps of 50
 *                       until turning feels sluggish, then back off slightly.
 *              [V6.8-2] pid_output_left and pid_output_right are clamped to ±speed_m
 *                       immediately after the turning/spin differential is applied,
 *                       before they enter the motor mapping. This makes turning safe
 *                       at any turning_speed value.
 *
 * Full command protocol (single raw integer byte from Python over BT / USB-Serial):
 *   70 = Forward    (0 fingers)    66 = Backward   (1 finger)
 *   76 = Turn Left  (2 fingers)    82 = Turn Right  (3 fingers)
 *   79 = Rotate CW  (4 fingers)    88 = Rotate CCW  (5 fingers)
 *   83 = E-Stop     (no hand — sent automatically by Python)
 *
 * Tuning guide for turning_speed / spin_speed:
 *   Start at 400 / 600. If turns feel too slow, raise turning_speed by 50 at a time.
 *   The clamp [V6.8-2] keeps the motor mapping safe regardless of value, but very high
 *   values will still destabilise balance because one motor gets pegged at max step rate.
 *   A good practical ceiling is turning_speed ≤ 600, spin_speed ≤ 900.
 *
 * Accelerometer calibration value (-6277) was obtained with accel_offsets.ino.
 * Re-run accel_offsets.ino and update acc_calibration_value if the robot is
 * reassembled or the MPU-6050 is replaced.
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

float max_target_speed = 1500;

// -------------------------------------------------------
// [V6.8-1] Turning and spin speeds — reduced to safe values.
// Increase turning_speed in steps of 50 if turns feel too slow.
// Safe ceiling: turning_speed ~600, spin_speed ~900.
// -------------------------------------------------------
float turning_speed = 400;           // was 1000 — caused immediate fall on L/R
float spin_speed    = 600;           // was 1500 — caused immediate fall on O/X

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  received_byte = 83;  // Default Stop on power-up (safe state)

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


// -------------------------------------------------------
// Setup
// -------------------------------------------------------
void setup() {
  Serial.begin(9600);   // USB serial — fallback command source / debug
  BT.begin(9600);       // HC-05 Bluetooth — primary command source from Python

  Wire.begin();
  TWBR = 12;

  // Timer2 — stepper ISR at ~31.25 kHz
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

  // Gyro full-scale ±250 °/s
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  // Accel full-scale ±4 g
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  // DLPF ~43 Hz
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  // CNC Shield step/dir pins
  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);  // Enable DRV8825 drivers (active LOW)

  // Gyro calibration — 500 samples, ~1.85 s
  for (receive_counter = 0; receive_counter < 500; receive_counter++) {
    if (receive_counter % 15 == 0) digitalWrite(13, !digitalRead(13));  // Blink LED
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
  Serial.println("SBR V6.8 Ready — turn/spin clamp fix applied");
}


// -------------------------------------------------------
// Main loop
// -------------------------------------------------------
void loop() {

  // ---------------------------------------------------
  // Command reception — BT primary, USB fallback
  //
  //   BT  : commands sent by the Python gesture scripts
  //         over the HC-05 Bluetooth SPP link.
  //   USB : direct Serial commands for bench testing or
  //         wired control (same byte values as BT).
  //
  //   Buffer flush: if multiple bytes arrived since last
  //   loop, scan all of them and keep the last recognised
  //   valid command byte so stale inputs are discarded.
  // ---------------------------------------------------
  if (BT.available()) {
    received_byte = BT.read();
    while (BT.available()) {
      byte extra = BT.read();
      if (extra == 70 || extra == 66 || extra == 76 || extra == 82 ||
          extra == 83 || extra == 79 || extra == 88) {
        received_byte = extra;
      }
    }
    Serial.print("BT CMD: ");
    Serial.println(received_byte);
  }
  else if (Serial.available()) {
    received_byte = Serial.read();
    while (Serial.available()) {
      byte extra = Serial.read();
      if (extra == 70 || extra == 66 || extra == 76 || extra == 82 ||
          extra == 83 || extra == 79 || extra == 88) {
        received_byte = extra;
      }
    }
    Serial.print("USB CMD: ");
    Serial.println(received_byte);
  }

  // ---------------------------------------------------
  // Angle calculation — accelerometer + gyro fusion
  // ---------------------------------------------------
  Wire.beginTransmission(gyro_address);
  Wire.write(0x3F);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 2);
  accelerometer_data_raw  = Wire.read() << 8 | Wire.read();
  accelerometer_data_raw += acc_calibration_value;
  accelerometer_data_raw  = constrain(accelerometer_data_raw, -8200, 8200);

  angle_acc = asin((float)accelerometer_data_raw / 8200.0) * 57.296;

  if (start == 0 && angle_acc > -0.5 && angle_acc < 0.5) {
    angle_gyro = angle_acc;  // Seed gyro angle from accelerometer at near-vertical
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

  // Complementary filter: 99.96% gyro, 0.04% accelerometer
  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // ---------------------------------------------------
  // PID calculation
  // ---------------------------------------------------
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

  // Fall / tilt-out safety: kill PID if angle > ±40°
  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // ---------------------------------------------------
  // Motion commands — finger-count integer-byte protocol
  // ---------------------------------------------------

  // FORWARD — byte 70 — 0 fingers raised
  if (received_byte == 70) {
    if (pid_setpoint > -2.5)                pid_setpoint -= pickup;
    if (pid_output  > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD — byte 66 — 1 finger raised
  if (received_byte == 66) {
    if (pid_setpoint < 2.5)            pid_setpoint += pickup;
    if (pid_output  < max_target_speed) pid_setpoint += pickup;
  }

  // TURN LEFT — byte 76 — 2 fingers raised
  if (received_byte == 76) {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT — byte 82 — 3 fingers raised
  if (received_byte == 82) {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // ROTATE CLOCKWISE — byte 79 — 4 fingers raised ('O')
  // pid_setpoint ramped to zero so robot stays upright during spin
  if (received_byte == 79) {
    pid_output_left  += spin_speed;
    pid_output_right -= spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // ROTATE COUNTER-CLOCKWISE — byte 88 — 5 fingers raised ('X')
  if (received_byte == 88) {
    pid_output_left  -= spin_speed;
    pid_output_right += spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // EMERGENCY STOP — byte 83 — no hand detected
  if (received_byte == 83) {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // Self-balance trim: nudge setpoint to correct steady lean
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // ---------------------------------------------------
  // [V6.8-2] Clamp differential outputs before motor mapping.
  //
  //   The nonlinear formula  speed_m - (1/(x+9))*5500  is only
  //   well-behaved for |x| ≤ speed_m. Without this clamp, adding
  //   turning_speed / spin_speed to pid_output_left/right can push
  //   them well past ±speed_m and produce extreme or negative step
  //   rates that immediately destabilise the robot.
  // ---------------------------------------------------
  pid_output_left  = constrain(pid_output_left,  -speed_m, speed_m);
  pid_output_right = constrain(pid_output_right, -speed_m, speed_m);

  // ---------------------------------------------------
  // Motor output mapping — nonlinear asymptotic step rate
  // ---------------------------------------------------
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


// -------------------------------------------------------
// TIMER2 ISR — Stepper pulse generation (~31.25 kHz)
// Left motor  = Y axis: STEP=D3 (PORTD bit3), DIR=D6 (PORTD bit6)
// Right motor = X axis: STEP=D2 (PORTD bit2), DIR=D5 (PORTD bit5)
// -------------------------------------------------------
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
