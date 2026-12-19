
from ecu_config_manager import ECUConfigManager
from can_decoder import CANDecoder
from can_frame import CanFrame
from signal_standardizer import SignalStandardizer


def run_test():

    print("\nELYNDRA - SIGNAL STANDARDIZATION TEST")
    print("=" * 50)

    manager = ECUConfigManager()
    standardizer = SignalStandardizer()
    decoder = CANDecoder()

    # Test 1: ECU A
    profile_a = manager.select_profile("ELYNDRA_DEFAULT_001")
    manager.configure_decoder(decoder)

    frame_a = CanFrame(
        timestamp=1000.0,
        arbitration_id=0x350,
        data=bytes.fromhex("05 28 84 66 6d 00 00 a2")
    )

    decoded_a = decoder.decode(frame_a)
    standardized_a = standardizer.standardize(decoded_a, profile_a)

    assert "engine_speed" in standardized_a["signals"]
    assert "vehicle_speed" in standardized_a["signals"]

    assert standardized_a["signals"]["engine_speed"]["unit"] == "rpm"
    assert standardized_a["signals"]["vehicle_speed"]["unit"] == "km/h"

    print("ECU A signal standardization: PASSED")

    # Test 2: ECU B
    profile_b = manager.select_profile("ELYNDRA_VEHICLE_B")
    manager.configure_decoder(decoder)

    frame_b = CanFrame(
        timestamp=1000.1,
        arbitration_id=512,
        data=bytes.fromhex("10 27 5A 00 00 00 00 00")
    )

    decoded_b = decoder.decode(frame_b)
    standardized_b = standardizer.standardize(decoded_b, profile_b)

    assert "battery_voltage" in standardized_b["signals"]
    assert "engine_temperature" in standardized_b["signals"]

    assert standardized_b["signals"]["battery_voltage"]["unit"] == "V"
    assert standardized_b["signals"]["engine_temperature"]["unit"] == "degC"

    print("ECU B signal standardization: PASSED")

    # Test 3: Verify values are preserved
    assert standardized_b["signals"]["battery_voltage"]["value"] == 100.0
    assert standardized_b["signals"]["engine_temperature"]["value"] == 50

    print("Signal value preservation: PASSED")

    # Test 4: Verify ECU identity
    assert standardized_a["ecu_profile_id"] == "ELYNDRA_DEFAULT_001"
    assert standardized_b["ecu_profile_id"] == "ELYNDRA_VEHICLE_B"

    print("ECU profile identification: PASSED")

    print("\nALL SIGNAL STANDARDIZATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
