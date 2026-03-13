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
    Wire.write(0x75);
    Wire.endTransmission();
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