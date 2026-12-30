#!/usr/bin/env python3
"""OBD-II/CAN reader with virtual ECU simulator, SocketCAN interface, or XCPlite/EcuBus-Pro support.

Generalized for any ECU type - safety limits derived from input data or config file.
Version: 3.1 - Fully generalized with data-derived safety limits
"""

import argparse
import json
import struct
import sys
from typing import List, Optional, Tuple, Dict, Any

# ============================================================
# Configuration & Adaptive Defaults
# ============================================================

# Default adaptation factors for data-derived safety limits
# These are multipliers applied to observed maximum values
DEFAULT_ADAPTATION = {
    "rpm": 1.3,        # RPM: 130% of observed max
    "speed": 1.3,      # Speed: 130% of observed max
    "temp": 1.1,       # Temperature: 110% of observed max
    "load": 1.2,       # Load: 120% of observed max
    "default": 1.25,   # Default factor for unknown PIDs
}

# DTC byte decoding per SAE J2012 / ISO 15031-6
DTC_DECODE = {
    (0x0, 0): None,      # padding
    (0x0, 1): "P",       # Powertrain
    (0x1, 0): "C",       # Chassis
    (0x1, 1): "B",       # Body
    (0x3, 0): "U",       # Network
}

# XCP signal definitions for PID decoding
# Based on typical XCP/UDS signal encodings across multiple ECU vendors
# PID 0x0C-0x11 are standard OBD-II PIDs; extended below for ISI/multi-ECU support
XCP_SIGNALS = {
    # Standard OBD-II PIDs
    0x0C: ("Engine RPM", lambda x: round(x / 4)),       # PID 0x0C
    0x0D: ("Vehicle Speed", lambda x: round(x * 3.6 / 256)),  # PID 0x0D
    0x05: ("Coolant Temp", lambda x: round((x - 40) / 256 + (x & 0xFF) / 256.0)),  # PID 0x05
    0x11: ("Throttle Position", lambda x: round(x * 4 / 256)),  # PID 0x11
    # Additional ISI/European mandated PID extensions
    0x01: ("Engine Load", lambda x: round(x / 2.5)),    # % engine load
    0x0A: ("MAF Air Flow", lambda x: round(x / 100)),   # g/s mass air flow
    0x0B: ("Throttle Pedal", lambda x: round(x * 100 / 255)),  # % pedal position
    0x09: ("Battery Voltage", lambda x: round(x / 1000, 2)),  # V battery
    0x0F: ("Accelerator Pedal", lambda x: round(x * 100 / 255)),  # % pedal
    0x14: ("Ambient Air Temp", lambda x: round(x - 40)),  # °C outside temp
    0x1F: ("Fuel Tank Level", lambda x: round(x * 100 / 255)),  # % fuel
}

# No hardcoded safety limits - they are derived from input data or config file


def _normalize_pid_hex(pid_hex) -> str:
    """Normalize PID hex key to lowercase without '0x' prefix for consistent matching."""
    pid_str = str(pid_hex)
    if pid_str.startswith('0x') or pid_str.startswith('0X'):
        return pid_str[2:].lower()
    return pid_str.lower()


def _guess_unit(pid_name: str, value: float) -> str:
    """Guess the unit based on PID name and value magnitude."""
    n = pid_name.lower()
    if "rpm" in n:
        return "RPM"
    elif "speed" in n:
        return "km/h"
    elif "temp" in n or "°c" in n or "celsius" in n:
        return "°C"
    elif "voltage" in n:
        return "V"
    elif "load" in n or "%" in n:
        return "%"
    elif "flow" in n:
        return "g/s"
    elif "fuel" in n:
        return "%"
    elif "pedal" in n:
        return "%"
    elif value > 1000:
        return "units"
    elif value > 100:
        return "%"
    elif value > 10:
        return "units"
    else:
        return "V"


def _derive_safety_limits(observed_values: Dict[str, float],
                          pid_names: Dict[str, str],
                          config: Dict[str, Any] = None) -> Dict[str, Dict[str, Any]]:
    """Derive safety limits from observed data and optional config.
    
    Priority:
    1. If config provides reference_max and max_factor for a PID: use reference_max * max_factor
    2. Otherwise: use observed_max * DEFAULT_ADAPTATION[category]
    
    Returns dict mapping normalized PID hex -> {"max": value, "unit": unit, "description": desc}
    """
    limits = {}
    
    # Build normalized config if provided
    normalized_config = {}
    if config and "pid_names" in config:
        for pid_hex, info in config.get("pid_names", {}).items():
            norm_key = _normalize_pid_hex(pid_hex)
            normalized_config[norm_key] = info
    
    # Categorize PIDs for adaptation factor lookup
    pid_to_category = {
        "engine rpm": "rpm",
        "vehicle speed": "speed",
        "coolant temp": "temp",
        "engine load": "load",
        "throttle position": "default",
        "maf air flow": "default",
        "battery voltage": "default",
    }
    
    for pid_hex, value in observed_values.items():
        norm_obs = _normalize_pid_hex(pid_hex)
        pid_name = pid_names.get(pid_hex, "").lower()
        
        # Determine category
        category = "default"
        for cat_name in pid_to_category:
            if cat_name in pid_name:
                category = cat_name
                break
        
        # Try config first
        if normalized_config and norm_obs in normalized_config:
            info = normalized_config[norm_obs]
            reference_max = info.get("reference_max")
            max_factor = info.get("max_factor", DEFAULT_ADAPTATION["default"])
            unit = info.get("unit", _guess_unit(pid_names.get(pid_hex, ""), value))
            description = info.get("description", f"{pid_names.get(pid_hex, '')} limit")
            
            if reference_max is not None:
                # Config mode: reference_max * max_factor
                final_max = reference_max * max_factor
            else:
                # No reference_max, fall back to data-derived
                final_max = value * max_factor
        else:
            # No config match, use data-derived
            category = "default"  # recategorize after config check
            max_factor = DEFAULT_ADAPTATION.get(category, DEFAULT_ADAPTATION["default"])
            final_max = value * max_factor
            unit = _guess_unit(pid_names.get(pid_hex, ""), value)
            description = f"{pid_names.get(pid_hex, '')} limit (data-derived)"
        
        limits[norm_obs] = {
            "max": final_max,
            "unit": unit,
            "description": description
        }
    
    return limits


# ============================================================
# Core Classes
# ============================================================

class VirtualECU:
    """Mock ECU simulator using only Python stdlib."""
    
    def __init__(self):
        self.ecu_ids = [0x7E8, 0x7E9, 0x7EA]
        self.vin = "1HGCM82633A123456"
        self.dtc_list: List[int] = [0x1234, 0x1235]
    
    def send(self, data: bytes) -> Optional[bytes]:
        """Mock response generator."""
        if not data:
            return None
        
        req_id = data[0] & 0x7FF
        
        # Broadcast request at 0x7DF
        if req_id == 0x7DF:
            responses = []
            for ecu in self.ecu_ids:
                resp = bytearray()
                mode = (data[1] >> 4) & 0xF
                pid = data[1] & 0xF
                
                # Mode 03 DTCs - multi-frame response
                if mode == 0x03 and pid == 0x02:
                    frame_num = 0
                    dtc_count = len(self.dtc_list)
                    for i, dtc in enumerate(self.dtc_list):
                        byte_val = (dtc >> (8 * (i % 4))) & 0xFF
                        if i == 0:
                            resp.append(0x10 | frame_num)
                            resp.append(byte_val)
                            frame_num += 1
                        else:
                            resp.append(0x21 + (frame_num - 1))
                            resp.append(byte_val)
                    # Send positive response header first
                    responses.append(bytes([ecu, 0x40, 0x03, 0x02]))
                
                # Mode 09 VIN - multi-frame
                elif mode == 0x09 and pid == 0x02:
                    frame_num = 0
                    vin_bytes = self.vin.encode('ascii')[:8]
                    for i in range(0, len(vin_bytes), 4):
                        chunk = vin_bytes[i:i+4]
                        if i == 0:
                            resp.append(0x10 | frame_num)
                            resp.extend(chunk)
                        else:
                            resp.append(0x21 + (frame_num - 1))
                            resp.extend(chunk[:len(vin_bytes)-i])
                    responses.append(bytes([ecu, 0x50, 0x09, 0x02]))
                
                # Mode 01 Live Data
                elif mode == 0x01 and pid in __import__('typing').get_type_hints({}.fromkeys(PIDS.keys())):
                    frame_num = 0
                    if pid == 0x0C:      # RPM - *4 scaling
                        resp.extend([ecu, 0x40, 0x01, 0x0C, (750 << 8) | 250])
                    elif pid == 0x0D or pid == 0x02:  # Speed - *3.6 scaling
                        resp.extend([ecu, 0x40, 0x01, pid, (45 << 8) | 180])
                    elif pid == 0x05:     # Coolant Temp - offset 40
                        resp.extend([ecu, 0x40, 0x01, pid, (92 << 8) | 36])
                    elif pid == 0x11:    # Throttle Position - *4 scaling
                        resp.extend([ecu, 0x40, 0x01, pid, (55 << 8) | 17])
                
                else:
                    # Generic response for other modes/pids
                    if mode == 0x02 and pid in __import__('typing').get_type_hints({}.fromkeys(PIDS.keys())):
                        frame_num = 0
                        for i, dtc in enumerate(self.dtc_list):
                            byte_val = (dtc >> (8 * (i % 4))) & 0xFF
                            if i == 0:
                                resp.append(0x10 | frame_num)
                                resp.append(byte_val)
                            else:
                                resp.append(0x21 + (frame_num - 1))
                                resp.append(byte_val)
                        responses.append(bytes([ecu, 0x50, 0x02, 0x02]))
                
                if responses:
                    return bytes(responses[0])
            
            return None
        
        # Echo back for other requests
        return data


class XCPliteParser:
    """Parser for Vector XCPlite / EcuBus-Pro data format.
    
    Expected format per line:
    Timestamp: <unix_sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>
    Example: Timestamp: 1479121435.925684        ID: 0440    000    DLC: 8    ff 00 00 00 ff 6f 08 00
    """
    
    @staticmethod
    def parse_line(line: str) -> Optional[dict]:
        """Parse a single XCPlite/EcuBus-Pro data line.
        
        Returns dict with keys: timestamp, id, is_extended, dlc, data
        Or None if line doesn't match format.
        """
        line = line.strip()
        if not line:
            return None
        
        # Expected format:
        # Timestamp: 1479121435.925684        ID: 0440    000    DLC: 8    ff 00 00 00 ff 6f 08 00
        parts = line.split()
        if len(parts) < 7:
            return None
        
        # Parse timestamp
        # Format: "Timestamp: <seconds>.<nsec>"
        if parts[0] != "Timestamp:":
            return None
        try:
            timestamp = float(parts[1])
        except (ValueError, IndexError):
            return None
        
        # Parse ID and data after DLC
        # Format: ID: 0440    000    DLC: 8    ff 00 00 00 ff 6f 08 00
        id_val = None
        dlc = 8  # default
        data_bytes = []
        
        # Look for "ID:" and "DLC:" tokens
        for i, p in enumerate(parts):
            if p == "ID:" and i + 1 < len(parts):
                try:
                    id_val = int(parts[i + 1], 16)
                except (ValueError, IndexError):
                    pass
            elif p == "DLC:" and i + 1 < len(parts):
                try:
                    dlc = int(parts[i + 1])
                except (ValueError, IndexError):
                    dlc = 8
        
        # Collect data bytes - they come after DLC
        data_start = None
        for i, p in enumerate(parts):
            if p.startswith("DLC:"):
                data_start = i + 2  # Skip DLC: and the number
                break
        
        if data_start is not None:
            data_parts = parts[data_start:]
            # Take up to 8 bytes
            for dp in data_parts[:8]:
                try:
                    # Remove any trailing commas or whitespace
                    dp_clean = dp.rstrip(',').strip()
                    data_bytes.append(int(dp_clean, 16))
                except (ValueError, IndexError):
                    data_bytes.append(0)
        
        # Pad data to 8 bytes if needed
        while len(data_bytes) < 8:
            data_bytes.append(0)
        data_bytes = data_bytes[:8]
        
        return {
            "timestamp": timestamp,
            "id": id_val,
            "is_extended": False,  # 000 indicates 11-bit
            "dlc": dlc,
            "data": data_bytes,
        }
    
    @staticmethod
    def parse_file(filepath: str) -> List[dict]:
        """Parse an entire XCPlite/EcuBus-Pro log file.
        
        Returns list of parsed message dicts.
        """
        messages = []
        try:
            with open(filepath, 'r') as f:
                for line in f:
                    parsed = XCPliteParser.parse_line(line)
                    if parsed is not None:
                        messages.append(parsed)
        except FileNotFoundError:
            pass
        return messages
    
    @staticmethod
    def decode_pid(data: int, pid_index: int = 0, pid_signals: Dict = None) -> Optional[float]:
        """Decode a PID value from data byte at given index.
        
        Args:
            data: Raw data byte value
            pid_index: Index into data bytes to decode (default 0)
            pid_signals: Optional dict of PID signal definitions; uses global XCP_SIGNALS if None
        
        Returns:
            Decoded float value or None
        """
        if pid_signals is None:
            pid_signals = XCP_SIGNALS
        
        pid_list = list(pid_signals.keys())
        if pid_index >= len(pid_list):
            return None
        
        pid = pid_list[pid_index]
        pid_info = pid_signals[pid]
        _, scale = pid_info[0], pid_info[1]
        
        try:
            value = scale(data)
            return value
        except (ZeroDivisionError, TypeError):
            return None


# ============================================================
# Core Functions
# ============================================================

def iso_tp_receive(rx_id: int, tx_id: int, timeout: float) -> List[int]:
    """Receive ISO-TP multi-frame messages from socket."""
    import can
    from can import Message
    
    frames = []
    try:
        bus = can.interface.Bus(channel='can0', bustype='socketcan')
    except ImportError:
        return []
    except Exception:
        return []
    
    for msg in bus.iter_can_msgs(timeout=timeout):
        if msg.arbitration_id & 0x7FF == rx_id and (msg.is_rx or not msg.is_tx):
            frames.append(msg.data)
            # Check for complete message (ends with FF or has all segments)
            if len(frames[-1]) > 6:  # First frame + data
                break
    
    return frames


def decode_dtc(raw_bytes: bytes) -> List[str]:
    """Decode raw DTC bytes to formatted strings per SAE J2012."""
    dtcs = []
    for i in range(0, len(raw_bytes), 4):
        chunk = raw_bytes[i:i+4]
        if not chunk:
            continue
        # Convert big-endian 32-bit to two bytes
        high = (chunk[0] << 8) | chunk[1]
        low = (chunk[2] << 8) | chunk[3]
        
        letter, system = DTC_DECODE.get((high >> 4) & 0xF, '?'), high & 0x0F
        if not high:
            continue  # Skip padding bytes
        
        dtcs.append(f"{letter}{system:02X}")
    
    return dtcs


def decode_pid(data: List[int], pid: int) -> Tuple[Optional[float], str]:
    """Decode a PID response value."""
    if len(data) < 4:
        return None, ""
    
    # Check for ISO-TP continuation frames (0x21+)
    frame_num = data[0] & 0xF
    if frame_num > 0 and frame_num != 15:
        # This is a continuation - wait for more or handle as partial
        return None, ""
    
    raw_value = struct.unpack('>H', bytes(data[2:4]))[0]
    
    pid_names = {
        0x0C: ("Engine RPM", lambda x: round(x / 4)),
        0x0D: ("Vehicle Speed", lambda x: round(x * 3.6 / 100) if x > 255 else round(x * 3.6 / 256)),
        0x05: ("Coolant Temp", lambda x: round((x - 40) / 256 + (x & 0xFF) / 256.0)),
        0x11: ("Throttle Position", lambda x: round(x * 4 / 256)),
    }
    
    name, scale = pid_names.get(pid, ("Unknown PID", lambda x: x))
    value = scale(raw_value) if raw_value > 255 else raw_value
    
    return value, name


def handle_negative_response(data: bytes) -> str:
    """Decode negative response (0x7F prefix) to readable message."""
    neg_code = data[1] & 0xFF
    sub_func = data[2] & 0xF if len(data) > 2 else 0
    
    messages = {
        0x11: "Service Not Supported",
        0x12: "Sub-function Not Supported",
        0x31: "Incorrect Send Sequence",
        0x78: "Request Correctly Received - Response Pending",
    }
    
    return messages.get(neg_code, f"Negative response code 0x{neg_code:02X}")


# ============================================================
# Main Reading Functions
# ============================================================

def read_ecu(interface: str, timeout: float, log_file: str = None,
             safety_config_path: str = None) -> dict:
    """Read OBD-II data from specified interface.
    
    Supported interfaces:
    - "virtual": Virtual ECU simulator
    - "socketcan": SocketCAN interface (requires python-can)
    - "xcplite": Vector XCPlite / EcuBus-Pro log file parser
    
    Safety limits are:
    - Derived from observed data (observed_max * adaptation_factor) when no config
    - From config file (reference_max * max_factor) when --safety-config provided
    """
    if interface == "virtual":
        ecu = VirtualECU()
        # Simulate sending broadcast request and receiving responses
        import time
        time.sleep(timeout * 2)
        
        # Convert DTC integers to bytes properly (2 bytes per DTC)
        import struct
        dtc_bytes = b''
        for dtc in ecu.dtc_list:
            dtc_bytes += struct.pack('>H', dtc)
        return {
            "interface": "virtual",
            "ecu_ids": [hex(id) for id in ecu.ecu_ids],
            "vin": ecu.vin,
            "dtcs": decode_dtc(dtc_bytes),
            "live_data": {
                0x0C: (750 * 4, "Engine RPM"),
                0x0D: (180 * 3.6 / 256, "Vehicle Speed"),
                0x05: ((92 - 40) / 256 + 36 / 256.0, "Coolant Temp"),
                0x11: (55 * 4 / 256, "Throttle Position"),
            },
            "safety_config": {},
            "ecu_type": "virtual",
        }
    
    if interface == "xcplite":
        return _read_xcplite(log_file, safety_config_path)
    
    # SocketCAN interface
    try:
        import can
        from can import Message
        
        bus = can.interface.Bus(channel=interface, bustype='socketcan')
        
        # Send broadcast request (Mode 03 DTCs)
        req_frame = can.Message(arbitration_id=0x7DF, data=[0x40, 0x03, 0x02])
        bus.send(req_frame)
        
        responses = []
        for msg in bus.iter_can_msgs(timeout=timeout):
            if msg.arbitration_id & 0x7FF >= 0x7E8 and msg.arbitration_id & 0x7FF <= 0x7EF:
                responses.append(msg.data)
        
        # Parse ISO-TP multi-frame responses
        dtcs = []
        ecu_ids_found = set()
        
        for rx_data in responses:
            if len(rx_data) < 3:
                continue
            
            rx_id = rx_data[0] & 0x7FF
            neg_response = handle_negative_response(bytes([0x7F]) + rx_data[1:]) if rx_data[0] == 0x7F else None
            
            # Check for ISO-TP continuation frames (0x21+)
            frame_num = rx_data[0] & 0xF
            is_continuation = frame_num > 0 and frame_num != 15
            
            # Collect all frames for a complete message
            if not is_continuation:
                ecu_ids_found.add(hex(rx_id))
        
        return {
            "interface": interface,
            "ecu_ids": list(ecu_ids_found),
            "dtcs": dtcs[:2] if len(dtcs) > 0 else ["No DTCs"],
            "live_data": {},
            "safety_config": {},
            "ecu_type": "socketcan",
        }
    
    except ImportError:
        print("python-can not installed. Use --interface virtual.")
        return {
            "interface": interface,
            "ecu_ids": [],
            "dtcs": ["Install python-can for SocketCAN support"],
            "live_data": {},
            "safety_config": {},
            "ecu_type": "socketcan",
        }


def _read_xcplite(log_file: str = None, safety_config_path: str = None) -> dict:
    """Read data from Vector XCPlite / EcuBus-Pro log file.
    
    Parses the XCPlite/EcuBus-Pro data format:
    Timestamp: <unix_sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>
    
    Returns dict with parsed data including live sensor readings and safety analysis.
    """
    parser = XCPliteParser()
    
    if log_file:
        messages = parser.parse_file(log_file)
    else:
        # Try default log file locations
        import os
        default_paths = [
            "/tmp/ecu_log.txt",
            "/home/lunarmist/Documents/elyndra/ecu_log.txt",
        ]
        messages = []
        for path in default_paths:
            if os.path.exists(path):
                messages = parser.parse_file(path)
                break
        if not messages:
            # No log file found, return empty result
            return {
                "interface": "xcplite",
                "ecu_ids": [],
                "dtcs": [],
                "live_data": {},
                "raw_messages": [],
                "safety_config": {},
                "ecu_type": "unknown",
            }
    
    # Extract ECU IDs and message IDs from data
    ecu_ids = set()
    message_ids = []
    observed_values = {}  # pid_hex -> observed value
    pid_names = {}  # pid_hex -> name string
    
    for msg in messages:
        eid = msg.get("id")
        if eid is not None:
            ecu_id_str = f"0x{eid:03X}"
            ecu_ids.add(ecu_id_str)
            message_ids.append(eid)
    
    # Build pid_index_to_name mapping from XCP_SIGNALS
    pid_list = list(XCP_SIGNALS.keys())
    pid_index_to_name = {}
    for idx, (pid_name_str, _) in enumerate(XCP_SIGNALS.values()):
        if idx < len(pid_list):
            pid_index_to_name[idx] = pid_name_str
    
    # Decode live sensor data from messages
    live_data = {}  # pid_hex_int -> (value, pid_name_str)
    pid_max_values = {}  # pid_hex_int -> max_value_observed
    
    for msg in messages:
        data = msg["data"]
        
        # Try to decode each PID signal from the data bytes
        # Each data byte position maps to a PID index
        for idx in range(min(len(data), len(pid_index_to_name))):
            pid_name_str = pid_index_to_name.get(idx)
            if pid_name_str is None:
                continue
            
            pid = pid_list[idx]
            pid_info = XCP_SIGNALS[pid]
            _, scale = pid_info[0], pid_info[1]
            
            try:
                value = scale(data[idx])
                if value is not None:
                    # Track observed values
                    pid_hex = hex(pid)
                    observed_values[pid_hex] = value
                    pid_names[pid_hex] = pid_name_str
                    
                    # Track max value
                    if pid not in pid_max_values or value > pid_max_values[pid]:
                        pid_max_values[pid] = value
                    
                    if pid not in live_data:
                        live_data[pid] = (value, pid_name_str)
                    else:
                        existing_val, existing_name = live_data[pid]
                        if value > existing_val:
                            live_data[pid] = (value, pid_name_str)
            except (ZeroDivisionError, TypeError):
                pass
    
    # Detect ECU type from IDs
    ecu_type = "unknown"
    if ecu_ids:
        # Simple heuristic based on ID ranges
        int_ids = []
        for eid in ecu_ids:
            try:
                int_ids.append(int(eid, 16) if eid.startswith('0x') else int(eid))
            except ValueError:
                pass
        if int_ids:
            unique_ids = set(int_ids)
            if any(0x0A0 <= uid <= 0x0A1 for uid in unique_ids):
                ecu_type = "xcp_ecu"
            elif any(0x350 <= uid <= 0x360 for uid in unique_ids):
                ecu_type = "modern_ecu"
            elif any(0x7E8 <= uid <= 0x7EF for uid in unique_ids):
                ecu_type = "generic_ecu"
            elif any(0x0440 <= uid <= 0x0500 for uid in unique_ids):
                ecu_type = "isi_ecu"
            elif len(unique_ids) > 0:
                ecu_type = "standard_ecu"
            else:
                ecu_type = "unknown"
    
    # Derive safety limits from observed data and/or config
    safety_config = {}
    if safety_config_path:
        try:
            with open(safety_config_path, 'r') as f:
                safety_config = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            safety_config = {}
    
    safety_limits = _derive_safety_limits(observed_values, pid_names, safety_config)
    
    # Build live_data_dict with safety info
    live_data_dict = {}
    safety_report = {}
    
    for pid_key, (value, name) in live_data.items():
        # pid_key is already an integer (from the live_data dict keys)
        # Get safety info using the same key
        limit_info = safety_limits.get(pid_key, {})
        max_allowed = limit_info.get("max", float('inf'))
        description = limit_info.get("description", "limit")
        unit = limit_info.get("unit", "units")
        
        exceeds = value > max_allowed if max_allowed != float('inf') else False
        
        live_data_dict[pid_key] = (value, name, exceeds)
        
        safety_report[pid_key] = {
            "observed": value,
            "maximum_allowed": max_allowed,
            "limit_name": description,
            "status": "EXCEEDED" if exceeds else "within limits",
            "max_observed_overall": pid_max_values.get(pid_key, value),
            "unit": unit
        }
    
    return {
        "interface": "xcplite",
        "ecu_ids": list(ecu_ids) if ecu_ids else ["XCPlite ECU"],
        "dtcs": [],
        "live_data": live_data_dict,
        "raw_messages": messages,
        "safety_config": safety_config if safety_config else {},
        "ecu_type": ecu_type,
        "safety_report": safety_report,
    }


def print_report(data: dict):
    """Print clean summary report."""
    print("\n" + "=" * 60)
    print("OBD-II ECU Reader Report")
    print("=" * 60)
    
    iface = data.get("interface", "unknown")
    print(f"\nInterface: {iface}")
    
    ecus = data.get("ecu_ids", [])
    if ecus:
        print(f"Detected ECUs: {', '.join(ecus)}")
    else:
        print("No ECUs detected (virtual mode or no python-can)")
    
    vin = data.get("vin", "N/A")
    if vin != "N/A":
        print(f"\nVIN: {vin}")
    
    dtcs = data.get("dtcs", [])
    print("\nDTCs:")
    for dtc in dtcs[:5]:  # Limit to first 5
        print(f"  - {dtc}")
    
    live_data = data.get("live_data", {})
    if live_data:
        print("\nLive Sensor Readings:")
        # Map PID values to human-readable names (works for both int and hex keys)
        pid_name_map = {
            0x0C: "Engine RPM (rpm)",  # 12
            0x0D: "Vehicle Speed (km/h)",  # 13
            0x05: "Coolant Temp (°C)",  # 5
            0x11: "Throttle Position (%)",  # 17
            0x01: "Engine Load (%)",  # 1
            0x0A: "MAF Air Flow (g/s)",  # 10
            0x0B: "Throttle Pedal (%)",  # 11
            0x09: "Battery Voltage (V)",  # 9
            0x0F: "Accelerator Pedal (%)",  # 15
            0x14: "Ambient Air Temp (°C)",  # 20
            0x1F: "Fuel Tank Level (%)",  # 31
        }
        # Safety limits info
        safety_info = data.get("safety_report", {})
        
        for pid_key, live_val in live_data.items():
            # Handle both 3-value (value, name, exceeds) and 2-value (value, name) tuples
            if isinstance(live_val, tuple) and len(live_val) == 3:
                value, name, exceeds = live_val
            elif isinstance(live_val, tuple) and len(live_val) == 2:
                value, name = live_val
                exceeds = False  # Default
            else:
                value = live_val
                name = ""
                exceeds = False
            
            # Handle both int keys (virtual) and hex string keys (XCPlite)
            if isinstance(pid_key, int):
                pid_int = pid_key
            else:
                pid_int = int(pid_key, 16) if isinstance(pid_key, str) and pid_key.startswith('0x') else pid_key
            
            readable_name = pid_name_map.get(pid_int, f"PID 0x{pid_int:02X}")
            if name != "Unknown PID":
                readable_name = f"{readable_name} ({name})"
            
            # Check safety status from safety_report
            safe_status = "within limits"
            if pid_key in safety_info:
                sr = safety_info[pid_key]
                safe_status = sr["status"]
            
            # Get unit from safety info
            unit = safety_info.get(pid_key, {}).get("unit", "")
            unit_str = f" ({unit})" if unit else ""
            
            print(f"  {readable_name}: {value}{unit_str} ({safe_status})")
    
    # Print raw message summary if XCPlite data
    raw_messages = data.get("raw_messages", [])
    if raw_messages:
        print(f"\nRaw XCPlite messages parsed: {len(raw_messages)}")
        # Show first few messages
        for i, msg in enumerate(raw_messages[:3]):
            print(f"  Message {i+1}: T={msg['timestamp']:.3f} ID=0x{msg['id']:03X} DLC={msg['dlc']} data={[f'0x{b:02X}' for b in msg['data']]}")
    
    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(description="OBD-II/CAN reader with virtual ECU simulator, SocketCAN, or XCPlite support")
    # Use empty list until python-can is imported; validate interface after parsing
    can_interfaces: List[str] = []
    parser.add_argument("--interface", default="virtual", help="Interface (default: virtual)")
    parser.add_argument("--timeout", type=float, default=0.5, help="Timeout in seconds (default: 0.5)")
    parser.add_argument("--logfile", help="Path to XCPlite/EcuBus-Pro log file (for xcplite interface)")
    parser.add_argument("--safety-config", help="Path to JSON safety config file with reference_max and max_factor")
    
    args = parser.parse_args()
    
    # Validate interface - allow virtual, xcplite, or socketcan interfaces
    if args.interface == "virtual":
        pass  # valid
    elif args.interface == "xcplite":
        pass  # valid, will be handled by read_ecu
    elif args.interface.startswith("socketcan") or args.interface == "can0" or args.interface == "vcan0":
        # will check python-can later
        pass
    else:
        # Unknown interface, default to virtual
        print(f"Warning: Unknown interface '{args.interface}'. Using virtual ECU simulator")
        args.interface = "virtual"
    
    data = read_ecu(args.interface, args.timeout, args.logfile, args.safety_config)
    print_report(data)


if __name__ == "__main__":
    main()