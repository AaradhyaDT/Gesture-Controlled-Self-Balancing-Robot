import serial
import json
import time

with open("config.json") as f:
    config = json.load(f)

class SerialComm:
    def __init__(self):
        self.port = config["com_port"]
        self.baudrate = config["baudrate"]
        self.ser = None

        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)
            print(f"Connected to {self.port}")
        except Exception as e:
            print(f"Failed to connect on {self.port}: {e}")
            self.ser = None

    def send(self, cmd):
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(cmd.encode())
            except:
                print("Serial write error")