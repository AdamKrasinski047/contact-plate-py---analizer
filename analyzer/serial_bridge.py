"""USB Serial live telemetry bridge for Arduino Uno R3 & ESP32 + interactive simulator."""

from __future__ import annotations

import json
import math
import threading
import time
from typing import Any

import serial
from serial.tools import list_ports


class SerialTelemetryBridge:
    """Manages real PySerial connection to Arduino/ESP32 or simulated live bench waveforms."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ser: serial.Serial | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self.port: str | None = None
        self.baudrate: int = 115200
        self.simulated: bool = False
        self.sim_board: str = "arduino_uno_r3"
        self._sim_start = time.time()
        self._latest: dict[str, Any] = {
            "connected": False,
            "simulated": False,
            "port": None,
            "board": None,
            "analog_volts": {},
            "digital": {},
            "i2c": [],
            "updated_at": 0.0,
        }

    def list_available_ports(self) -> list[dict[str, str]]:
        ports = []
        for p in list_ports.comports():
            if (p.description or "").strip().lower() == "n/a" and p.device.startswith("/dev/ttyS"):
                continue
            ports.append(
                {
                    "device": p.device,
                    "description": p.description or p.device,
                    "hwid": p.hwid or "",
                }
            )
        return ports

    def connect(self, port: str, baudrate: int = 115200) -> dict[str, Any]:
        self.disconnect()
        if port.upper() in ("SIM", "SIM_UNO", "SIM_ESP32"):
            self.simulated = True
            self.sim_board = "esp32_devkit_v1" if "ESP32" in port.upper() else "arduino_uno_r3"
            self.port = port.upper()
            self._sim_start = time.time()
            return self.get_snapshot()

        ser = serial.Serial(port=port, baudrate=baudrate, timeout=1.0)
        self._ser = ser
        self.port = port
        self.baudrate = baudrate
        self.simulated = False
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()
        return self.get_snapshot()

    def disconnect(self) -> dict[str, Any]:
        self._stop_event.set()
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None
        self.port = None
        self.simulated = False
        with self._lock:
            self._latest = {
                "connected": False,
                "simulated": False,
                "port": None,
                "board": None,
                "analog_volts": {},
                "digital": {},
                "i2c": [],
                "updated_at": time.time(),
            }
        return dict(self._latest)

    def _reader_loop(self) -> None:
        while not self._stop_event.is_set() and self._ser is not None:
            try:
                raw_line = self._ser.readline().decode("utf-8", errors="ignore").strip()
                if not raw_line or not raw_line.startswith("{"):
                    continue
                parsed = json.loads(raw_line)
                with self._lock:
                    self._latest = {
                        "connected": True,
                        "simulated": False,
                        "port": self.port,
                        "board": parsed.get("board", "arduino_uno_r3"),
                        "analog_volts": parsed.get("analog_volts", {}),
                        "digital": parsed.get("digital", {}),
                        "i2c": parsed.get("i2c", []),
                        "updated_at": time.time(),
                    }
            except Exception:
                time.sleep(0.1)

    def get_snapshot(self) -> dict[str, Any]:
        if self.simulated:
            t = time.time() - self._sim_start
            vref = 3.30 if self.sim_board == "esp32_devkit_v1" else 5.00
            # Smooth potentiometer wave on channel 0 + photoresistor ripple on channel 1
            ch0 = round((0.5 + 0.46 * math.sin(t * 1.1)) * vref, 2)
            ch1 = round((0.35 + 0.15 * math.cos(t * 0.45)) * vref, 2)
            if self.sim_board == "esp32_devkit_v1":
                analog = {"G34": ch0, "G35": ch1, "G32": 0.02, "G33": 0.01}
                digital = {"G4": 1 if int(t) % 2 == 0 else 0, "G5": 1, "G18": 0, "G25": 1 if ch0 > 1.65 else 0}
            else:
                analog = {"A0": ch0, "A1": ch1, "A2": 0.25, "A3": 0.00, "A4": vref, "A5": vref}
                digital = {"D2": 1, "D7": 0, "D8": 1 if int(t) % 3 == 0 else 0, "D9": 1 if ch0 > 2.5 else 0}
            return {
                "connected": True,
                "simulated": True,
                "port": self.port,
                "board": self.sim_board,
                "analog_volts": analog,
                "digital": digital,
                "i2c": ["0x27"],
                "updated_at": time.time(),
            }

        with self._lock:
            return dict(self._latest)


SERIAL_BRIDGE = SerialTelemetryBridge()
