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
int acc_calibration_value = -6204;  // Calibrate this for your specific MPU-6050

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
  // [FIX 1+2] Read BT serial – read a whole line and use first char
  // -------------------------------------------------------
  // previous code tried to flush everything but the last byte, which
  // broke when Python started sending "F,3\n" (the comma and digit
  // ended up being flushed and the newline was read, so no command
  // ever made it through).  we now read until a newline and simply
  // look at the first character, which preserves backwards
  // compatibility with the old single‑char protocol.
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
