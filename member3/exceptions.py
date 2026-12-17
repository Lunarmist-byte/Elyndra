"""Member 3 custom exceptions."""

from __future__ import annotations


class Member3Error(Exception):
    """Base exception for all Member 3 calibration errors."""


class CalibrationError(Member3Error):
    """Raised for calibration data/model errors."""


class SafetyError(Member3Error):
    """Raised when a safety gate violation occurs (bounds, authorization, etc.)."""


class TransportError(Member3Error):
    """Raised for transport-level failures."""


class XcpError(Member3Error):
    """Raised for XCP protocol-level errors."""


class RecoveryError(Member3Error):
    """Raised when recovery/rollback cannot be completed."""


class ConfigurationError(Member3Error):
    """Raised for invalid configuration."""


__all__ = [
    "Member3Error",
    "CalibrationError",
    "SafetyError",
    "TransportError",
    "XcpError",
    "RecoveryError",
    "ConfigurationError",
]
