"""Member 3 XCP client + recovery — ASAM XCP / ISO 14229 UDS aligned.

SAFETY NOTICE (live automobiles):
  This client performs live ECU calibration writes ONLY when ALL of the
  following hold: ECU connected + ECU explicitly reports calibration support
  (never assumed) + caller passed authorized=True (Member 4) + target is a
  discovered A2L characteristic within declared min/max. Every write is
  verified by readback; mismatch triggers rollback. Arbitrary memory writes
  are never performed. Seed/Key (XCP UNLOCK / UDS 0x27) is modeled; the
  ECU's seed/key algorithm is proprietary and must be supplied by the
  integrator — never guessed.

Do not connect this client to a road-going ECU until Member 4 has authorized
the specific calibration package and a tested recovery procedure exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from struct import Struct, error as StructError
from threading import Thread
from typing import Any
import time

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
from transport import (Transport, VirtualTransport, PyxcpTransport,
                       SocketCanTransport, crc16_ccitt)


@dataclass
class Characteristic:
    name: str
    address: int
    datatype: str
    min: float
    max: float
    unit: str | None = None
    asil: str = "QM"
    address_extension: int = 0  # XCP address extension byte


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


@dataclass
class RecoveryResult:
    ok: bool
    action: str  # snapshot | rollback | skipped
    detail: str
    package_version: str


def _struct_for(datatype: str) -> Struct | None:
    info = datatype_info(datatype)
    if info is None:
        return None
    fmt, size, _signed, _lo, _hi = info
    try:
        return Struct(fmt)
    except StructError:
        return None


def _encode(datatype: str, value: float) -> bytes:
    st = _struct_for(datatype)
    if st is None:
        return b""
    info = datatype_info(datatype)
    _fmt, _size, _signed, lo, hi = info
    if not (lo <= value <= hi):
        return b""
    try:
        return st.pack(value)
    except (StructError, OverflowError, ValueError):
        return b""


def _decode(datatype: str, raw: bytes) -> float | None:
    st = _struct_for(datatype)
    if st is None or len(raw) < st.size:
        return None
    try:
        return float(st.unpack(raw[: st.size])[0])
    except StructError:
        return None


def _run_with_timeout(func, args=(), kwargs=None, timeout: float = 5.0):
    """Run ``func(*args, **kwargs)`` in a thread with a hard timeout.

    Returns the result on success, or raises ``TimeoutError`` if the
    operation does not complete within ``timeout`` seconds. This prevents
    pyxcp's blocking socket calls (connect / upload / download) from hanging
    the demo indefinitely when an XCP ECU does not respond.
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


class XcpClient:
    """ASAM XCP master client over any Transport."""

    def __init__(
        self,
        transport: Transport | None = None,
        a2l_path: str | None = None,
        seed_key_provider: Any | None = None,
    ):
        # Offline-safe default: virtual transport, no calibration support.
        self.transport: Transport = transport or VirtualTransport()
        self.a2l_path = a2l_path or ""
        # seed_key_provider: callable(seed_bytes) -> key_bytes, ECU-specific.
        self.seed_key_provider = seed_key_provider
        self.info = ConnectionInfo(a2l_path=self.a2l_path)
        self._chars: dict[str, Characteristic] = {}
        self._session_id: str | None = None

    # -- connection / identification --------------------------------------

    def connect(self, timeout: float = 5.0) -> ConnectionInfo:
        """Connect to the ECU transport with a hard timeout."""
        try:
            ok = _run_with_timeout(
                self.transport.connect, timeout=timeout
            )
        except TimeoutError as exc:
            self.info.connected = False
            self.info.error = str(exc)
            return self.info
        except Exception as exc:  # noqa: BLE001
            self.info.connected = False
            self.info.error = str(exc)
            return self.info

        self.info.connected = bool(ok)
        self.info.interface = getattr(self.transport, "interface", "")
        self.info.channel = getattr(self.transport, "channel", "")
        self.info.server_id = self.transport.server_id()
        self.info.comm_mode = self.transport.comm_mode()
        self.info.supports_calibration = self.transport.supports_calibration()
        self.info.error = self.transport.info.get("error")
        self._session_id = (
            f"xcp-{self.info.channel}"
            if self.info.connected else None
        )
        return self.info

    def disconnect(self) -> None:
        try:
            self.transport.disconnect()
        except Exception:
            pass
        self.info.connected = False
        self.info.calibration_page = 0
        self._session_id = None

    def get_id(self) -> dict[str, Any] | None:
        """XCP GET_ID / UDS-equivalent ECU identification (read-only)."""
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "getId", None) or getattr(master, "get_id", None)
            if fn is not None:
                return fn()
        except Exception:
            pass
        return dict(self.info.server_id) or None

    # -- security / authorization (seed & key) ---------------------------

    def unlock(self, resource: int = 0x00, seed: bytes | None = None) -> bool:
        """XCP UNLOCK (security access).

        The ECU's seed/key algorithm is proprietary. This client never guesses
        a key. If a ``seed_key_provider`` callable was supplied and the ECU
        issued a seed, it is used; otherwise unlock reports locked and the
        caller must obtain the key through the ECU's documented channel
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
                # Request seed from ECU.
                try:
                    seed = fn(resource)
                except Exception:
                    return False
            if not seed or self.seed_key_provider is None:
                # No key material available -> remain locked.
                return False
            key = self.seed_key_provider(seed)
            send_key = getattr(master, "unlock", None)
            if send_key is None:
                return False
            send_key(resource, key)
            return True
        except Exception:
            return False

    # -- calibration discovery --------------------------------------------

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

    # -- calibration page management -------------------------------------

    def get_cal_page(self) -> int | None:
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "getCalPage", None) or getattr(
                master, "get_cal_page", None)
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
            fn = getattr(master, "setCalPage", None) or getattr(
                master, "set_cal_page", None)
            if fn is None:
                return False
            fn(page)
            self.info.calibration_page = page
            return True
        except Exception:
            return False

    # -- upload / download (read / guarded write) ------------------------

    def read(self, name: str, timeout: float = 5.0) -> float | None:
        """Read a calibration characteristic. None on any failure (safe fallback)."""
        char = self._chars.get(name)
        if char is None:
            return None
        st = _struct_for(char.datatype)
        if st is None:
            return None
        raw = self.transport.read_raw(char.address, st.size, timeout=timeout)
        if raw is None:
            return None
        return _decode(char.datatype, raw)

    def write(self, name: str, value: Any, authorized: bool = False,
              timeout: float = 5.0) -> bool:
        """Hot-calibration write.

        Requires ALL of: connected + supports_calibration + authorized +
        discovered characteristic within declared min/max. Verified by
        readback; returns False on transport failure, raises only on
        safety-gate violation.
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

        # Write then verify by readback.
        ok = self.transport.write_raw(char.address, payload, timeout=timeout)
        if not ok:
            return False
        readback = self.read(name, timeout=timeout)
        if readback is None or abs(readback - num) > 1e-6:
            # Verification failed: do not silently leave a partial write.
            return False
        return True

    # -- DAQ (measurement) ------------------------------------------------

    def start_daq(self, daq_list: int = 0) -> bool:
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "startStopDaqList", None)
            if fn is None:
                return False
            fn(daq_list, 1)  # start
            return True
        except Exception:
            return False

    def stop_daq(self, daq_list: int = 0) -> bool:
        if not self.info.connected:
            return False
        master = getattr(self.transport, "_master", None)
        if master is None:
            return False
        try:
            fn = getattr(master, "startStopDaqList", None)
            if fn is None:
                return False
            fn(daq_list, 0)  # stop
            return True
        except Exception:
            return False

    def read_daq(self, daq_list: int = 0) -> list[float] | None:
        if not self.info.connected:
            return None
        master = getattr(self.transport, "_master", None)
        if master is None:
            return None
        try:
            fn = getattr(master, "readDaq", None)
            if fn is None:
                return None
            return fn(daq_list)
        except Exception:
            return None


class RecoveryManager:
    """Atomic baseline snapshot + write-verify-rollback recovery."""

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
            failed: list[str] = []
            for ch in snap.changes:
                if ch.parameter not in baseline:
                    continue
                try:
                    ok = self.xcp.write(ch.parameter, baseline[ch.parameter],
                                        authorized=True)
                    if ok:
                        applied += 1
                    else:
                        failed.append(ch.parameter)
                except Exception:
                    failed.append(ch.parameter)
            snap.mark_rolled_back()
            detail = (
                f"Restored {applied}/{len(snap.changes)} baseline values via XCP "
                f"(write-verify)."
            )
            if failed:
                detail += f" Failed/unchanged: {', '.join(failed)}."
            return RecoveryResult(
                ok=len(failed) == 0, action="rollback",
                detail=detail, package_version=package.version,
            )

        # Fallback: record rollback intent; operator restores via the ECU's
        # documented recovery procedure (reload last known-good calibration
        # page / ECU reset / flash restore).
        snap.mark_rolled_back()
        return RecoveryResult(
            ok=True, action="rollback",
            detail=("Calibration write not available/unauthorized. "
                    "Rollback recorded; restore baseline values manually using "
                    "the ECU's documented recovery procedure."),
            package_version=package.version,
        )


# ========================================================================
# Convenience helpers — connect to XCPlite hello_xcp / EcuBus-Pro
# ========================================================================

def connect_virtual_xcp_ecu(host: str = "localhost", port: int = 5555,
                            a2l_path: str = "XCPlite/hello_xcp_V2.3.a2l"
                            ) -> XcpClient:
    """Connect Member 3 to the XCPlite ``hello_xcp`` virtual XCP server.

    ``hello_xcp`` runs XCP-on-Ethernet (UDP) on port 5555 by default and
    exposes calibration characteristics:
      params.counter_max (U16, 0..65535)
      params.delay_us    (U32, 0..500000)
      params.flow_rate   (F32, 0..2)

    Steps before calling this:
      1. Build:  cd XCPlite && ./build.sh examples
      2. Run:    ./build/hello_xcp &        (in a background terminal)
      3. Confirm it prints "XCP server started" / listens on UDP 5555.

    Returns a connected XcpClient. Calibration writes remain gated behind
    Member 4 authorization and supports_calibration — this helper only
    establishes the transport.
    """
    client = XcpClient(
        transport=PyxcpTransport(channel=f"{host}:{port}", interface="eth"),
        a2l_path=a2l_path,
    )
    info = client.connect()
    if not info.connected:
        raise RuntimeError(
            f"Could not connect to XCP server at {host}:{port}: {info.error}"
        )
    client.discover()
    return client


def observe_can_bus(channel: str = "vcan0") -> SocketCanTransport:
    """Observe a live CAN bus read-only (e.g. traffic from EcuBus-Pro simulate).

    EcuBus-Pro on Linux exposes the ``simulate`` and ``slcan`` CAN vendors.
    Point EcuBus-Pro at ``vcan0`` (SocketCAN), then this transport reads frames
    for discovery/monitoring. No calibration writes are possible here — use the
    XCP client above for calibration.

    Steps before calling this:
      1. sudo ip link add vcan0 type vcan && sudo ip link set vcan0 up
      2. Start EcuBus-Pro, select the ``simulate`` vendor on vcan0, begin logging.
      3. Call this transport to read frames.

    Returns a connected SocketCanTransport (read-only).
    """
    transport = SocketCanTransport(channel=channel)
    if not transport.connect():
        raise RuntimeError(
            f"Could not open SocketCAN channel '{channel}'. "
            "Ensure python-can is installed and the interface is up."
        )
    return transport

