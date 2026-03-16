# serial_comm.py — V7
#
# Changes from V6.5 (for V7):
#   [V6.6-3] Retry loop added before try_open() for the configured BT port.
#             The HC-05 outgoing SPP port (e.g. COM4) only appears in Windows
#             while the device is powered ON and the pairing is active.
#             Without the retry, the code immediately fell through to
#             auto-detect and grabbed an unrelated port (COM7 audio device).
#             The loop waits up to MAX_RETRIES × RETRY_DELAY seconds, giving
#             you time to switch the robot on after starting the script.
#
# send_byte(value) sends a single raw integer byte over serial/Bluetooth.
# This matches the robot.ino gamepad protocol that was confirmed working.
#
# send() is kept as a legacy stub only — do not use with V6.5/V6.6 firmware.

import serial
import serial.tools.list_ports
import time
import logging
from typing import Any, Dict, Optional


class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger        = logger
        self.ser           = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config: Optional[Dict[str, Any]] = None) -> None:
        """Connect to the Arduino serial or Bluetooth port.

        Set bluetooth.port in config.json to your outgoing HC-05 COM port
        (e.g. COM4). If the port is not immediately available the code will
        retry for up to 16 seconds before falling through to auto-detect.
        """
        if config is None:
            config = {"serial":    {"port": None, "baud": 9600},
                      "bluetooth": {"port": None, "baud": 9600, "name": None}}

        if self.use_bluetooth:
            port    = config.get("bluetooth_port") or \
                      config.get("bluetooth", {}).get("port")
            baud    = config.get("bluetooth", {}).get("baud", 9600)
            bt_name = config.get("bluetooth", {}).get("name")
            self.logger.info(f"Bluetooth enabled, port={port!r}, name={bt_name!r}")
        else:
            port    = config.get("serial", {}).get("port")
            baud    = config.get("serial", {}).get("baud", 9600)
            bt_name = None
            self.logger.info(f"Serial enabled, port={port!r}")

        def try_open(candidate_port: str) -> bool:
            try:
                self.ser = serial.Serial(candidate_port, baud, timeout=0, write_timeout=0)
                time.sleep(2)
                self.logger.info(f"Connected to {candidate_port} at {baud} baud")
                return True
            except Exception as e:
                self.logger.warning(f"Failed to connect to {candidate_port}: {e}")
                self.ser = None
                return False

        if isinstance(port, str) and port:
            # [V6.6-3] BT SPP outgoing ports only exist while HC-05 is ON.
            # Poll until the port appears before attempting to open it.
            MAX_RETRIES = 3
            RETRY_DELAY = 2.0
            for attempt in range(MAX_RETRIES):
                available = [p.device for p in serial.tools.list_ports.comports()]
                if port in available:
                    break
                self.logger.warning(
                    f"Port {port} not found "
                    f"(attempt {attempt + 1}/{MAX_RETRIES}) — "
                    f"is HC-05 powered? Retrying in {RETRY_DELAY:.0f}s..."
                )
                time.sleep(RETRY_DELAY)

            if try_open(port):
                return
            # fall through to try other ports (e.g. if port is stale)

        ports = list(serial.tools.list_ports.comports())
        if not ports:
            self.logger.error("No serial ports found")
            return

        # If a Bluetooth name is provided, try to auto-select a matching port first.
        candidates = []
        if self.use_bluetooth and bt_name:
            lower_name = bt_name.lower()
            candidates = [p.device for p in ports
                          if lower_name in (p.description  or "").lower() or
                             lower_name in (p.manufacturer or "").lower() or
                             lower_name in (p.hwid         or "").lower()]

        # If still no candidates, look for generic Bluetooth descriptors.
        if self.use_bluetooth and not candidates:
            candidates = [p.device for p in ports
                          if "bluetooth" in (p.description or "").lower() or
                             "hc-05"     in (p.description or "").lower() or
                             "hc_05"     in (p.description or "").lower()]

        # Fallback: try all ports.
        if not candidates:
            candidates = [p.device for p in ports]

        for candidate in candidates:
            if try_open(candidate):
                return

        self.logger.error("Could not connect to any serial port. Available ports:")
        for p in ports:
            self.logger.error(f"  {p.device} - {p.description} ({p.hwid})")

    def send_byte(self, value: int):
        """
        Send a single raw integer byte to the Arduino.

        Command byte mapping (same as V6.5/V6.6):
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
        """LEGACY STUB — use send_byte() instead."""
        self.logger.warning("serial_comm.send() called — use send_byte() for V7")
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
