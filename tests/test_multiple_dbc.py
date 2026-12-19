
from can_decoder import CANDecoder
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - MULTIPLE DBC TEST")
    print("=" * 45)

    decoder = CANDecoder("dbc/sample_vehicle.dbc")

    # Test 1: Decode using first DBC
    frame1 = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
    )

    result1 = decoder.decode(frame1)

    assert result1["decoded"] is True
    assert "EngineSpeed" in result1["signals"]

    print("First DBC decoding: PASSED")

    # Test 2: Switch to second DBC
    decoder.load_dbc("dbc/second_vehicle.dbc")

    frame2 = CanFrame(
        timestamp=1000.1,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00"),
    )

    result2 = decoder.decode(frame2)

    assert result2["decoded"] is True
    assert result2["signals"]["BatteryVoltage"] == 100.0
    assert result2["signals"]["EngineTemperature"] == 50

    print("Second DBC decoding: PASSED")

    # Test 3: Old CAN ID should not use old DBC
    old_result = decoder.decode(frame1)

    assert old_result["decoded"] is False

    print("Old DBC replacement: PASSED")

    # Test 4: Unload DBC
    decoder.unload_dbc()

    raw_result = decoder.decode(frame2)

    assert raw_result["decoded"] is False
    assert raw_result["raw_data"] == "10 27 5a 00 00 00 00 00"

    print("DBC unloading and raw preservation: PASSED")

    print("\nALL MULTIPLE DBC TESTS PASSED!")


if __name__ == "__main__":
    run_test()
