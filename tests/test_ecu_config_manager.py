
from ecu_config_manager import ECUConfigManager


def run_test():

    print("\nELYNDRA - ECU CONFIGURATION TEST")
    print("=" * 45)

    manager = ECUConfigManager()

    # Test 1: Load ECU profile
    profile = manager.load_profile("default_ecu.json")

    assert profile["profile_id"] == "ELYNDRA_DEFAULT_001"

    print("ECU profile loading: PASSED")

    # Test 2: Validate CAN settings
    assert profile["can_settings"]["bitrate"] == 500000
    assert profile["can_settings"]["max_dlc"] == 8

    print("CAN settings validation: PASSED")

    # Test 3: Verify DBC configuration
    assert profile["dbc_file"] == "dbc/sample_vehicle.dbc"

    print("DBC configuration check: PASSED")

    # Test 4: Verify active profile
    active = manager.get_active_profile()

    assert active["profile_name"] == "Elyndra Default ECU"

    print("Active ECU profile check: PASSED")

    print("\nALL ECU CONFIGURATION TESTS PASSED!")


if __name__ == "__main__":
    run_test()
