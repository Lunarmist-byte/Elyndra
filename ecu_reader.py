#!/usr/bin/env python3
"""OBD-II/CAN reader with virtual ECU simulator or SocketCAN interface."""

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


def read_ecu(interface: str, timeout: float) -> dict:
    """Read OBD-II data from specified interface."""
    if interface == "virtual":
        ecu = VirtualECU()
        # Simulate sending broadcast request and receiving responses
        import time
        time.sleep(timeout * 2)

        return {
            "interface": "virtual",
            "ecu_ids": [hex(id) for id in ecu.ecu_ids],
            "vin": ecu.vin,
            "dtcs": decode_dtc(bytes([b & 0xFF for b in ecu.dtc_list])),
            "live_data": {
                0x0C: (750 * 4, "Engine RPM"),
                0x0D: (180 * 3.6 / 256, "Vehicle Speed"),
                0x05: ((92 - 40) / 256 + 36 / 256.0, "Coolant Temp"),
                0x11: (55 * 4 / 256, "Throttle Position"),
            },
        }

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
        pid_names = {0x0C: "Engine RPM (rpm)", 0x0D: "Vehicle Speed (km/h)",
                     0x05: "Coolant Temp (°C)", 0x11: "Throttle Position (%)"}
        for pid, (value, name) in live_data.items():
            if value is not None and name != "Unknown PID":
                print(f"  {name}: {value}")

    print("\n" + "=" * 60)


def main():
    parser = argparse.ArgumentParser(description="OBD-II/CAN reader with virtual ECU simulator")
    # Use empty list until python-can is imported; validate interface after parsing
    can_interfaces: List[str] = []
    parser.add_argument("--interface", default="virtual", choices=["virtual"] + can_interfaces, help="Interface (default: virtual)")
    parser.add_argument("--timeout", type=float, default=0.5, help="Timeout in seconds (default: 0.5)")

    args = parser.parse_args()

    # Lazy import python-can to populate available interfaces
    if args.interface != "virtual":
        try:
            import can
            can_interfaces = list(can.interfaces) if hasattr(can, 'interfaces') else []
            available_choices = ["virtual"] + can_interfaces
            if args.interface not in available_choices:
                print(f"Warning: Interface '{args.interface}' not found. Available: {', '.join(available_choices)}")
                args.interface = "virtual"
        except ImportError:
            print("python-can not installed, using virtual ECU simulator")
            args.interface = "virtual"

    data = read_ecu(args.interface, args.timeout)
    print_report(data)


if __name__ == "__main__":
    main()
