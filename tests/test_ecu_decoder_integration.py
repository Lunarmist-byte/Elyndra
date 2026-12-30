
from ecu_config_manager import ECUConfigManager
from can_decoder import CANDecoder
from can_frame import CanFrame


def run_test():

    print("\nELYNDRA - ECU AND DECODER INTEGRATION TEST")
    print("=" * 55)

    manager = ECUConfigManager()
    decoder = CANDecoder()

    # Test 1: Select first ECU and configure decoder
    manager.select_profile("ELYNDRA_DEFAULT_001")

    dbc_a = manager.configure_decoder(decoder)

    frame_a = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2"),
    )

    result_a = decoder.decode(frame_a)

    assert result_a["decoded"] is True
    assert "EngineSpeed" in result_a["signals"]

    print("Automatic DBC loading for ECU A: PASSED")

    # Test 2: Switch to second ECU
    manager.select_profile("ELYNDRA_VEHICLE_B")

    dbc_b = manager.configure_decoder(decoder)

    frame_b = CanFrame(
        timestamp=1000.1,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00"),
    )

    result_b = decoder.decode(frame_b)

    assert result_b["decoded"] is True
    assert result_b["signals"]["BatteryVoltage"] == 100.0
    assert result_b["signals"]["EngineTemperature"] == 50

    print("Automatic DBC loading for ECU B: PASSED")

    # Test 3: Confirm old ECU definitions are no longer active
    old_result = decoder.decode(frame_a)

    assert old_result["decoded"] is False

    print("Automatic DBC replacement: PASSED")

    # Test 4: Verify active profile
    active = manager.get_active_profile()

    assert active["profile_id"] == "ELYNDRA_VEHICLE_B"

    print("Active ECU configuration: PASSED")

    print("\nALL ECU-DECODER INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
