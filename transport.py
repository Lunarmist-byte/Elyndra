"""Member 3 transport layer — protocol-agnostic ECU bus abstraction.

Defines a minimal transport interface so Member 3 works over any bus/protocol
(XCP-on-CAN, XCP-on-Ethernet, SocketCAN, UDS, virtual/mock) without hard
dependencies on any single library. Every concrete transport degrades
gracefully: connect failures and I/O errors return safe defaults rather than
crashing. Writes are never assumed safe — authorization and ECU support are
checked at a higher layer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class TransportError(Exception):
    """Raised only for unrecoverable transport misuse (e.g. write while closed)."""


class Transport(ABC):
    """Minimal contract every ECU bus transport must satisfy."""

    def __init__(self, channel: str = "", **kwargs: Any):
        self.channel = channel
        self._connected = False
        self.info: dict[str, Any] = {}

    # -- lifecycle ---------------------------------------------------------

    @abstractmethod
    def connect(self) -> bool:
        """Open the bus. Returns True on success, False on safe failure."""
        ...

    @abstractmethod
    def disconnect(self) -> None:
        ...

    def is_connected(self) -> bool:
        return self._connected

    # -- I/O ---------------------------------------------------------------

    @abstractmethod
    def read_raw(self, address: int, size: int) -> bytes | None:
        """Read `size` bytes at `address`. None on any failure (safe fallback)."""
        ...

    @abstractmethod
    def write_raw(self, address: int, data: bytes) -> bool:
        """Write bytes at `address`. False on any failure (safe fallback)."""
        ...

    # -- capabilities ------------------------------------------------------

    def supports_calibration(self) -> bool:
        """Whether this ECU explicitly supports calibration writes."""
        return bool(self.info.get("supports_calibration", False))

    def server_id(self) -> dict[str, Any]:
        return dict(self.info.get("server_id", {}))

    def comm_mode(self) -> dict[str, Any]:
        return dict(self.info.get("comm_mode", {}))

    # -- context manager ---------------------------------------------------

    def __enter__(self) -> "Transport":
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()


# ========================================================================
# Concrete: Virtual / mock transport (offline-safe, always available)
# ========================================================================

class VirtualTransport(Transport):
    """In-memory ECU simulation. Requires no hardware or libraries.

    Safe default when no real bus is available. Supports read/write of a
    configurable address map. Calibration support is opt-in via
    supports_calibration=True.
    """

    def __init__(self, channel: str = "virtual",
                 memory: dict[int, bytes] | None = None,
                 supports_calibration: bool = False,
                 server_id: dict[str, Any] | None = None):
        super().__init__(channel=channel)
        self._memory: dict[int, bytes] = dict(memory or {})
        self._supports_calibration = supports_calibration
        self.info = {
            "supports_calibration": supports_calibration,
            "server_id": server_id or {},
            "comm_mode": {},
        }

    def connect(self) -> bool:
        self._connected = True
        return True

    def disconnect(self) -> None:
        self._connected = False

    def read_raw(self, address: int, size: int) -> bytes | None:
        if not self._connected:
            return None
        try:
            return bytes(self._memory.get(address, b"\x00")[:size]).ljust(size, b"\x00")
        except Exception:
            return None

    def write_raw(self, address: int, data: bytes) -> bool:
        if not self._connected or not self._supports_calibration:
            return False
        try:
            self._memory[address] = bytes(data)
            return True
        except Exception:
            return False


# ========================================================================
# Concrete: pyxcp transport (XCP over CAN / Ethernet)
# ========================================================================

class PyxcpTransport(Transport):
    """XCP client transport backed by pyxcp (Master over Can/Eth).

    Degrades gracefully if pyxcp is not installed or the bus cannot be opened.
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
                transport = Can(channel=self.channel)
            elif self.interface == "eth":
                from pyxcp import Eth  # type: ignore
                host, port = self.channel.split(":")
                transport = Eth(host=host, port=int(port))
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
            # Hot calibration is never assumed. Default False; caller may set
            # .info["supports_calibration"] = True only after explicit evidence.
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

    def read_raw(self, address: int, size: int) -> bytes | None:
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
            return upload(address, size)
        except Exception:
            return None

    def write_raw(self, address: int, data: bytes) -> bool:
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
            download(address, data)
            return True
        except Exception:
            return False


# ========================================================================
# Concrete: SocketCAN raw transport (read-only discovery on Linux CAN)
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

    def read_raw(self, address: int, size: int) -> bytes | None:
        # Read-only discovery: cannot do targeted memory reads on raw CAN.
        return None

    def write_raw(self, address: int, data: bytes) -> bool:
        # Never write on a raw SocketCAN transport (unsafe, unspecified).
        return False
