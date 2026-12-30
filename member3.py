"""Member 3 - ECU Calibration & Hot Calibration (Python).

Professional-grade implementation of Member 3 deliverables for the Elyndra
AI-assisted ECU diagnostic and calibration system.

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
