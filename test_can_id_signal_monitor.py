
from signal_quality_monitor import SignalQualityMonitor


def run_test():

    print("\nELYNDRA - CAN-ID-SPECIFIC SIGNAL MONITOR TEST")
    print("=" * 60)

    rules = {
        "engine_speed": {
            "can_id": 0x350,
            "min_value": 0,
            "max_value": 8000,
            "stale_after_seconds": 1.0
        },
        "vehicle_speed": {
            "can_id": 0x351,
            "min_value": 0,
            "max_value": 300,
            "stale_after_seconds": 1.0
        }
    }

    monitor = SignalQualityMonitor(signal_rules=rules)

    # Test 1: Unrelated CAN ID must not trigger missing signals
    result = monitor.check({
        "timestamp": 1000.0,
        "can_id": 0x200,
        "signals": {}
    })

    assert not any(
        warning["type"] == "missing_signal"
        for warning in result["warnings"]
    )

    print("Unrelated CAN ID filtering: PASSED")

    # Test 2: Expected CAN ID with missing signal
    result = monitor.check({
        "timestamp": 1000.5,
        "can_id": 0x350,
        "signals": {}
    })

    assert any(
        warning["type"] == "missing_signal"
        and warning["signal"] == "engine_speed"
        for warning in result["warnings"]
    )

    assert not any(
        warning.get("signal") == "vehicle_speed"
        for warning in result["warnings"]
    )

    print("CAN-ID-specific missing signal detection: PASSED")

    # Test 3: Receive engine speed successfully
    result = monitor.check({
        "timestamp": 1001.0,
        "can_id": 0x350,
        "signals": {
            "engine_speed": {"value": 1800}
        }
    })

    assert result["signal_status"]["engine_speed"] == "received"

    print("Expected CAN-ID signal reception: PASSED")

    # Test 4: Another CAN ID must not trigger engine-speed stale warning
    result = monitor.check({
        "timestamp": 1001.5,
        "can_id": 0x351,
        "signals": {
            "vehicle_speed": {"value": 60}
        }
    })

    assert not any(
        warning["type"] == "stale_signal"
        and warning["signal"] == "engine_speed"
        for warning in result["warnings"]
    )

    print("Unrelated CAN ID stale-check isolation: PASSED")

    # Test 5: Engine speed becomes stale when its CAN ID arrives
    result = monitor.check({
        "timestamp": 1002.5,
        "can_id": 0x350,
        "signals": {}
    })

    assert any(
        warning["type"] == "stale_signal"
        and warning["signal"] == "engine_speed"
        for warning in result["warnings"]
    )

    print("CAN-ID-specific stale signal detection: PASSED")

    # Test 6: Vehicle speed is independently monitored
    result = monitor.check({
        "timestamp": 1003.0,
        "can_id": 0x351,
        "signals": {}
    })

    assert any(
        warning["type"] == "stale_signal"
        and warning["signal"] == "vehicle_speed"
        for warning in result["warnings"]
    )

    print("Independent signal monitoring: PASSED")

    print("\nALL CAN-ID-SPECIFIC TESTS PASSED!")


if __name__ == "__main__":
    run_test()
