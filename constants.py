"""Member 3 - Automotive protocol constants.

Reference standards:
  ASAM XCP (calibration/measurement protocol, XCP-on-CAN / XCP-on-Ethernet)
  ASAM MCD-2 MC / A2L (calibration description file format)
  ISO 14229-1 UDS (diagnostic services; Security Access 0x27)
  ISO 26262 (functional safety; ASIL, safe state, monitoring)
"""

from __future__ import annotations

from struct import Struct as _Struct

# ----------------------------------------------------------------------
# ASAM XCP command IDs
# ----------------------------------------------------------------------
XCP_CMD_CONNECT            = 0xFF
XCP_CMD_DISCONNECT         = 0xFE
XCP_CMD_GET_STATUS         = 0xFD
XCP_CMD_GET_COMM_MODE_INFO = 0xFC
XCP_CMD_GET_ID             = 0xF7
XCP_CMD_UPLOAD             = 0xF0
XCP_CMD_DOWNLOAD           = 0xEF
XCP_CMD_SHORT_UPLOAD       = 0xF1
XCP_CMD_SHORT_DOWNLOAD     = 0xF2
XCP_CMD_SET_CAL_PAGE       = 0xE9
XCP_CMD_GET_CAL_PAGE       = 0xE8
XCP_CMD_CLEAR_DAQ_LIST     = 0xC7
XCP_CMD_ALLOC_DAQ          = 0xC4
XCP_CMD_ALLOC_ODT          = 0xC5
XCP_CMD_ALLOC_ODT_ENTRY    = 0xC6
XCP_CMD_START_STOP_DAQ     = 0xCA
XCP_CMD_GET_DAQ_CLOCK      = 0xC0
XCP_CMD_UNLOCK             = 0xF6
XCP_CMD_SERVICE_REQUEST    = 0xFF
XCP_CMD_BUILD_CHECKSUM     = 0xFA

# ----------------------------------------------------------------------
# XCP response / error codes
# ----------------------------------------------------------------------
XCP_OK         = 0x00
XCP_ERR_CMD_BUSY      = 0x10
XCP_ERR_CMD_UNKNOWN   = 0x11
XCP_ERR_ACCESS_LOCKED = 0x12
XCP_ERR_ACCESS_DENIED = 0x13
XCP_ERR_PAGE_NOT_VALID = 0x20
XCP_ERR_PAGE_NOT_PREP  = 0x21
XCP_ERR_PAGE_NOT_ERASE = 0x22
XCP_ERR_PAGE_PROGRAM   = 0x23
XCP_ERR_SEQUENCE       = 0x24
XCP_ERR_PARAMETER      = 0x31
XCP_ERR_CRC            = 0x41

# ----------------------------------------------------------------------
# ISO 14229 UDS service IDs
# ----------------------------------------------------------------------
UDS_DIAG_SESSION_CONTROL          = 0x10
UDS_ECU_RESET                     = 0x11
UDS_SECURITY_ACCESS               = 0x27
UDS_COMMUNICATION_CONTROL         = 0x28
UDS_REQUEST_DOWNLOAD              = 0x34
UDS_REQUEST_UPLOAD                = 0x35
UDS_TRANSFER_DATA                 = 0x36
UDS_REQUEST_TRANSFER_EXIT         = 0x37
UDS_ROUTINE_CONTROL               = 0x31
UDS_POSITIVE_RESPONSE_SID_OFFSET  = 0x40

UDS_SECURITY_ACCESS_REQUEST_SEED  = 0x01
UDS_SECURITY_ACCESS_SEND_KEY      = 0x02

# ----------------------------------------------------------------------
# Safety / integrity levels (ISO 26262-inspired)
# ----------------------------------------------------------------------
ASIL_A = "ASIL_A"
ASIL_B = "ASIL_B"
ASIL_C = "ASIL_C"
ASIL_D = "ASIL_D"
QM     = "QM"

SAFETY_CLASSES = {ASIL_A, ASIL_B, ASIL_C, ASIL_D, QM}

# ----------------------------------------------------------------------
# A2L datatype -> (struct format, size, signed, min, max)
# Big-endian / MSB_LAST per ASAP2 default unless A2L states otherwise.
# ----------------------------------------------------------------------
_DTYPE_TABLE: dict[str, tuple[str, int, bool, float, float]] = {
    "UBYTE":  (">B", 1, False, 0, 255),
    "U16":    (">H", 2, False, 0, 65535),
    "U32":    (">I", 4, False, 0, 0xFFFFFFFF),
    "U64":    (">Q", 8, False, 0, 0xFFFFFFFFFFFFFFFF),
    "SBYTE":  (">b", 1, True, -128, 127),
    "S16":    (">h", 2, True, -32768, 32767),
    "S32":    (">i", 4, True, -0x80000000, 0x7FFFFFFF),
    "S64":    (">q", 8, True, -0x8000000000000000, 0x7FFFFFFFFFFFFFFF),
    "FLOAT32_IEEE": (">f", 4, False, -3.4028235e38, 3.4028235e38),
    "FLOAT64_IEEE": (">d", 8, False, -1.7976931348623157e308, 1.7976931348623157e308),
    "A_UINT8":  (">B", 1, False, 0, 255),
    "A_UINT16": (">H", 2, False, 0, 65535),
    "A_UINT32": (">I", 4, False, 0, 0xFFFFFFFF),
    "A_INT8":   (">b", 1, True, -128, 127),
    "A_INT16":  (">h", 2, True, -32768, 32767),
    "A_INT32":  (">i", 4, True, -0x80000000, 0x7FFFFFFF),
    "A_FLOAT32": (">f", 4, False, -3.4028235e38, 3.4028235e38),
    "A_FLOAT64": (">d", 8, False, -1.7976931348623157e308, 1.7976931348623157e308),
}

def datatype_info(datatype: str) -> tuple[str, int, bool, float, float] | None:
    return _DTYPE_TABLE.get(datatype.upper())

__all__ = [
    "XCP_CMD_CONNECT", "XCP_CMD_DISCONNECT", "XCP_CMD_GET_STATUS",
    "XCP_CMD_GET_COMM_MODE_INFO", "XCP_CMD_GET_ID", "XCP_CMD_UPLOAD",
    "XCP_CMD_DOWNLOAD", "XCP_CMD_SHORT_UPLOAD", "XCP_CMD_SHORT_DOWNLOAD",
    "XCP_CMD_SET_CAL_PAGE", "XCP_CMD_GET_CAL_PAGE", "XCP_CMD_CLEAR_DAQ_LIST",
    "XCP_CMD_ALLOC_DAQ", "XCP_CMD_ALLOC_ODT", "XCP_CMD_ALLOC_ODT_ENTRY",
    "XCP_CMD_START_STOP_DAQ", "XCP_CMD_GET_DAQ_CLOCK", "XCP_CMD_UNLOCK",
    "XCP_CMD_BUILD_CHECKSUM",
    "XCP_OK", "XCP_ERR_ACCESS_LOCKED", "XCP_ERR_ACCESS_DENIED",
    "XCP_ERR_PAGE_NOT_VALID", "datatype_info",
    "ASIL_A", "ASIL_B", "ASIL_C", "ASIL_D", "QM", "SAFETY_CLASSES",
    "UDS_DIAG_SESSION_CONTROL", "UDS_ECU_RESET", "UDS_SECURITY_ACCESS",
    "UDS_COMMUNICATION_CONTROL", "UDS_REQUEST_DOWNLOAD", "UDS_REQUEST_UPLOAD",
    "UDS_TRANSFER_DATA", "UDS_REQUEST_TRANSFER_EXIT", "UDS_ROUTINE_CONTROL",
    "UDS_POSITIVE_RESPONSE_SID_OFFSET",
    "UDS_SECURITY_ACCESS_REQUEST_SEED", "UDS_SECURITY_ACCESS_SEND_KEY",
]
