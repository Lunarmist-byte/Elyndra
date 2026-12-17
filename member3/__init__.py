"""Member 3 — ECU Calibration & Hot Calibration Package.

Professional-grade implementation of Member 3 deliverables for the Elyndra
AI-assisted ECU diagnostic and calibration system.

This package provides:
  * Calibration package data model with versioning, audit trail, and rollback
  * Calibration recommendation engine (fault → bounded candidates)
  * Offline calibration simulation with signal coupling and side-effect detection
  * Protocol-agnostic transport abstraction (virtual, XCP-over-CAN/Ethernet, SocketCAN)
  * ASAM XCP client with guarded write-verify and recovery procedures

SAFETY NOTICE (live automobiles):
  This package performs live ECU calibration writes ONLY when ALL of the
  following hold: ECU connected + ECU explicitly reports calibration support
  (never assumed) + caller passed authorization + target is a discovered A2L
  characteristic within declared min/max. Every write is verified by readback;
  mismatch triggers rollback. Arbitrary memory writes are never performed.

Reference standards:
  ASAM XCP (calibration/measurement protocol)
  ASAM MCD-2 MC / A2L (calibration description format)
  ISO 14229-1 UDS (diagnostic services)
  ISO 26262 (functional safety)
"""

__version__ = "2.0.0"
__author__ = "Member 3 — ECU Calibration, Remapping and Hot Calibration"

from .exceptions import Member3Error
from .calibration import Change, Package, new_version
from .recommend import Engine, Recommendation, Candidate
from .simulate import Simulator, Result as SimResult
from .transport import (
    Transport,
    VirtualTransport,
    PyxcpTransport,
    SocketCanTransport,
    crc16_ccitt,
)
from .xcp import XcpClient, Characteristic, ConnectionInfo, RecoveryManager, RecoveryResult

__all__ = [
    "__version__",
    "Member3Error",
    "Change",
    "Package",
    "new_version",
    "Engine",
    "Recommendation",
    "Candidate",
    "Simulator",
    "SimResult",
    "Transport",
    "VirtualTransport",
    "PyxcpTransport",
    "SocketCanTransport",
    "crc16_ccitt",
    "XcpClient",
    "Characteristic",
    "ConnectionInfo",
    "RecoveryManager",
    "RecoveryResult",
]
