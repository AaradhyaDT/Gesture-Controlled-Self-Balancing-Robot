/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code 	6 V6.5
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Changes from SBR_6.4:
 *   [V6.5-1] Two new commands for on-spot rotation:
 *              79 = Rotate Clockwise        ('O') 	6 4 fingers
 *              88 = Rotate Counter-Clockwise('X') 	6 5 fingers
 *            Uses spin_speed = turning_speed * 1.5 = 1350.
 *            pid_setpoint held at zero during spin so robot stays upright.
 *   [V6.5-2] Buffer flush recognises all 7 valid bytes: 70,66,76,82,83,79,88.
 *   [V6.5-3] spin_speed constant added for easy tuning.
 *
 * Full command protocol (single raw integer byte from Python):
 *   70 = Forward    (0 fingers)    66 = Backward   (1 finger)
 *   76 = Turn Left  (2 fingers)    82 = Turn Right  (3 fingers)
 *   79 = Rotate CW  (4 fingers)    88 = Rotate CCW  (5 fingers)
 *   83 = E-Stop     (no hand 	6 sent automatically by Python)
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
// PID Gains 	6 V6 tuned values (unchanged)
// -------------------------------------------------------
float pid_p_gain       = 16.4832;
float pid_i_gain       = 0.8;
float pid_d_gain       = 45;

float turning_speed    = 900;
float max_target_speed = 1500;

// -------------------------------------------------------
// [V6.5-3] Spin speed 	6 1.5x turning_speed for distinct on-spot rotation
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
  Serial.println("SBR V6.5 Ready 	6 Finger Count Protocol");
}


void loop() {

  // [V6.5-2] Read BT byte 	6 flush burst, keep freshest valid command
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
  // Motion commands 	6 finger count integer protocol
  // -------------------------------------------------------

  // FORWARD 	6 70 	6 0 fingers
  if (received_byte == 70) {
    if (pid_setpoint > -2.5)               pid_setpoint -= pickup;
    if (pid_output  > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD 	6 66 	6 1 finger
  if (received_byte == 66) {
    if (pid_setpoint < 2.5)            pid_setpoint += pickup;
    if (pid_output  < max_target_speed)  pid_setpoint += pickup;
  }

  // TURN LEFT 	6 76 	6 2 fingers
  if (received_byte == 76) {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT 	6 82 	6 3 fingers
  if (received_byte == 82) {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // [V6.5-1] ROTATE CLOCKWISE 	6 79 	6 4 fingers
  if (received_byte == 79) {
    pid_output_left  += spin_speed;
    pid_output_right -= spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // [V6.5-1] ROTATE COUNTER-CLOCKWISE 	6 88 	6 5 fingers
  if (received_byte == 88) {
    pid_output_left  -= spin_speed;
    pid_output_right += spin_speed;
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // STOP 	6 83 	6 no hand in frame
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

  // Motor output mapping 	6 nonlinear asymptotic step rate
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


// TIMER2 ISR 	6 Stepper pulse generation (~31.25kHz)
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
