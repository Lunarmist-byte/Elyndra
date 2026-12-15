"""Member 3 XCP client + recovery — protocol-agnostic, safe-fallback design.

The client works with any `transport.Transport` implementation (pyxcp CAN/Ethernet,
SocketCAN, Virtual/mock). It never assumes hot-calibration support and never
performs arbitrary memory writes: a write targets only a discovered A2L
characteristic, only within its declared min/max, only when the ECU reports
calibration support AND the caller passes authorized=True.

Reads are best-effort and never crash: transport errors return None.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from struct import pack, unpack, error as StructError
from typing import Any

from calibration import Package
from transport import Transport, VirtualTransport


@dataclass
class Characteristic:
    name: str
    address: int
    datatype: str
    min: float
    max: float
    unit: str | None = None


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


@dataclass
class RecoveryResult:
    ok: bool
    action: str  # snapshot | rollback | skipped
    detail: str
    package_version: str


# A2L datatype -> (struct format, size). Big-endian (MSB_LAST) is common in A2L.
_DTYPE_FORMATS = {
    "U8": ("B", 1), "U16": (">H", 2), "U32": (">I", 4), "U64": (">Q", 8),
    "I8": ("b", 1), "I16": (">h", 2), "I32": (">i", 4), "I64": (">q", 8),
    "F32": (">f", 4), "F64": (">d", 8),
}


def _encode(datatype: str, value: float) -> bytes:
    fmt, size = _DTYPE_FORMATS.get(datatype, ("", 0))
    if not fmt:
        # Unknown datatype: fall back to raw 4-byte float if it fits.
        try:
            return pack(">f", float(value))[:size or 4]
        except Exception:
            return b""
    try:
        return pack(fmt, value)
    except (StructError, OverflowError, ValueError):
        return b""


def _decode(datatype: str, raw: bytes) -> float | None:
    fmt, size = _DTYPE_FORMATS.get(datatype, ("", 0))
    if not fmt or len(raw) < size:
        return None
    try:
        return float(unpack(fmt, raw[:size])[0])
    except StructError:
        return None


class XcpClient:
    """Protocol-agnostic XCP master client over any Transport."""

    def __init__(self, transport: Transport | None = None,
                 a2l_path: str | None = None):
        # Default to an offline virtual transport so the client is usable
        # without any hardware or libraries.
        self.transport: Transport = transport or VirtualTransport()
        self.a2l_path = a2l_path or ""
        self.info = ConnectionInfo()
        self._chars: dict[str, Characteristic] = {}

    # -- connection ---------------------------------------------------------

    def connect(self) -> ConnectionInfo:
        ok = self.transport.connect()
        self.info.connected = ok
        self.info.interface = getattr(self.transport, "interface", "")
        self.info.channel = getattr(self.transport, "channel", "")
        self.info.server_id = self.transport.server_id()
        self.info.comm_mode = self.transport.comm_mode()
        self.info.supports_calibration = self.transport.supports_calibration()
        self.info.error = self.transport.info.get("error")
        return self.info

    def disconnect(self) -> None:
        try:
            self.transport.disconnect()
        except Exception:
            pass
        self.info.connected = False

    # -- calibration discovery ----------------------------------------------

    def discover(self) -> list[Characteristic]:
        """Parse A2L for calibration characteristics (read-only)."""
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
            pass  # best-effort
        self.info.characteristics = chars
        self._chars = {c.name: c for c in chars}
        return chars

    def characteristics(self) -> dict[str, Characteristic]:
        return dict(self._chars)

    # -- read / guarded write ----------------------------------------------

    def read(self, name: str) -> float | None:
        """Read a calibration characteristic. None on any failure (safe fallback)."""
        char = self._chars.get(name)
        if char is None:
            return None
        raw = self.transport.read_raw(char.address, _DTYPE_FORMATS.get(char.datatype, ("", 0))[1] or 4)
        if raw is None:
            return None
        return _decode(char.datatype, raw)

    def write(self, name: str, value: Any, authorized: bool = False) -> bool:
        """Hot-calibration write.

        Requires: connected ECU + supports_calibration + authorized=True.
        Targets only a discovered A2L characteristic within declared min/max.
        Returns False on transport failure; raises only on safety-gate violation.
        """
        if not self.info.connected:
            raise RuntimeError("Not connected to an ECU.")
        if not self.info.supports_calibration:
            raise RuntimeError(
                "ECU does not report calibration support; live calibration write refused.")
        if not authorized:
            raise RuntimeError("Authorization required for live calibration write.")

        char = self._chars.get(name)
        if char is None:
            raise ValueError(f"Unknown calibration characteristic: {name}")

        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Value must be numeric: {value!r}")

        if not (char.min <= num <= char.max):
            raise ValueError(
                f"Value {num} outside safe bounds [{char.min}, {char.max}] for {name}.")

        payload = _encode(char.datatype, num)
        if not payload:
            return False
        return self.transport.write_raw(char.address, payload)


class RecoveryManager:
    """Baseline snapshot + rollback/recovery procedure."""

    def __init__(self, xcp: XcpClient | None = None):
        self.xcp = xcp
        self._snapshots: dict[str, Package] = {}

    def snapshot(self, package: Package,
                 current_values: dict[str, float]) -> RecoveryResult:
        package.snapshot(current_values)
        self._snapshots[package.version] = package
        return RecoveryResult(
            ok=True, action="snapshot",
            detail=f"Baseline snapshot recorded for version {package.version}.",
            package_version=package.version,
        )

    def rollback(self, package: Package, authorized: bool = False) -> RecoveryResult:
        snap = self._snapshots.get(package.version, package)
        baseline = snap.baseline_snapshot
        if not baseline:
            return RecoveryResult(
                ok=False, action="rollback",
                detail="No baseline snapshot available; cannot roll back.",
                package_version=package.version,
            )

        if (self.xcp is not None and self.xcp.info.connected
                and self.xcp.info.supports_calibration and authorized):
            applied = 0
            for ch in snap.changes:
                if ch.parameter in baseline:
                    try:
                        if self.xcp.write(ch.parameter, baseline[ch.parameter],
                                          authorized=True):
                            applied += 1
                    except Exception:
                        pass
            snap.mark_rolled_back()
            return RecoveryResult(
                ok=applied == len(snap.changes), action="rollback",
                detail=f"Restored {applied}/{len(snap.changes)} baseline values via XCP.",
                package_version=package.version,
            )

        # Fallback: record rollback intent; operator restores via the ECU's
        # documented recovery procedure (e.g. reload last known-good page).
        snap.mark_rolled_back()
        return RecoveryResult(
            ok=True, action="rollback",
            detail=("Calibration write not available/unauthorized. "
                    "Rollback recorded; restore baseline values manually using the "
                    "ECU's documented recovery procedure."),
            package_version=package.version,
        )
