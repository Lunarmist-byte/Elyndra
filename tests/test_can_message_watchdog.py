
from can_frame import CanFrame
from can_message_watchdog import CANMessageWatchdog


def run_test():

    print("\nELYNDRA - CAN MESSAGE WATCHDOG TEST")
    print("=" * 55)

    rules = {
        0x350: {"timeout_seconds": 1.0},
        0x351: {"timeout_seconds": 2.0}
    }

    watchdog = CANMessageWatchdog(message_rules=rules)

    # Test 1: Message never received
    result = watchdog.check(1000.0)

    assert any(
        warning["type"] == "missing_can_message"
        and warning["can_id"] == 0x350
        for warning in result["warnings"]
    )

    print("Never-received message detection: PASSED")

    # Test 2: Receive expected CAN message
    frame = CanFrame(
        timestamp=1000.5,
        arbitration_id=0x350,
        data=bytes.fromhex("01 02 03 04 05 06 07 08"),
        source="test"
    )

    result = watchdog.record_frame(frame)

    assert result["monitored"] is True
    assert result["status"] == "received"

    print("CAN message arrival tracking: PASSED")

    # Test 3: Message within timeout
    result = watchdog.check(1001.0)

    assert result["statuses"][0x350] == "received"

    print("Healthy message interval detection: PASSED")

    # Test 4: Message timeout
    result = watchdog.check(1002.0)

    assert any(
        warning["type"] == "can_message_timeout"
        and warning["can_id"] == 0x350
        for warning in result["warnings"]
    )

    print("CAN message timeout detection: PASSED")

    # Test 5: Message recovery
    recovery_frame = CanFrame(
        timestamp=1002.1,
        arbitration_id=0x350,
        data=bytes.fromhex("01 02 03 04 05 06 07 08"),
        source="test"
    )

    watchdog.record_frame(recovery_frame)

    result = watchdog.check(1002.2)

    assert result["statuses"][0x350] == "received"

    print("CAN message recovery: PASSED")

    # Test 6: Unmonitored CAN ID
    unknown_frame = CanFrame(
        timestamp=1002.3,
        arbitration_id=0x200,
        data=bytes.fromhex("01 02 03 04"),
        source="test"
    )

    result = watchdog.record_frame(unknown_frame)

    assert result["monitored"] is False

    print("Unmonitored CAN ID handling: PASSED")

    # Test 7: Independent monitoring
    result = watchdog.check(1003.0)

    assert result["statuses"][0x350] == "received"
    assert result["statuses"][0x351] == "never_received"

    print("Independent CAN message monitoring: PASSED")

    # Test 8: Statistics
    stats = watchdog.get_statistics()

    assert stats["monitored_messages"] == 2
    assert stats["received_messages"] == 1

    print("Watchdog statistics: PASSED")

    print("\nALL CAN MESSAGE WATCHDOG TESTS PASSED!")


if __name__ == "__main__":
    run_test()
