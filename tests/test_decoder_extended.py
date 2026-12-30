
from can_decoder import CANDecoder
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - EXTENDED CAN ID TEST")
    print("=" * 45)

    decoder = CANDecoder("dbc/sample_vehicle.dbc")

    # Test 1: Existing standard CAN ID
    standard_frame = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
        is_extended_id=False,
    )

    standard_result = decoder.decode(standard_frame)

    assert standard_result["decoded"] is True
    print("Standard CAN ID test: PASSED")

    # Test 2: Extended ID with no matching DBC definition
    extended_frame = CanFrame(
        timestamp=1000.1,
        arbitration_id=0x18FF50E5,
        data=bytes.fromhex("01 02 03 04 05 06 07 08"),
        is_extended_id=True,
    )

    extended_result = decoder.decode(extended_frame)

    assert extended_result["decoded"] is False
    assert extended_result["error"] == "CAN ID not found in DBC"
    print("Unknown extended CAN ID test: PASSED")

    # Test 3: Ensure raw data is preserved
    assert extended_result["raw_data"] == "01 02 03 04 05 06 07 08"
    assert extended_result["is_extended_id"] is True

    print("Extended frame preservation test: PASSED")

    print("\nALL EXTENDED CAN TESTS PASSED!")


if __name__ == "__main__":
    run_test()
