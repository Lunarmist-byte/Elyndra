
from ecu_config_manager import ECUConfigManager


def run_test():

    print("\nELYNDRA - MULTIPLE ECU PROFILE TEST")
    print("=" * 50)

    manager = ECUConfigManager()

    # Test 1: Discover profiles
    profiles = manager.list_profiles()

    print("Available profiles:", profiles)

    assert "default_ecu.json" in profiles
    assert "vehicle_b.json" in profiles

    print("Profile discovery: PASSED")

    # Test 2: Select first ECU
    profile_a = manager.select_profile(
        "ELYNDRA_DEFAULT_001"
    )

    assert profile_a["profile_id"] == "ELYNDRA_DEFAULT_001"
    assert profile_a["dbc_file"] == "dbc/sample_vehicle.dbc"

    print("First ECU selection: PASSED")

    # Test 3: Switch to second ECU
    profile_b = manager.select_profile(
        "ELYNDRA_VEHICLE_B"
    )

    assert profile_b["profile_id"] == "ELYNDRA_VEHICLE_B"
    assert profile_b["dbc_file"] == "dbc/second_vehicle.dbc"

    print("Second ECU selection: PASSED")

    # Test 4: Verify active profile
    active = manager.get_active_profile()

    assert active["profile_id"] == "ELYNDRA_VEHICLE_B"

    print("Active profile switching: PASSED")

    # Test 5: Unknown profile
    try:
        manager.select_profile("UNKNOWN_ECU")
        raise AssertionError("Unknown profile was accepted")

    except ValueError:
        print("Unknown profile rejection: PASSED")

    print("\nALL MULTIPLE ECU PROFILE TESTS PASSED!")


if __name__ == "__main__":
    run_test()
