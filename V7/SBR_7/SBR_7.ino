/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code — V6.9
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Version History:
 *   V6.5  — On-spot rotation commands (79=CW, 88=CCW); spin_speed; 7-byte buffer flush.
 *   V6.6  — acc_calibration_value = -6277; turning_speed raised to 1000.
 *   V6.7  — Dual-source input (BT primary, USB fallback); safe power-up default; fabs() trim guard.
 *   V6.8  — turning_speed → 400, spin_speed → 600; clamp pid_output_left/right before motor mapping.
 *   V6.9  — [NEW] Fix: robot topples after turning/spinning command ends.
 *
 *              Root cause: the motor differential (±turning_speed / ±spin_speed) was applied
 *              as a hard step — present one loop, completely gone the next. The sudden removal
 *              of the differential creates an angular impulse the balance PID cannot recover
 *              from in a single 4 ms loop. Additionally, integrator windup (pid_i_mem) built
 *              up during the turn was still active on the first Stop loop, adding extra torque
 *              in the wrong direction.
 *
 *              Fixes applied:
 *              [V6.9-1] Differential ramp-down via current_differential.
 *                       Instead of adding turning_speed directly, a persistent variable
 *                       current_differential tracks the live differential value.
 *                       On an active turn/spin command it steps toward ±target_differential
 *                       by diff_ramp_step per loop (~4 ms). On Stop/F/B it steps back toward
 *                       zero at the same rate. The robot never sees an abrupt step change.
 *                       diff_ramp_step = 15 → ramp from 0 to 400 takes ~27 loops (~108 ms).
 *                       Increase diff_ramp_step for snappier response, decrease for smoother.
 *              [V6.9-2] Integrator bleed on differential exit.
 *                       When current_differential is ramping back to zero (turn ending),
 *                       pid_i_mem is gently decayed by i_bleed_factor (0.95) each loop.
 *                       This prevents accumulated integrator bias from kicking the robot
 *                       forward or backward the moment the turn differential clears.
 *
 * Full command protocol (single raw integer byte from Python over BT / USB-Serial):
 *   70 = Forward    (0 fingers)    66 = Backward   (1 finger)
 *   76 = Turn Left  (2 fingers)    82 = Turn Right  (3 fingers)
 *   79 = Rotate CW  (4 fingers)    88 = Rotate CCW  (5 fingers)
 *   83 = E-Stop     (no hand — sent automatically by Python)
 *
 * Tuning guide:
 *   turning_speed / spin_speed  — target differential magnitude. Safe range 300–600 / 400–900.
 *   diff_ramp_step              — how fast the differential ramps (units/loop). 10–25 is typical.
 *   i_bleed_factor              — integrator decay during ramp-down. 0.90–0.98 (lower = faster bleed).
 *
 * Accelerometer calibration value (-6277) was obtained with accel_offsets.ino.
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
int acc_calibration_value = -8923;

// -------------------------------------------------------
// PID Gains
// -------------------------------------------------------
float pid_p_gain       = 16.4832;
float pid_i_gain       = 0.8;
float pid_d_gain       = 45;

float max_target_speed = 1500;

// -------------------------------------------------------
// Turning / spin target speeds (differential magnitude)
// Raise in steps of 50 once stable. Ceiling ~600 / ~900.
// -------------------------------------------------------qq
float turning_speed = 400;
float spin_speed    = 600;

// -------------------------------------------------------
// [V6.9-1] Differential ramp parameters
//   current_differential  — live value added to left/right outputs
//   target_differential   — what the current command is aiming for
//   diff_ramp_step        — units per 4 ms loop to step toward target
// -------------------------------------------------------
float current_differential = 0;
float target_differential  = 0;
float diff_ramp_step       = 15;    // 400/15 ≈ 27 loops ≈ 108 ms ramp time

// -------------------------------------------------------
// [V6.9-2] Integrator bleed during ramp-down
//   Applied each loop while |current_differential| > 0 and decreasing.
// -------------------------------------------------------
float i_bleed_factor = 0.95;

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  received_byte    = 83;   // Default Stop on power-up
byte  prev_motion_byte = 83;   // Track previous command for transition detection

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
  Serial.println("SBR V7 Ready — differential ramp fix applied");
}


// -------------------------------------------------------
// Main loop
// -------------------------------------------------------
void loop() {

  // ---------------------------------------------------
  // Command reception — BT primary, USB fallback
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

  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output            = 0;
    pid_i_mem             = 0;
    start                 = 0;
    self_balance_pid_setpoint = 0;
    current_differential  = 0;   // Also clear differential on fall/reset
    target_differential   = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // ---------------------------------------------------
  // Motion commands — set target_differential and pid_setpoint
  // ---------------------------------------------------

  // FORWARD — byte 70
  if (received_byte == 70) {
    if (pid_setpoint > -2.5)                pid_setpoint -= pickup;
    if (pid_output  > max_target_speed * -1) pid_setpoint -= pickup;
    target_differential = 0;
  }

  // BACKWARD — byte 66
  if (received_byte == 66) {
    if (pid_setpoint < 2.5)            pid_setpoint += pickup;
    if (pid_output  < max_target_speed) pid_setpoint += pickup;
    target_differential = 0;
  }

  // TURN LEFT — byte 76
  // Positive differential: right motor faster, left motor slower → turns left
  if (received_byte == 76) {
    target_differential = -turning_speed;
  }

  // TURN RIGHT — byte 82
  if (received_byte == 82) {
    target_differential = turning_speed;
  }

  // ROTATE CLOCKWISE — byte 79
  if (received_byte == 79) {
    target_differential = -spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // ROTATE COUNTER-CLOCKWISE — byte 88
  if (received_byte == 88) {
    target_differential = spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // EMERGENCY STOP — byte 83
  if (received_byte == 83) {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
    target_differential = 0;
  }

  // ---------------------------------------------------
  // [V6.9-1] Ramp current_differential toward target each loop.
  //   This replaces the hard step-add with a smooth transition.
  // ---------------------------------------------------
  if (current_differential < target_differential) {
    current_differential += diff_ramp_step;
    if (current_differential > target_differential)
      current_differential = target_differential;
  }
  else if (current_differential > target_differential) {
    current_differential -= diff_ramp_step;
    if (current_differential < target_differential)
      current_differential = target_differential;
  }

  // ---------------------------------------------------
  // [V6.9-2] Integrator bleed while differential is ramping back to zero.
  //   Prevents windup from the turn phase from kicking the robot
  //   forward/backward as the differential clears.
  // ---------------------------------------------------
  if (target_differential == 0 && fabs(current_differential) > 0) {
    pid_i_mem *= i_bleed_factor;
  }

  // Apply the ramped differential to motor outputs
  pid_output_left  -= current_differential;
  pid_output_right += current_differential;

  // Clamp before motor mapping (V6.8-2 — retained)
  pid_output_left  = constrain(pid_output_left,  -speed_m, speed_m);
  pid_output_right = constrain(pid_output_right, -speed_m, speed_m);

  // Self-balance trim
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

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
