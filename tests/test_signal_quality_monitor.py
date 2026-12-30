
from signal_quality_monitor import SignalQualityMonitor


def run_test():

    print("\nELYNDRA - SIGNAL QUALITY MONITOR TEST")
    print("=" * 55)

    rules = {
        "engine_speed": {
            "min_value": 0,
            "max_value": 8000,
            "stale_after_seconds": 1.0
        },
        "vehicle_speed": {
            "min_value": 0,
            "max_value": 300,
            "stale_after_seconds": 1.0
        }
    }

    # Test 1: Valid signals
    monitor = SignalQualityMonitor(signal_rules=rules)

    result = monitor.check({
        "timestamp": 1000.0,
        "signals": {
            "engine_speed": {"value": 1500},
            "vehicle_speed": {"value": 60}
        }
    })

    assert result["quality_ok"] is True
    print("Valid signal detection: PASSED")

    # Test 2: Missing signals
    missing_monitor = SignalQualityMonitor(signal_rules=rules)

    result = missing_monitor.check({
        "timestamp": 1000.0,
        "signals": {}
    })

    missing_names = {
        warning["signal"]
        for warning in result["warnings"]
        if warning["type"] == "missing_signal"
    }

    assert missing_names == {"engine_speed", "vehicle_speed"}
    print("Missing signal detection: PASSED")

    # Test 3: Previously received signal becomes stale
    stale_monitor = SignalQualityMonitor(signal_rules=rules)

    stale_monitor.check({
        "timestamp": 1000.0,
        "signals": {
            "engine_speed": {"value": 1500},
            "vehicle_speed": {"value": 60}
        }
    })

    result = stale_monitor.check({
        "timestamp": 1001.5,
        "signals": {}
    })

    stale_names = {
        warning["signal"]
        for warning in result["warnings"]
        if warning["type"] == "stale_signal"
    }

    assert stale_names == {"engine_speed", "vehicle_speed"}
    print("Stale signal detection: PASSED")

    # Test 4: Out-of-range signal
    result = monitor.check({
        "timestamp": 1003.0,
        "signals": {
            "engine_speed": {"value": 9000},
            "vehicle_speed": {"value": 60}
        }
    })

    assert any(
        warning["type"] == "above_configured_range"
        for warning in result["warnings"]
    )

    print("Out-of-range detection: PASSED")

    # Test 5: Possible duplicate frame
    duplicate_monitor = SignalQualityMonitor(
        signal_rules={},
        duplicate_window_seconds=0.001
    )

    duplicate_monitor.check({
        "timestamp": 2000.0,
        "can_id": 848,
        "raw_data": "01 02 03",
        "signals": {}
    })

    result = duplicate_monitor.check({
        "timestamp": 2000.0005,
        "can_id": 848,
        "raw_data": "01 02 03",
        "signals": {}
    })

    assert any(
        warning["type"] == "possible_duplicate_frame"
        for warning in result["warnings"]
    )

    print("Possible duplicate detection: PASSED")

    # Test 6: Out-of-order timestamp
    order_monitor = SignalQualityMonitor(signal_rules={})

    order_monitor.check({
        "timestamp": 3000.0,
        "signals": {}
    })

    result = order_monitor.check({
        "timestamp": 2999.0,
        "signals": {}
    })

    assert any(
        warning["type"] == "out_of_order_timestamp"
        for warning in result["warnings"]
    )

    print("Out-of-order timestamp detection: PASSED")

    # Test 7: Signal value is not numeric
    result = monitor.check({
        "timestamp": 1004.0,
        "signals": {
            "engine_speed": {"value": "unknown"},
            "vehicle_speed": {"value": 60}
        }
    })

    assert any(
        warning["type"] == "invalid_signal_value"
        for warning in result["warnings"]
    )

    print("Invalid signal value detection: PASSED")

    # Test 8: Signal format is invalid
    result = monitor.check({
        "timestamp": 1005.0,
        "signals": {
            "engine_speed": "1500 rpm",
            "vehicle_speed": {"value": 60}
        }
    })

    assert any(
        warning["type"] == "invalid_signal_format"
        for warning in result["warnings"]
    )

    print("Invalid signal format detection: PASSED")

    print("\nALL 8 SIGNAL QUALITY TESTS PASSED!")


if __name__ == "__main__":
    run_test()
