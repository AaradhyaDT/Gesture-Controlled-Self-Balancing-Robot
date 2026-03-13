import serial
import time

class SerialComm:
    def __init__(self, logger, port, baudrate=9600):
        self.logger = logger
        self.port = port
        self.baudrate = baudrate
        self.ser = None

    def connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)  # Arduino reset delay
            self.logger.info(f"Serial connected on {self.port}")
        except Exception as e:
            self.ser = None
            self.logger.error(f"Serial error on {self.port}: {e}")

    def send(self, msg):
        if self.ser and self.ser.is_open:
            try:
                self.ser.write((msg + "\n").encode())
            except Exception as e:
                self.logger.error(f"Serial write error: {e}")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
