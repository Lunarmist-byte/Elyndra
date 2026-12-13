
from can_decoder import CANDecoder
from can_frame import CanFrame


def main():
    decoder = CANDecoder(
        dbc_path="dbc/sample_vehicle.dbc"
    )

    # Sample CAN frame with ID 0x350
    frame = CanFrame(
        timestamp=1.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
        source="TEST"
    )

    result = decoder.decode(frame)

    print("\nCAN Decoder Test")
    print("-" * 40)

    print("Decoded:", result["decoded"])
    print("CAN ID:", result["can_id_hex"])
    print("Message:", result.get("message_name"))
    print("Signals:", result["signals"])
    print("Error:", result["error"])

    assert result["decoded"] is True
    assert result["signals"]["EngineSpeed"] == 2561.25
    assert result["signals"]["VehicleSpeed"] == 132

    print("\nCAN decoder test PASSED!")


if __name__ == "__main__":
    main()
