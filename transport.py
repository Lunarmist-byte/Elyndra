"""Member 3 transport layer — protocol-agnostic ECU bus abstraction.

SAFETY NOTICE (live automobiles):
  This module abstracts bus access only. It does NOT authorize any live ECU
  write. Every transport degrades gracefully (connect/I/O failures return
  safe defaults) and never assumes a write succeeded without readback
  verification at the client layer.

Concrete transports:
  VirtualTransport — in-memory ECU simulation (offline, always available)
  PyxcpTransport   — XCP over CAN / Ethernet via pyxcp (when installed)
  SocketCanTransport — raw SocketCAN read-only discovery (Linux; no writes)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
import struct
from threading import Thread
import time


class TransportError(Exception):
    """Unrecoverable transport misuse (e.g. write while closed)."""


def crc16_ccitt(data: bytes, init: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE used by XCP checksum and some UDS services."""
    crc = init
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc


def _run_with_timeout(func, args=(), kwargs=None, timeout: float = 5.0):
    """Run ``func(*args, **kwargs)`` in a thread with a hard timeout.

    Returns the result on success, or raises ``TimeoutError`` if the
    operation does not complete within ``timeout`` seconds. This prevents
    blocking socket calls from hanging the demo indefinitely when an ECU
    does not respond.
    """
    kwargs = kwargs or {}
    result_holder: list[Any] = []
    exc_holder: list[BaseException] = []

    def _target() -> None:
        try:
            result_holder.append(func(*args, **kwargs))
        except BaseException as exc:  # noqa: BLE001
            exc_holder.append(exc)

    thread = Thread(target=_target, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(
            f"Operation {func.__name__} did not complete within {timeout}s "
            "(ECU may not be responding)."
        )
    if exc_holder:
        raise exc_holder[0]
    return result_holder[0] if result_holder else None


class Transport(ABC):
    """Minimal contract every ECU bus transport must satisfy."""

    def __init__(self, channel: str = "", **kwargs: Any):
        self.channel = channel
        self._connected = False
        self.info: dict[str, Any] = {}

    # -- lifecycle ---------------------------------------------------------
    @abstractmethod
    def connect(self) -> bool:
        ...

    @abstractmethod
    def disconnect(self) -> None:
        ...

    def is_connected(self) -> bool:
        return self._connected

    # -- raw I/O -----------------------------------------------------------
    @abstractmethod
    def read_raw(self, address: int, size: int) -> bytes | None:
        ...

    @abstractmethod
    def write_raw(self, address: int, data: bytes) -> bool:
        ...

    # -- capabilities ------------------------------------------------------
    def supports_calibration(self) -> bool:
        return bool(self.info.get("supports_calibration", False))

    def server_id(self) -> dict[str, Any]:
        return dict(self.info.get("server_id", {}))

    def comm_mode(self) -> dict[str, Any]:
        return dict(self.info.get("comm_mode", {}))

    def __enter__(self) -> "Transport":
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()


# ========================================================================
# Virtual / mock transport — offline-safe default
# ========================================================================

class VirtualTransport(Transport):
    """In-memory ECU simulation. No hardware or libraries required.

    Calibration support is opt-in (supports_calibration=True). All reads /
    writes target a configurable address map. Useful for offline validation,
    CI, and bench simulation before touching a live ECU.
    """

    def __init__(
        self,
        channel: str = "virtual",
        memory: dict[int, bytes] | None = None,
        supports_calibration: bool = False,
        server_id: dict[str, Any] | None = None,
        comm_mode: dict[str, Any] | None = None,
    ):
        super().__init__(channel=channel)
        self._memory: dict[int, bytes] = dict(memory or {})
        self._supports_calibration = supports_calibration
        self.info = {
            "supports_calibration": supports_calibration,
            "server_id": server_id or {},
            "comm_mode": comm_mode or {},
        }

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def read_raw(self, address: int, size: int, timeout: float = 5.0) -> bytes | None:
        if not self._connected:
            return None
        try:
            return bytes(self._memory.get(address, b"\x00")[:size]).ljust(size, b"\x00")
        except Exception:
            return None

    def write_raw(self, address: int, data: bytes, timeout: float = 5.0) -> bool:
        if not self._connected or not self._supports_calibration:
            return False
        try:
            self._memory[address] = bytes(data)
            return True
        except Exception:
            return False


# ========================================================================
# pyxcp transport — XCP over CAN / Ethernet
# ========================================================================

class PyxcpTransport(Transport):
    """XCP client transport backed by pyxcp (Master over Can / Eth).

    Degrades gracefully if pyxcp is missing or the bus cannot be opened.
    """

    def __init__(self, channel: str = "", interface: str = "can", **kwargs: Any):
        super().__init__(channel=channel, **kwargs)
        self.interface = interface
        self._master: Any = None
        self.info = {
            "supports_calibration": False,
            "server_id": {},
            "comm_mode": {},
        }

    def connect(self) -> bool:
        try:
            from pyxcp import Master  # type: ignore
        except ImportError:
            self.info["error"] = "pyxcp not installed"
            return False

        try:
            if self.interface == "can":
                from pyxcp import Can  # type: ignore

                # pyxcp Can(config, policy=None, transport_layer_interface=...)
                # Build a minimal config dict; concrete ECU settings (baud,
                # CAN IDs) must come from the target's A2L / documentation.
                transport = Can(config={})
            elif self.interface == "eth":
                from pyxcp import Eth  # type: ignore
                from pyxcp.config import Eth as EthConfig  # type: ignore

                eth_cfg = EthConfig()
                host, port = self.channel.split(":")
                eth_cfg.host = host
                eth_cfg.port = int(port)
                eth_cfg.protocol = "UDP"
                transport = Eth(config=eth_cfg)
            else:
                self.info["error"] = f"unsupported interface {self.interface}"
                return False

            self._master = Master(transport=transport)
            self._master.connect()
            self._connected = True

            # Probe ECU identification / calibration support (best-effort).
            try:
                sid = self._master.getSlaveID()
                self.info["server_id"] = dict(sid) if sid else {}
            except Exception:
                pass
            try:
                cmi = self._master.getCommModeInfo()
                self.info["comm_mode"] = dict(cmi) if cmi else {}
            except Exception:
                pass
            # Hot calibration is never assumed. Default False. The caller or a
            # higher safety layer sets supports_calibration=True only after
            # explicit ECU evidence (A2L + GET_COMM_MODE_INFO).
            self.info["supports_calibration"] = bool(
                self.info.get("supports_calibration", False)
            )
            return True
        except Exception as exc:
            self._connected = False
            self._master = None
            self.info["error"] = str(exc)
            return False

    def disconnect(self) -> None:
        if self._master is not None and self._connected:
            try:
                self._master.disconnect()
            except Exception:
                pass
        self._connected = False
        self._master = None

    def read_raw(self, address: int, size: int, timeout: float = 5.0) -> bytes | None:
        if not self._connected or self._master is None:
            return None
        upload = getattr(self._master, "shortUpload", None) or getattr(
            self._master, "upload", None)
        if upload is None:
            return None
        try:
            set_mta = getattr(self._master, "setMta", None)
            if set_mta is not None:
                set_mta(address)
            return _run_with_timeout(
                upload, args=(address, size), timeout=timeout
            )
        except Exception:
            return None

    def write_raw(self, address: int, data: bytes, timeout: float = 5.0) -> bool:
        if not self._connected or self._master is None:
            return False
        download = getattr(self._master, "shortDownload", None) or getattr(
            self._master, "download", None)
        if download is None:
            return False
        try:
            set_mta = getattr(self._master, "setMta", None)
            if set_mta is not None:
                set_mta(address)
            _run_with_timeout(
                download, args=(address, data), timeout=timeout
            )
            return True
        except Exception:
            return False


# ========================================================================
# SocketCanTransport — raw SocketCAN read-only discovery (Linux)
# ========================================================================

class SocketCanTransport(Transport):
    """Raw SocketCAN transport. Read-only discovery by default.

    Full XCP-on-CAN framing is intentionally not implemented here; this
    transport exists so Member 3 can observe a live CAN bus without assuming
    write capability. Calibration support defaults to False.
    """

    def __init__(self, channel: str = "can0", **kwargs: Any):
        super().__init__(channel=channel, **kwargs)
        self.info = {
            "supports_calibration": False,
            "server_id": {},
            "comm_mode": {},
            "note": "read-only discovery; XCP framing not implemented",
        }
        self._bus: Any = None

    def connect(self) -> bool:
        try:
            import can  # type: ignore

            self._bus = can.interface.Bus(channel=self.channel, bustype="socketcan")
        except ImportError:
            self.info["error"] = "python-can not installed"
            return False
        except Exception as exc:
            self.info["error"] = str(exc)
            return False
        self._connected = True
        return True

    def disconnect(self) -> None:
        bus = getattr(self, "_bus", None)
        if bus is not None:
            try:
                bus.shutdown()
            except Exception:
                pass
        self._connected = False
        self._bus = None

    def read_raw(self, address: int, size: int, timeout: float = 5.0) -> bytes | None:
        # Read-only discovery: no targeted memory read on raw CAN.
        return None

    def write_raw(self, address: int, data: bytes, timeout: float = 5.0) -> bool:
        # Never write on a raw SocketCAN transport (unsafe, unspecified).
        return False
