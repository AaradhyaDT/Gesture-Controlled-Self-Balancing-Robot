import serial
import time
import sys
import json

class SerialComm:
    def __init__(self, logger):
        self.logger = logger
        self.ser = None

        try:
            with open("config.json") as f:
                cfg = json.load(f)
            self.port = cfg["serial"]["port"]
            self.baud = cfg["serial"]["baud"]
        except Exception as e:
            logger.error(f"Failed to load config.json: {e}")
            sys.exit(1)

    def connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baud, timeout=1)
            time.sleep(2)
            self.logger.info(f"Serial connected on {self.port}")
        except Exception as e:
            self.logger.error(f"Serial connection failed: {e}")
            sys.exit(1)

    def send(self, data: str):
        if self.ser and self.ser.is_open:
            self.ser.write(data.encode())

    def close(self):
        if self.ser:
            self.ser.close()
            self.logger.info("Serial closed")
