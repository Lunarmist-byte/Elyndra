"""Member 3 - Transport layer — protocol-agnostic ECU bus abstraction.

Defines a minimal transport interface so Member 3 works over any bus/protocol
(XCP-over-CAN, XCP-over-Ethernet, SocketCAN, virtual/mock) without hard
dependencies on any single library. Every concrete transport degrades
gracefully: connect failures and I/O errors return safe defaults rather than
crashing.

SAFETY NOTICE: This module abstracts bus access only. It does NOT authorize
any live ECU write.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from threading import Thread
import struct


class TransportError(Exception):
    """Raised for unrecoverable transport misuse."""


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
    """Run func(*args, **kwargs) in a thread with a hard timeout.

    Prevents blocking socket calls from hanging indefinitely when an ECU
    does not respond.
    """
    kwargs = kwargs or {}
    result_holder: list[Any] = []
    exc_holder: list[BaseException] = []

    def _target() -> None:
        try:
            result_holder.append(func(*args, **kwargs))
        except BaseException as exc:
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

    @abstractmethod
    def connect(self, timeout: float = 5.0) -> bool:
        ...

    @abstractmethod
    def disconnect(self) -> None:
        ...

    def is_connected(self) -> bool:
        return self._connected

    @abstractmethod
    def read_raw(self, address: int, size: int, timeout: float = 5.0) -> bytes | None:
        ...

    @abstractmethod
    def write_raw(self, address: int, data: bytes, timeout: float = 5.0) -> bool:
        ...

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


class VirtualTransport(Transport):
    """In-memory ECU simulation. No hardware or libraries required.

    Calibration support is opt-in. All reads/writes target a configurable
    address map. Useful for offline validation, CI, and bench simulation.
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

    def connect(self, timeout: float = 5.0) -> bool:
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


class PyxcpTransport(Transport):
    """XCP client transport backed by pyxcp (Master over Can/Eth).

    Degrades gracefully if pyxcp is missing or the bus cannot be opened.
    The config object is built generically; ECU-specific parameters (baud
    rate, CAN IDs, etc.) must come from the target's A2L / documentation.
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

    def connect(self, timeout: float = 5.0) -> bool:
        try:
            from pyxcp import Master  # type: ignore
        except ImportError:
            self.info["error"] = "pyxcp not installed"
            return False

        try:
            if self.interface == "can":
                transport_name = "can"
                cfg = self._build_can_config()
            elif self.interface == "eth":
                transport_name = "eth"
                cfg = self._build_eth_config(timeout)
            else:
                self.info["error"] = f"unsupported interface {self.interface}"
                return False

            self._master = Master(transport_name=transport_name, config=cfg)
            self._master.transport.connect()
            _run_with_timeout(self._master.connect, timeout=timeout)
            self._connected = True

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
            self.info["supports_calibration"] = bool(
                self.info.get("supports_calibration", False)
            )
            return True
        except Exception as exc:
            self._connected = False
            self._master = None
            self.info["error"] = str(exc)
            return False

    def _build_can_config(self) -> Any:
        """Build a generic CAN config for pyxcp.

        Concrete ECU settings (baud rate, CAN IDs) must come from the
        target's A2L / documentation. This provides sensible defaults.
        """
        from types import SimpleNamespace

        cfg = SimpleNamespace()
        cfg.can = SimpleNamespace()
        cfg.can.can_id_master = 1
        cfg.can.can_id_slave = 2
        cfg.can.interface = kwargs_get(self, "can_interface", "MockCanInterface")
        cfg.can.channel = self.channel or "vcan0"
        cfg.can.use_default_listener = False
        cfg.can.fd = False
        cfg.can.max_dlc_required = False
        cfg.can.padding_value = 0
        cfg.can.timeout = 1.0
        cfg.create_daq_timestamps = False
        cfg.alignment = 1
        cfg.general = SimpleNamespace()
        cfg.general.disable_error_handling = False
        cfg.general.stim_support = False
        cfg.transport = cfg
        return cfg

    def _build_eth_config(self, timeout: float) -> Any:
        """Build a generic Ethernet config for pyxcp.

        Host and port come from the channel string (host:port).
        """
        from types import SimpleNamespace

        host, port = self.channel.split(":")
        eth_cfg = SimpleNamespace()
        eth_cfg.host = host
        eth_cfg.port = int(port)
        eth_cfg.protocol = "UDP"
        eth_cfg.ipv6 = False
        eth_cfg.tcp_nodelay = False
        eth_cfg.bind_to_address = ""
        eth_cfg.bind_to_port = 0
        eth_cfg.iocp_buffer_size = None
        eth_cfg.iocp_receive_queue_depth = None
        eth_cfg.ptp_timestamping = False

        cfg = SimpleNamespace()
        cfg.eth = eth_cfg
        cfg.create_daq_timestamps = False
        cfg.alignment = 1
        cfg.timeout = timeout
        cfg.general = SimpleNamespace()
        cfg.general.disable_error_handling = False
        cfg.general.stim_support = False
        cfg.general.connect_retries = 3
        cfg.general.seed_n_key_dll = None
        cfg.general.seed_n_key_function = None
        cfg.general.seed_n_key_dll_same_bit_width = False
        cfg.general.checksum_dll = None
        cfg.general.checksum_dll_same_bit_width = False
        cfg.general.disconnect_response_optional = False
        cfg.transport = cfg
        return cfg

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
            return _run_with_timeout(upload, args=(size, address), timeout=timeout)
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
            _run_with_timeout(download, args=(address, 0, data), timeout=timeout)
            return True
        except Exception:
            return False


class SocketCanTransport(Transport):
    """Raw SocketCAN transport. Read-only discovery by default."""

    def __init__(self, channel: str = "can0", **kwargs: Any):
        super().__init__(channel=channel, **kwargs)
        self.info = {
            "supports_calibration": False,
            "server_id": {},
            "comm_mode": {},
            "note": "read-only discovery; XCP framing not implemented",
        }
        self._bus: Any = None

    def connect(self, timeout: float = 5.0) -> bool:
        try:
            import can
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
        return None

    def write_raw(self, address: int, data: bytes, timeout: float = 5.0) -> bool:
        return False


def kwargs_get(obj: Any, key: str, default: Any = None) -> Any:
    """Helper to get a kwarg from a Transport's init kwargs."""
    return getattr(obj, "_kwargs", {}).get(key, default)
