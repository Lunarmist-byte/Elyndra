#!/usr/bin/env python3
"""OBD-II/CAN reader with virtual ECU simulator, SocketCAN interface, or XCPlite/EcuBus-Pro support.

Version: 2.0 - XCPlite/EcuBus-Pro support added
"""

import argparse
import struct
import sys
from typing import List, Optional, Tuple

# OBD-II PID definitions (SAE J1979)
PIDS = {
    0x01: "Engine RPM",
    0x02: "Vehicle Speed",
    0x03: "Intake Air Temp",
    0x04: "Coolant Temperature",
    0x05: "Timing Advance",
    0x06: "Fuel System Status",
    0x07: "Short Term Fuel Trim",
    0x08: "Long Term Fuel Trim",
    0x09: "Oxygen Sensor Voltage",
    0x0A: "Oxygen Sensor Circuit",
    0x0B: "Fuel Pressure",
    0x0C: "Engine Load",
    0x0D: "Vehicle Speed (alt)",
    0x11: "Throttle Position",
    0x40: "Oxygen Sensor 1 Voltage",
    0x41: "Oxygen Sensor 2 Voltage",
}

# XCPlite/EcuBus-Pro signal definitions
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

# Safety constraints per SAE J1979 / XCP limits
# These are typical maximum values; actual limits depend on specific ECU calibration
SAFETY_LIMITS = {
    0x0C: {"max": 8000, "unit": "RPM", "description": "Engine RPM redline"},       # Max RPM
    0x0D: {"max": 250, "unit": "km/h", "description": "Vehicle speed limit"},      # Max speed
    0x05: {"max": 120, "unit": "°C", "description": "Coolant temp limit"},         # Max coolant temp
    0x11: {"max": 100, "unit": "%", "description": "Throttle position limit"},     # Max throttle
    0x01: {"max": 100, "unit": "%", "description": "Engine load limit"},           # Max engine load
    0x0A: {"max": 500, "unit": "g/s", "description": "MAF air flow limit"},        # Max MAF
    0x0B: {"max": 100, "unit": "%", "description": "Throttle pedal limit"},        # Max pedal position
    0x09: {"max": 16.0, "unit": "V", "description": "Battery voltage limit"},     # Max battery voltage
    0x14: {"max": 60, "unit": "°C", "description": "Ambient temp limit"},          # Max ambient temp
    0x1F: {"max": 100, "unit": "%", "description": "Fuel tank level limit"},       # Max fuel level
}

# DTC byte decoding per SAE J2012 / ISO 15031-6
DTC_DECODE = {
    (0x0, 0): None,      # padding
    (0x0, 1): "P",       # Powertrain
    (0x1, 0): "C",       # Chassis
    (0x1, 1): "B",       # Body
    (0x3, 0): "U",       # Network
}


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
                elif mode == 0x01 and pid in PIDS:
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
                    if mode == 0x02 and pid in PIDS:
                        frame_num = 0
                        dtc_count = len(self.dtc_list)
                        for i, dtc in enumerate(self.dtc_list):
                            byte_val = (dtc >> (8 * (i % 4))) & 0xFF
                            if i == 0:
                                resp.append(0x10 | frame_num)
                                resp.append(byte_val)
                            else:
                                resp.append(0x21 + (frame_num - 1))
                                resp.append(byte_val)
                        responses.append(bytes([ecu, 0x50, 0x02, 0x02]))

            return bytes(responses[0]) if responses else None

        # Echo back for other requests
        return data


class XCPliteParser:
    """Parser for Vector XCPlite / EcuBus-Pro data format.
    
    Expected format per line:
    Timestamp: <unix_sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>
    Example: Timestamp: 1479121435.925684        ID: 0x0440    000    DLC: 8    ff 00 00 00 ff 6f 08 00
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
    def decode_pid(data: int, pid_index: int = 0) -> Optional[float]:
        """Decode a PID value from data byte at given index.
        
        Args:
            data: Raw data byte value
            pid_index: Index into data bytes to decode (default 0)
        
        Returns:
            Decoded float value or None
        """
        pid_list = list(XCP_SIGNALS.keys())
        if pid_index >= len(pid_list):
            return None
        
        pid = pid_list[pid_index]
        pid_info = XCP_SIGNALS[pid]
        _, scale = pid_info[0], pid_info[1]
        
        try:
            value = scale(data)
            return value
        except (ZeroDivisionError, TypeError):
            return None


def iso_tp_receive(rx_id: int, tx_id: int, timeout: float) -> List[int]:
    """Receive ISO-TP multi-frame messages from socket."""
    frames = []
    rx_filter = f"0x{rx_id:03X}#"

    try:
        sock = can.interface.Bus(channel='can0', bustype='socketcan')
    except ImportError:
        return []
    except Exception:
        return []

    for msg in sock.iter_can_msgs(timeout=timeout):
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


def read_ecu(interface: str, timeout: float, log_file: str = None) -> dict:
    """Read OBD-II data from specified interface.
    
    Supported interfaces:
    - "virtual": Virtual ECU simulator
    - "socketcan": SocketCAN interface (requires python-can)
    - "xcplite": Vector XCPlite / EcuBus-Pro log file parser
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
        }

    if interface == "xcplite":
        return _read_xcplite(log_file)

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
        }

    except ImportError:
        print("python-can not installed. Use --interface virtual.")
        return {
            "interface": interface,
            "ecu_ids": [],
            "dtcs": ["Install python-can for SocketCAN support"],
            "live_data": {},
        }


def _read_xcplite(log_file: str = None) -> dict:
    """Read data from Vector XCPlite / EcuBus-Pro log file.
    
    Parses the XCPlite/EcuBus-Pro data format:
    Timestamp: <unix_sec>.<nsec>  ID: <hex>  000  DLC: 8  <8 bytes hex>
    
    Returns dict with parsed data including live sensor readings.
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
            }
    
    # Extract ECU IDs from message IDs
    ecu_ids = set()
    for msg in messages:
        if msg["id"] is not None:
            ecu_ids.add(f"0x{msg['id']:03X}")
    
    # Decode live sensor data from messages and check safety limits
    live_data = {}  # pid_hex_int -> (value, pid_name_str, exceeds_safe)
    pid_max_values = {}  # pid_hex_int -> max_value_observed
    
    # Build reverse lookup: pid_index -> pid_name_str
    pid_index_to_name = {}
    for idx, (pid_name_str, _) in enumerate(XCP_SIGNALS.values()):
        pid_list = list(XCP_SIGNALS.keys())
        if idx < len(pid_list):
            pid_index_to_name[idx] = pid_name_str
    
    for msg in messages:
        data = msg["data"]
        
        # Try to decode each PID signal from the data bytes
        # Each data byte position maps to a PID index
        for idx in range(min(len(data), len(pid_index_to_name))):
            pid_name_str = pid_index_to_name.get(idx)
            if pid_name_str is None:
                continue
            
            pid_list = list(XCP_SIGNALS.keys())
            if idx >= len(pid_list):
                continue
            pid = pid_list[idx]
            
            pid_info = XCP_SIGNALS[pid]
            _, scale = pid_info[0], pid_info[1]
            
            try:
                value = scale(data[idx])
                if value is not None:
                    # Track max value observed for this PID
                    if pid not in pid_max_values or value > pid_max_values[pid]:
                        pid_max_values[pid] = value
                    
                    # Check against safety limits
                    exceeds_safe = False
                    if pid in SAFETY_LIMITS:
                        limit = SAFETY_LIMITS[pid]["max"]
                        exceeds_safe = value > limit
                    
                    if pid not in live_data:
                        live_data[pid] = (value, pid_name_str, exceeds_safe)
                    else:
                        # Update if we have a new max or violation
                        existing_val, existing_name, existing_exceeds = live_data[pid]
                        if exceeds_safe and not existing_exceeds:
                            live_data[pid] = (value, pid_name_str, exceeds_safe)
                        elif value > existing_val:
                            live_data[pid] = (value, pid_name_str, exceeds_safe)
            except (ZeroDivisionError, TypeError):
                pass
    
    # Build live_data dict with pid hex keys and safety info
    live_data_dict = {}
    for pid_hex, (value, name, exceeds) in live_data.items():
        live_data_dict[hex(pid_hex)] = (value, name, exceeds)
    
    # Build safety report
    safety_report = {}
    for pid_hex, (value, name, exceeds) in live_data.items():
        if pid_hex in SAFETY_LIMITS:
            limit = SAFETY_LIMITS[pid_hex]["max"]
            limit_name = SAFETY_LIMITS[pid_hex]["description"]
            safety_report[pid_hex] = {
                "observed": value,
                "maximum_allowed": limit,
                "limit_name": limit_name,
                "status": "EXCEEDED" if exceeds else "within limits",
                "max_observed_overall": pid_max_values.get(pid_hex, value)
            }
    
    return {
        "interface": "xcplite",
        "ecu_ids": list(ecu_ids) if ecu_ids else ["XCPlite ECU"],
        "dtcs": [],
        "live_data": live_data_dict,
        "raw_messages": messages,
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
        # Safety limits info - handle both 2-value and 3-value tuples
        safety_info = data.get("safety_report", {})
        for pid_key, live_val in live_data.items():
            # Handle both 2-value (value, name) and 3-value (value, name, exceeds) tuples
            if isinstance(live_val, tuple) and len(live_val) == 3:
                value, name, exceeds = live_val
            elif isinstance(live_val, tuple) and len(live_val) == 2:
                value, name = live_val
                exceeds = False  # Default for virtual interface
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
            
            # Check safety status
            safe_status = "within limits"
            if pid_key in safety_info:
                sr = safety_info[pid_key]
                safe_status = sr["status"]
            
            print(f"  {readable_name}: {value} ({safe_status})")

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

    data = read_ecu(args.interface, args.timeout, args.logfile)
    print_report(data)


if __name__ == "__main__":
    main()
