# serial_comm.py 	6 V6.4 / V6.5 (unchanged between versions)
#
# send_byte(value) sends a single raw integer byte over serial/Bluetooth.
# This matches the robot.ino gamepad protocol that was confirmed working.
#
# send() is kept as a legacy stub only 	6 do not use with V6.5 firmware.

import serial
import serial.tools.list_ports
import time
import logging


class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger        = logger
        self.ser           = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config=None):
        """
        Connect to the Arduino serial or Bluetooth port.
        Set bluetooth.port in config.json to your outgoing HC-05 COM port (e.g. COM4).
        """
        if config is None:
            config = {"serial":    {"port": None, "baud": 9600},
                      "bluetooth": {"port": None, "baud": 9600}}

        if self.use_bluetooth:
            port = config.get("bluetooth_port") or \
                   config.get("bluetooth", {}).get("port")
            baud = config.get("bluetooth", {}).get("baud", 9600)
            self.logger.info(f"Bluetooth enabled, port={port!r}")
        else:
            port = config.get("serial", {}).get("port")
            baud = config.get("serial", {}).get("baud", 9600)
            self.logger.info(f"Serial enabled, port={port!r}")

        if not port:
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if not ports:
                self.logger.error("No serial ports found")
                return
            port = ports[0]
            self.logger.info(f"Auto-detected port: {port}")

        try:
            self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0)
            time.sleep(2)
            self.logger.info(f"Connected to {port} at {baud} baud")
        except Exception as e:
            self.logger.error(f"Failed to connect to {port}: {e}")
            self.ser = None

    def send_byte(self, value: int):
        """
        Send a single raw integer byte to the Arduino.

        V6.5 command bytes:
            70=Forward  66=Backward  76=Left  82=Right
            79=CW spin  88=CCW spin  83=Stop
        """
        if not self.ser or not self.ser.is_open:
            self.logger.debug("Not connected, skipping byte")
            return
        try:
            self.ser.write(bytes([value]))
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send byte {value}: {e}")

    def send(self, packet: str):
        """LEGACY STUB 	6 use send_byte() instead."""
        self.logger.warning("serial_comm.send() called 	6 use send_byte() for V6.5")
        if not self.ser or not self.ser.is_open:
            return
        try:
            self.ser.write(packet.encode())
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send packet: {e}")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial connection closed")