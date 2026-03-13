# serial_comm.py
import serial
import serial.tools.list_ports
import time
import logging

class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger = logger
        self.ser = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config=None):
        """
        Connect to the Arduino/ESP32 serial port.
        If config is None, tries to auto-detect.

        when using Bluetooth the outgoing device ("COM4" in the
        user's case) must be supplied.  previously the code only
        looked for a top‑level ``bluetooth_port`` key which is not
        present in the JSON file, so the wrong port was being opened
        and the HC‑05 never saw any commands.
        """
        if config is None:
            config = {"serial": {"port": None, "baud": 9600},
                      "bluetooth": {"port": None, "baud": 9600}}

        if self.use_bluetooth:
            # allow both a top‑level key (legacy) and a nested port value
            port = config.get("bluetooth_port") or \
                   config.get("bluetooth", {}).get("port")
            baud = config.get("bluetooth", {}).get("baud", 9600)
            self.logger.info(f"bluetooth enabled, config port={port!r}")
        else:
            port = config.get("serial", {}).get("port")
            baud = config.get("serial", {}).get("baud", 9600)
            self.logger.info(f"serial enabled, config port={port!r}")

        # Auto-detect if port is None
        if not port:
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if not ports:
                self.logger.error("No serial ports found")
                return
            port = ports[0]  # pick the first one
            self.logger.info(f"Auto-detected serial port: {port}")

        try:
            self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0)
            time.sleep(2)  # allow Arduino to reset
            self.logger.info(f"Connected to {port} at {baud} baud")
        except Exception as e:
            self.logger.error(f"Failed to connect to {port}: {e}")
            self.ser = None

    def send(self, packet: str):
        """
        Send a raw packet to the connected device.

        The Arduino V6 firmware expects a *single character* command
        followed by a newline (``F,B,L,R,S``).  Previous versions used a
        comma‑separated speed byte; that format will now cause the
        EH‑05 handler to flush everything but the last character and end
        up reading a newline, so nothing is acted upon.  The caller is
        responsible for appending the trailing ``\n``.
        """
        if not self.ser or not self.ser.is_open:
            self.logger.debug("Serial not connected, skipping packet")
            return

        try:
            self.ser.write(packet.encode())
            self.ser.flush()
        except Exception as e:
            self.logger.warning(f"Failed to send packet: {e}")
            return

        # acknowledgement behaviour unused by V6; keep stub for future
        start = time.time()
        while time.time() - start < 0.1:
            if self.ser.in_waiting:
                try:
                    response = self.ser.read().decode(errors="ignore")
                except Exception:
                    break
                if 'A' in response:
                    return
        # don't warn here, the firmware doesn't currently send acks

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial connection closed")
