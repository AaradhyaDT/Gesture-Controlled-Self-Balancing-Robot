===============================================================================================

SBR_Arduino_Test.ino

#include <Wire.h>
#include <MPU6050.h>
#include <SoftwareSerial.h>

MPU6050 mpu;

// HC-05 Bluetooth
SoftwareSerial bt(10, 11); // RX, TX

// Raw sensor values
int16_t ax, ay, az;
int16_t gx, gy, gz;

// Smoothed accelerometer values
float ax_f = 0, ay_f = 0, az_f = 0;

// Angle calculation
float angleX = 0;
unsigned long lastTime = 0;

// Complementary filter constant
const float alpha = 0.96;

// Command handling
char cmd = 'S';
int speedLevel = 0;

void setup() {
  Serial.begin(9600);
  bt.begin(9600);

  Wire.begin();
  mpu.initialize();

  if (!mpu.testConnection()) {
    Serial.println("MPU6050 connection failed!");
    while (1);
  }

  Serial.println("MPU6050 ready");
  lastTime = millis();
}

void loop() {
  // ----------------------------
  // Read MPU6050
  // ----------------------------
  mpu.getMotion6(&ax, &ay, &az, &gx, &gy, &gz);

  // Convert accelerometer to g
  float ax_g = ax / 16384.0;
  float ay_g = ay / 16384.0;
  float az_g = az / 16384.0;

  // Low-pass filter (noise reduction)
  ax_f = 0.9 * ax_f + 0.1 * ax_g;
  ay_f = 0.9 * ay_f + 0.1 * ay_g;
  az_f = 0.9 * az_f + 0.1 * az_g;

  // ----------------------------
  // Angle calculation
  // ----------------------------
  float accAngleX = atan2(ay_f, az_f) * 180 / PI;

  unsigned long now = millis();
  float dt = (now - lastTime) / 1000.0;
  lastTime = now;

  float gyroRateX = gx / 131.0; // deg/sec

  angleX = alpha * (angleX + gyroRateX * dt) + (1 - alpha) * accAngleX;

  // ----------------------------
  // Bluetooth command receive
  // ----------------------------
  if (bt.available()) {
    String packet = bt.readStringUntil('\n');
    int comma = packet.indexOf(',');

    if (comma > 0) {
      cmd = packet.charAt(0);
      speedLevel = packet.substring(comma + 1).toInt();
    }
  }

  // ----------------------------
  // Debug output
  // ----------------------------
  Serial.print("AngleX: ");
  Serial.print(angleX, 2);
  Serial.print(" | CMD: ");
  Serial.print(cmd);
  Serial.print(" | Speed: ");
  Serial.println(speedLevel);

  delay(20);
}


===============================================================================================

SBR_Arduino_Recieve_V4.ino



#include <Arduino.h>
#include <SoftwareSerial.h>

// ---------- PINS ----------
#define STEP_PIN 2
#define DIR_PIN 5
#define ENABLE_PIN 8   // Active LOW

// ---------- BLUETOOTH ----------
SoftwareSerial bt(10, 11); // RX, TX (HC-05)

// ---------- WATCHDOG ----------
unsigned long lastPingTime = 0;
const unsigned long WATCHDOG_TIMEOUT = 300;

// ---------- MOTOR STATE ----------
bool motorEnabled = false;
char currentCmd = 'S';
int stepDelay = 1500;
unsigned long lastStepTime = 0;

// ---------- MOTOR HELPERS ----------
void stopMotors() {
  motorEnabled = false;
  digitalWrite(ENABLE_PIN, HIGH); // Disable driver
}

int getStepDelay(float speed) {
  const int maxDelay = 2000; // slow
  const int minDelay = 300;  // fast
  speed = constrain(speed, 0.2, 1.0);
  return map((int)(speed * 100), 20, 100, maxDelay, minDelay);
}

void executeCommand(char cmd, float speed) {
  if (cmd == 'S') {
    stopMotors();
    return;
  }

  motorEnabled = true;
  digitalWrite(ENABLE_PIN, LOW);
  stepDelay = getStepDelay(speed);
  currentCmd = cmd;

  if (cmd == 'F' || cmd == 'L') {
    digitalWrite(DIR_PIN, HIGH);
  } else if (cmd == 'B' || cmd == 'R') {
    digitalWrite(DIR_PIN, LOW);
  }
}

// ---------- SERIAL PARSER ----------
void processCommand(String data) {
  data.trim();

  if (data == "STOP") {
    stopMotors();
    return;
  }

  int commaIndex = data.indexOf(',');
  if (commaIndex > 0) {
    char cmd = data.charAt(0);
    float speed = data.substring(commaIndex + 1).toFloat();
    executeCommand(cmd, speed);
    lastPingTime = millis();
  }
}

// ---------- SETUP ----------
void setup() {
  pinMode(STEP_PIN, OUTPUT);
  pinMode(DIR_PIN, OUTPUT);
  pinMode(ENABLE_PIN, OUTPUT);

  stopMotors();

  Serial.begin(9600);
  bt.begin(9600);

  lastPingTime = millis();
}

// ---------- LOOP ----------
void loop() {

  if (Serial.available()) {
    String data = Serial.readStringUntil('\n');
    processCommand(data);
  }

  if (bt.available()) {
    String data = bt.readStringUntil('\n');
    processCommand(data);
  }

  // Continuous stepper stepping
  if (motorEnabled && micros() - lastStepTime >= stepDelay) {
    lastStepTime = micros();
    digitalWrite(STEP_PIN, HIGH);
    delayMicroseconds(2);
    digitalWrite(STEP_PIN, LOW);
  }

  // Watchdog safety
  if (millis() - lastPingTime > WATCHDOG_TIMEOUT) {
    stopMotors();
  }
}





===============================================================================================
SBR_TEST_Self_Balance.ino

#include <Wire.h>
#include <AccelStepper.h>
#include <MPU6050.h>
#include <SoftwareSerial.h>

SoftwareSerial BT(4, 7);   // RX, TX
MPU6050 mpu;

// ================= Pins =================
#define L_STEP 2
#define L_DIR  5
#define R_STEP 3
#define R_DIR  6
#define ENABLE 8

AccelStepper leftMotor(AccelStepper::DRIVER, L_STEP, L_DIR);
AccelStepper rightMotor(AccelStepper::DRIVER, R_STEP, R_DIR);

// ================= IMU =================
float angle = 0, gyroRate = 0;
unsigned long lastIMU = 0;

// ================= PID =================
float Kp = 18.0, Ki = 0.8, Kd = 0.6;
float Kff = 4.0;

float error, prevError = 0;
float integral = 0;
float pidOutput = 0;

// ================= Motion =================
float angleOffset = 0;
float targetOffset = 0;
float turnOffset = 0;
float filteredOffset = 0;

int motionSpeed = 30;
const float maxLean = 3.0;

// ================= Safety =================
bool emergency = false;
bool emergencyLatch = false;

// ================= Timing =================
unsigned long lastPID = 0;
const int loopTime = 5;

// ================= Setup =================
void setup() {
  Serial.begin(9600);
  BT.begin(9600);
  Wire.begin();
  mpu.initialize();

  pinMode(ENABLE, OUTPUT);
  digitalWrite(ENABLE, LOW);

  leftMotor.setMaxSpeed(3500);
  rightMotor.setMaxSpeed(3500);
  leftMotor.setAcceleration(8000);
  rightMotor.setAcceleration(8000);

  lastIMU = millis();
  BT.println("SBR Controller Ready");
}

// ================= Main Loop =================
void loop() {
  readBluetooth();

  if (!emergencyLatch) {
    if (millis() - lastPID >= loopTime) {
      lastPID = millis();
      readIMU();
      computePID();
      driveMotors();
      sendTelemetry();
    }
    leftMotor.runSpeed();
    rightMotor.runSpeed();
  }
}

// ================= Bluetooth =================
void readBluetooth() {
  while (BT.available()) {
    char c = BT.read();
    if (c == '\n') processCommand();
  }
}

void processCommand() {
  char cmd = BT.read();

  if (cmd == 'F')
    targetOffset = constrain(motionSpeed * 0.03, -maxLean, maxLean);
  else if (cmd == 'B')
    targetOffset = constrain(-motionSpeed * 0.03, -maxLean, maxLean);
  else if (cmd == 'L')
    turnOffset = -motionSpeed * 15;
  else if (cmd == 'R')
    turnOffset = motionSpeed * 15;
  else if (cmd == 'S') {
    targetOffset = 0;
    turnOffset = 0;
  }
  else if (cmd == 'E') emergencyStop();      // Emergency brake
  else if (cmd == 'C') resetEmergency();     // Clear emergency
}

// ================= IMU =================
void readIMU() {
  int16_t ax, ay, az, gx, gy, gz;
  mpu.getMotion6(&ax, &ay, &az, &gx, &gy, &gz);

  float accelAngle = atan2(ax, az) * 57.2958;
  gyroRate = gy / 131.0;

  float dt = (millis() - lastIMU) / 1000.0;
  lastIMU = millis();

  angle = 0.98 * (angle + gyroRate * dt) + 0.02 * accelAngle;

  // Motion profiling (soft acceleration)
  filteredOffset += (targetOffset - filteredOffset) * 0.05;
}

// ================= PID =================
void computePID() {
  error = angle - filteredOffset;

  integral += error;
  integral = constrain(integral, -200, 200);   // Anti-windup

  float derivative = error - prevError;

  float pid = Kp * error + Ki * integral + Kd * derivative;
  float feedForward = Kff * gyroRate;

  pidOutput = pid + feedForward;
  pidOutput = constrain(pidOutput, -2200, 2200);   // Actuator limit

  prevError = error;
}

// ================= Motors =================
void driveMotors() {
  leftMotor.setSpeed(pidOutput - turnOffset);
  rightMotor.setSpeed(pidOutput + turnOffset);
}

// ================= Emergency =================
void emergencyStop() {
  emergencyLatch = true;
  digitalWrite(ENABLE, HIGH);
  leftMotor.setSpeed(0);
  rightMotor.setSpeed(0);
  BT.println("EMERGENCY ACTIVE");
}

void resetEmergency() {
  emergencyLatch = false;
  digitalWrite(ENABLE, LOW);
  integral = 0;
  BT.println("EMERGENCY CLEARED");
}

// ================= Telemetry =================
void sendTelemetry() {
  BT.print(angle); BT.print(",");
  BT.print(gyroRate); BT.print(",");
  BT.print(pidOutput); BT.println();
}




===============================================================================================
SBR_Proteus_Simulation.ino




#include <Wire.h>
#include <MPU6050.h>
#include <SoftwareSerial.h>

// ================= Bluetooth =================
SoftwareSerial BT(4, 7);   // RX, TX
char btBuffer[20];
byte btIdx = 0;

// ================= MPU =================
MPU6050 mpu;
float angle = 0, gyroRate = 0;
unsigned long lastIMU = 0;

// ================= Motor Pins (LED Simulation) =================
#define L_STEP 2
#define L_DIR  5
#define R_STEP 3
#define R_DIR  6
#define ENABLE 8

// ================= Control =================
float Kp = 18.0, Ki = 0.8, Kd = 0.6;
float Kff = 6.0;

float error, prevError = 0;
float integral = 0;
float pidOutput = 0;

float angleOffset = 0;
float targetOffset = 0;
float turnOffset = 0;

const float maxLean = 3.0;
int motionSpeed = 30;

bool emergency = false;
unsigned long lastPID = 0;
const int loopTime = 5;

// ================= Setup =================
void setup() {
  Serial.begin(9600);
  BT.begin(9600);
  Wire.begin();

  mpu.initialize();

  pinMode(L_STEP, OUTPUT);
  pinMode(L_DIR, OUTPUT);
  pinMode(R_STEP, OUTPUT);
  pinMode(R_DIR, OUTPUT);
  pinMode(ENABLE, OUTPUT);

  digitalWrite(ENABLE, LOW);

  lastIMU = millis();
  BT.println("Proteus Balance Simulation Ready");
}

// ================= Main Loop =================
void loop() {
  readBluetooth();

  if (!emergency) {
    if (millis() - lastPID >= loopTime) {
      lastPID = millis();
      readIMU();
      computePID();
      driveMotors();
    }
  }
}

// ================= Bluetooth =================
void readBluetooth() {
  while (BT.available()) {
    char c = BT.read();
    if (c == '\n' || c == '\r') {
      btBuffer[btIdx] = '\0';
      processBT(btBuffer);
      btIdx = 0;
    } else if (btIdx < sizeof(btBuffer) - 1) {
      btBuffer[btIdx++] = c;
    }
  }
}

void processBT(char *cmd) {
  if (!strcmp(cmd, "F"))
    targetOffset = constrain(motionSpeed * 0.03, -maxLean, maxLean);

  else if (!strcmp(cmd, "B"))
    targetOffset = constrain(-motionSpeed * 0.03, -maxLean, maxLean);

  else if (!strcmp(cmd, "L"))
    turnOffset = -motionSpeed * 15;

  else if (!strcmp(cmd, "R"))
    turnOffset = motionSpeed * 15;

  else if (!strcmp(cmd, "S")) {
    targetOffset = 0;
    turnOffset = 0;
  }

  else if (!strncmp(cmd, "SPD", 3))
    motionSpeed = constrain(atoi(cmd + 4), 0, 100);

  else if (!strcmp(cmd, "STOP"))
    emergencyStop();
}

// ================= IMU =================
void readIMU() {
  int16_t ax, ay, az, gx, gy, gz;
  mpu.getMotion6(&ax, &ay, &az, &gx, &gy, &gz);

  float accelAngle = atan2(ax, az) * 57.2958;
  gyroRate = gy / 131.0;

  float dt = (millis() - lastIMU) / 1000.0;
  lastIMU = millis();

  angle = 0.98 * (angle + gyroRate * dt) + 0.02 * accelAngle;

  // Soft acceleration
  angleOffset += (targetOffset - angleOffset) * 0.05;
}

// ================= PID =================
void computePID() {
  error = angle - angleOffset;

  integral += error;
  integral = constrain(integral, -150, 150);

  float derivative = error - prevError;

  float pid = Kp * error + Ki * integral + Kd * derivative;
  float feedForward = Kff * gyroRate;

  pidOutput = pid + feedForward;
  pidOutput = constrain(pidOutput, -2000, 2000);

  prevError = error;
}

// ================= Motor Logic (LED Simulation) =================
void driveMotors() {

  // Direction indication
  digitalWrite(L_DIR, pidOutput > 0);
  digitalWrite(R_DIR, pidOutput > 0);

  // STEP pulse visualization
  static unsigned long lastPulse = 0;
  int pulseDelay = map(abs(pidOutput), 0, 2000, 40, 2);

  if (millis() - lastPulse >= pulseDelay) {
    lastPulse = millis();
    digitalWrite(L_STEP, !digitalRead(L_STEP));
    digitalWrite(R_STEP, !digitalRead(R_STEP));
  }
}

// ================= Emergency =================
void emergencyStop() {
  emergency = true;
  digitalWrite(ENABLE, HIGH);
  digitalWrite(L_STEP, LOW);
  digitalWrite(R_STEP, LOW);
}
  
