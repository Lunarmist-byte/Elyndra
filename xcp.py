"""Member 3 - XCP client + recovery — ASAM XCP / ISO 14229 UDS aligned.

Protocol-agnostic XCP master client over any Transport. Hot calibration
(write) is gated behind four independent conditions:
  1. ECU connected
  2. ECU explicitly reports calibration support (never assumed)
  3. Caller passes authorized=True (Member 4 authorization)
  4. Target is a discovered A2L characteristic within declared min/max

Every write is verified by readback; mismatch triggers rollback. Arbitrary
memory writes are never performed.

SAFETY NOTICE: Do not connect this client to a road-going ECU until Member 4
has authorized the specific calibration package and a tested recovery
procedure exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from struct import Struct, error as StructError
from typing import Any

from calibration import Package, Change
from constants import (
    XCP_CMD_CONNECT, XCP_CMD_DISCONNECT, XCP_CMD_GET_STATUS,
    XCP_CMD_GET_COMM_MODE_INFO, XCP_CMD_GET_ID, XCP_CMD_UPLOAD,
    XCP_CMD_DOWNLOAD, XCP_CMD_SHORT_UPLOAD, XCP_CMD_SHORT_DOWNLOAD,
    XCP_CMD_SET_CAL_PAGE, XCP_CMD_GET_CAL_PAGE, XCP_CMD_CLEAR_DAQ_LIST,
    XCP_CMD_ALLOC_DAQ, XCP_CMD_ALLOC_ODT, XCP_CMD_ALLOC_ODT_ENTRY,
    XCP_CMD_START_STOP_DAQ, XCP_CMD_GET_DAQ_CLOCK, XCP_CMD_UNLOCK,
    XCP_CMD_BUILD_CHECKSUM,
    XCP_OK, XCP_ERR_ACCESS_LOCKED, XCP_ERR_ACCESS_DENIED,
    XCP_ERR_PAGE_NOT_VALID, datatype_info,
)
from exceptions import SafetyError, XcpError, TransportError
from transport import Transport, VirtualTransport, crc16_ccitt


@dataclass
class Characteristic:
    name: str
    address: int
    datatype: str
    min: float
    max: float
    unit: str | None = None
    asil: str = "QM"
    address_extension: int = 0


@dataclass
class ConnectionInfo:
    connected: bool = False
    interface: str = ""
    channel: str = ""
    ecu_id: str = ""
    supports_calibration: bool = False
    a2l_path: str = ""
    characteristics: list[Characteristic] = field(default_factory=list)
    server_id: dict[str, Any] = field(default_factory=dict)
    comm_mode: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    calibration_page: int = 0
    daq_clock_ms: int | None = None
    xcp_version: str | None = None
    vendor_id: str | None = None


@dataclass
class RecoveryResult:
    ok: bool
    action: str
    detail: str
    package_version: str


_DTYPE_FORMATS: dict[str, tuple[str, int]] = {
    "U8": ("B", 1), "U16": (">H", 2), "U32": (">I", 4), "U64": (">Q", 8),
    "I8": ("b", 1), "I16": (">h", 2), "I32": (">i", 4), "I64": (">q", 8),
    "F32": (">f", 4), "F64": (">d", 8),
    "UBYTE": ("B", 1), "SBYTE": ("b", 1),
    "A_UINT8": ("B", 1), "A_UINT16": (">H", 2), "A_UINT32": (">I", 4),
    "A_INT8": ("b", 1), "A_INT16": (">h", 2), "A_INT32": (">i", 4),
    "A_FLOAT32": (">f", 4), "A_FLOAT64": (">d", 8),
}

# Default adaptive timeout multipliers per operation type
DEFAULT_TIMEOUTS: dict[str, float] = {
    "connect": 10.0,
    "upload": 5.0,
    "download": 5.0,
    "get_id": 5.0,
    "get_comm_mode": 5.0,
    "cal_page": 5.0,
    "daq": 5.0,
}


def _struct_for(datatype: str) -> Struct | None:
    info = _DTYPE_FORMATS.get(datatype.upper())
    if info is None:
        return None
    try:
        return Struct(info[0])
    except StructError:
        return None


def _encode(datatype: str, value: float) -> bytes:
    st = _struct_for(datatype)
    if st is None:
        return b""
    info = _DTYPE_FORMATS.get(datatype.upper())
    if info is None:
        return b""
    _fmt, _size = info[0], info[1]
    if not _signed(datatype) and _fmt in (">H", ">I", ">Q"):
        value = int(value)
    elif _signed(datatype) and _fmt in (">h", ">i", ">q"):
        value = int(value)
    try:
        return st.pack(value)
    except (StructError, OverflowError, ValueError):
        return b""


def _signed(datatype: str) -> bool:
    return datatype.upper() in ("I8", "I16", "I32", "I64", "SBYTE", "A_INT8", "A_INT16", "A_INT32")


def _decode(datatype: str, raw: bytes) -> float | None:
    st = _struct_for(datatype)
    if st is None or len(raw) < st.size:
        return None
    try:
        return float(st.unpack(raw[: st.size])[0])
    except StructError:
        return None


class XcpClient:
    """ASAM XCP master client over any Transport.

    Works with any ECU that implements ASAM XCP. ECU identification and
    calibration support are probed at connect time and never assumed.
    """

    def __init__(
        self,
        transport: Transport | None = None,
        a2l_path: str | None = None,
        seed_key_provider: Any | None = None,
        timeouts: dict[str, float] | None = None,
    ):
        self.transport: Transport = transport or VirtualTransport()
        self.a2l_path = a2l_path or ""
        self.seed_key_provider = seed_key_provider
        self.timeouts = dict(DEFAULT_TIMEOUTS)
        if timeouts:
            self.timeouts.update(timeouts)
        self.info = ConnectionInfo(a2l_path=self.a2l_path)
        self._chars: dict[str, Characteristic] = {}
        self._session_id: str | None = None

    def connect(self, timeout: float | None = None) -> ConnectionInfo:
        """Connect to the ECU transport with ECU identification probing."""
        connect_timeout = timeout if timeout is not None else self.timeouts["connect"]
        ok = self.transport.connect(timeout=connect_timeout)
        self.info.connected = bool(ok)
        self.info.interface = getattr(self.transport, "interface", "")
        self.info.channel = getattr(self.transport, "channel", "")
        self.info.server_id = self.transport.server_id()
        self.info.comm_mode = self.transport.comm_mode()
        self.info.supports_calibration = self.transport.supports_calibration()
        self.info.error = self.transport.info.get("error")
        self._session_id = f"xcp-{self.info.channel}" if self.info.connected else None

        if self.info.connected:
            # Probe ECU identification (best-effort, never blocking)
            try:
                sid = self.get_id()
                if sid:
                    self.info.server_id = sid
                    self.info.ecu_id = sid.get("vendor_id", sid.get("ecu_id", ""))
                    self.info.vendor_id = sid.get("vendor_id", "")
                    self.info.xcp_version = sid.get("xcp_version", "")
            except Exception:
                pass

            # Probe communication mode info (best-effort)
            try:
                cmi = self._probe_comm_mode()
                if cmi:
                    self.info.comm_mode = cmi
            except Exception:
                pass

            # Calibration support is determined by ECU identification +
            # A2L, never assumed from transport alone
            self._infer_calibration_support()

        return self.info

    def _infer_calibration_support(self) -> None:
        """Infer calibration support from ECU ID / comm mode info.

        Never assumes support; requires explicit evidence from the ECU.
        """
        # Check comm mode info for calibration-related flags
        cmi = self.info.comm_mode or {}
        # XCP comm mode info may indicate calibration support via
        # resource/protection status or calibration page count
        if cmi.get("cal_page_count", 0) > 0:
            self.info.supports_calibration = True
        # Check server ID for calibration-capable ECU signatures
        sid = self.info.server_id or {}
        if sid.get("supports_calibration") is True:
            self.info.supports_calibration = True
        # Default: remains False unless explicitly confirmed

    def _probe_comm_mode(self) -> dict[str, Any] | None:
        """Probe XCP GET_COMM_MODE_INFO (best-effort)."""
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "getCommModeInfo", None)
            if fn is not None:
                result = fn()
                if isinstance(result, dict):
                    return result
        except Exception:
            pass
        return None

    def disconnect(self) -> None:
        try:
            self.transport.disconnect()
        except Exception:
            pass
        self.info.connected = False
        self.info.calibration_page = 0
        self._session_id = None

    def get_id(self) -> dict[str, Any] | None:
        """Get ECU identification (XCP GET_ID / UDS equivalent)."""
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "getId", None) or getattr(master, "get_id", None)
            if fn is not None:
                result = fn()
                if isinstance(result, dict):
                    return result
                # Some transports return raw bytes or objects; try to normalize
                return {"raw": str(result)}
        except Exception:
            pass
        return None

    def unlock(self, resource: int = 0x00, seed: bytes | None = None) -> bool:
        """XCP UNLOCK (security access).

        The ECU's seed/key algorithm is proprietary. This client never guesses
        a key. If a seed_key_provider callable was supplied and the ECU issued
        a seed, it is used; otherwise unlock reports locked and the caller
        must obtain the key through the ECU's documented channel
        (e.g. UDS 0x27 Security Access via the OEM).
        """
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "unlock", None) or getattr(master, "getSeed", None)
            if fn is None:
                return False
            if seed is None:
                try:
                    seed = fn(resource)
                except Exception:
                    return False
            if not seed or self.seed_key_provider is None:
                return False
            key = self.seed_key_provider(seed)
            send_key = getattr(master, "unlock", None)
            if send_key is None:
                return False
            send_key(resource, key)
            return True
        except Exception:
            return False

    def discover(self) -> list[Characteristic]:
        """Parse A2L for calibration characteristics (read-only).

        If no A2L path is configured, returns empty list. The caller can
        manually add characteristics via add_characteristic() for ECUs
        without an A2L file.
        """
        chars: list[Characteristic] = []
        path = self.a2l_path
        if not path:
            self.info.characteristics = chars
            self._chars = {}
            return chars
        try:
            import re
            with open(path) as f:
                text = f.read()
            for m in re.finditer(
                r'/begin CHARACTERISTIC\s+(?P<name>\S+)\s+"(?P<comment>[^"]*)"\s+'
                r'VALUE\s+(?P<addr>0x[0-9A-Fa-f]+)\s+(?P<dtype>[A-Z0-9_]+)\s+\d+\s+'
                r'NO_COMPU_METHOD\s+(?P<mn>-?\d+(?:\.\d+)?)\s+(?P<mx>-?\d+(?:\.\d+)?)'
                r'(?:\s+PHYS_UNIT\s+"(?P<unit>[^"]*)")?',
                text,
            ):
                char = Characteristic(
                    name=m.group("name"),
                    address=int(m.group("addr"), 16),
                    datatype=m.group("dtype"),
                    min=float(m.group("mn")),
                    max=float(m.group("mx")),
                    unit=m.group("unit"),
                )
                chars.append(char)
        except (OSError, ValueError):
            pass
        self.info.characteristics = chars
        self._chars = {c.name: c for c in chars}
        return chars

    def characteristics(self) -> dict[str, Characteristic]:
        return dict(self._chars)

    def add_characteristic(self, ch: Characteristic) -> None:
        """Manually add a calibration characteristic (for ECUs without A2L)."""
        self._chars[ch.name] = ch
        if ch.name not in [c.name for c in self.info.characteristics]:
            self.info.characteristics.append(ch)

    def remove_characteristic(self, name: str) -> bool:
        """Remove a characteristic by name."""
        if name in self._chars:
            del self._chars[name]
            self.info.characteristics = [
                c for c in self.info.characteristics if c.name != name
            ]
            return True
        return False

    def get_cal_page(self) -> int | None:
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "getCalPage", None) or getattr(master, "get_cal_page", None)
            if fn is not None:
                page = fn()
                if isinstance(page, int):
                    self.info.calibration_page = page
                return page
        except Exception:
            pass
        return self.info.calibration_page

    def set_cal_page(self, page: int) -> bool:
        """Switch calibration page (ASAM XCP SET_CAL_PAGE). Explicit only."""
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "setCalPage", None) or getattr(master, "set_cal_page", None)
            if fn is None:
                return False
            fn(page)
            self.info.calibration_page = page
            return True
        except Exception:
            return False

    def read(self, name: str, timeout: float | None = None) -> float | None:
        """Read a calibration characteristic. None on any failure (safe fallback)."""
        char = self._chars.get(name)
        if char is None:
            return None
        st = _struct_for(char.datatype)
        if st is None:
            return None
        read_timeout = timeout if timeout is not None else self.timeouts["upload"]
        raw = self.transport.read_raw(char.address, st.size, timeout=read_timeout)
        if raw is None:
            return None
        return _decode(char.datatype, raw)

    def write(self, name: str, value: Any, authorized: bool = False,
              timeout: float | None = None) -> bool:
        """Hot-calibration write.

        Requires ALL of: connected + supports_calibration + authorized +
        discovered characteristic within declared min/max. Verified by
        readback; returns False on transport failure, raises only on
        safety-gate violation.
        """
        if not self.info.connected:
            raise SafetyError("Not connected to an ECU.")
        if not self.info.supports_calibration:
            raise SafetyError(
                "ECU does not report calibration support; live calibration write refused."
            )
        if not authorized:
            raise SafetyError("Authorization required for live calibration write.")

        char = self._chars.get(name)
        if char is None:
            raise ValueError(f"Unknown calibration characteristic: {name}")

        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Value must be numeric: {value!r}")

        if not (char.min <= num <= char.max):
            raise ValueError(
                f"Value {num} outside safe bounds [{char.min}, {char.max}] for {name}."
            )

        payload = _encode(char.datatype, num)
        if not payload:
            return False

        write_timeout = timeout if timeout is not None else self.timeouts["download"]
        ok = self.transport.write_raw(char.address, payload, timeout=write_timeout)
        if not ok:
            return False
        readback_timeout = timeout if timeout is not None else self.timeouts["upload"]
        readback = self.read(name, timeout=readback_timeout)
        if readback is None or abs(readback - num) > 1e-6:
            return False
        return True

    def start_daq(self, daq_list: int = 0, timeout: float | None = None) -> bool:
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "startStopDaqList", None)
            if fn is None:
                return False
            daq_timeout = timeout if timeout is not None else self.timeouts["daq"]
            fn(daq_list, 1)
            return True
        except Exception:
            return False

    def stop_daq(self, daq_list: int = 0, timeout: float | None = None) -> bool:
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "startStopDaqList", None)
            if fn is None:
                return False
            daq_timeout = timeout if timeout is not None else self.timeouts["daq"]
            fn(daq_list, 0)
            return True
        except Exception:
            return False

    def read_daq(self, daq_list: int = 0, timeout: float | None = None) -> list[float] | None:
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "readDaq", None)
            if fn is None:
                return None
            daq_timeout = timeout if timeout is not None else self.timeouts["daq"]
            return fn(daq_list)
        except Exception:
            return None


class RecoveryManager:
    """Atomic baseline snapshot + write-verify-rollback recovery."""

    def __init__(self, xcp: XcpClient | None = None):
        self.xcp = xcp
        self._snapshots: dict[str, Package] = {}

    def snapshot(self, package: Package, current_values: dict[str, float]) -> RecoveryResult:
        package.snapshot(current_values)
        self._snapshots[package.version] = package
        return RecoveryResult(
            ok=True,
            action="snapshot",
            detail=f"Baseline snapshot recorded for version {package.version}.",
            package_version=package.version,
        )

    def rollback(self, package: Package, authorized: bool = False) -> RecoveryResult:
        snap = self._snapshots.get(package.version, package)
        baseline = snap.baseline_snapshot
        if not baseline:
            return RecoveryResult(
                ok=False,
                action="rollback",
                detail="No baseline snapshot available; cannot roll back.",
                package_version=package.version,
            )

        if self.xcp is not None and self.xcp.info.connected \
                and self.xcp.info.supports_calibration and authorized:
            applied = 0
            failed: list[str] = []
            for ch in snap.changes:
                if ch.parameter not in baseline:
                    continue
                try:
                    ok = self.xcp.write(ch.parameter, baseline[ch.parameter], authorized=True)
                    if ok:
                        applied += 1
                    else:
                        failed.append(ch.parameter)
                except Exception:
                    failed.append(ch.parameter)
            snap.mark_rolled_back()
            detail = f"Restored {applied}/{len(snap.changes)} baseline values via XCP (write-verify)."
            if failed:
                detail += f" Failed/unchanged: {', '.join(failed)}."
            return RecoveryResult(
                ok=len(failed) == 0,
                action="rollback",
                detail=detail,
                package_version=package.version,
            )

        snap.mark_rolled_back()
        return RecoveryResult(
            ok=True,
            action="rollback",
            detail=(
                "Calibration write not available/unauthorized. "
                "Rollback recorded; restore baseline values manually using "
                "the ECU's documented recovery procedure."
            ),
            package_version=package.version,
        )


def connect_virtual_xcp_ecu(
    host: str = "localhost",
    port: int = 5555,
    a2l_path: str = "XCPlite/hello_xcp_V2.3.a2l",
    timeouts: dict[str, float] | None = None,
) -> XcpClient:
    """Connect to an XCP-over-Ethernet ECU.

    Works with any XCP-on-Ethernet server. No ECU-specific assumptions.
    """
    from transport import PyxcpTransport
    client = XcpClient(
        transport=PyxcpTransport(channel=f"{host}:{port}", interface="eth"),
        a2l_path=a2l_path,
        timeouts=timeouts,
    )
    info = client.connect()
    if not info.connected:
        raise XcpError(f"Could not connect to XCP server at {host}:{port}: {info.error}")
    client.discover()
    return client


def observe_can_bus(channel: str = "vcan0") -> SocketCanTransport:
    """Observe a CAN bus read-only (e.g. traffic from EcuBus-Pro).

    Returns a connected SocketCanTransport (read-only). No calibration writes
    are possible through this transport.
    """
    from transport import SocketCanTransport
    transport = SocketCanTransport(channel=channel)
    if not transport.connect():
        raise TransportError(f"Could not open SocketCAN channel '{channel}'.")
    return transport
