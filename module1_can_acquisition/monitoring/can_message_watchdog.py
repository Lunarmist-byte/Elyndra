
import math


class CANMessageWatchdog:
    """
    Monitors the arrival frequency of expected CAN messages.

    Features:
    - Tracks configured CAN IDs
    - Detects messages that have never arrived
    - Detects missing or delayed messages
    - Recovers when messages arrive again
    - Maintains message-level statistics
    """

    def __init__(self, message_rules=None):

        self.message_rules = message_rules or {}

        self.last_arrival_timestamps = {}
        self.message_status = {}

        self.total_checks = 0
        self.total_warnings = 0

        self._validate_rules()

    def _validate_rules(self):

        if not isinstance(self.message_rules, dict):
            raise ValueError(
                "Message rules must be a dictionary"
            )

        for can_id, rule in self.message_rules.items():

            if (
                not isinstance(can_id, int)
                or isinstance(can_id, bool)
                or not 0 <= can_id <= 0x1FFFFFFF
            ):
                raise ValueError(
                    f"Invalid CAN ID: {can_id}"
                )

            if not isinstance(rule, dict):
                raise ValueError(
                    f"Invalid rule for CAN ID {can_id}"
                )

            timeout = rule.get("timeout_seconds")

            if (
                not isinstance(timeout, (int, float))
                or isinstance(timeout, bool)
                or not math.isfinite(timeout)
                or timeout <= 0
            ):
                raise ValueError(
                    f"Invalid timeout for CAN ID {can_id}"
                )

    def record_frame(self, frame):

        if not hasattr(frame, "arbitration_id"):
            raise TypeError(
                "Expected a CAN frame object"
            )

        can_id = frame.arbitration_id
        timestamp = frame.timestamp

        if (
            not isinstance(timestamp, (int, float))
            or isinstance(timestamp, bool)
            or not math.isfinite(timestamp)
            or timestamp < 0
        ):
            raise ValueError("Invalid frame timestamp")

        if can_id not in self.message_rules:
            return {
                "monitored": False,
                "can_id": can_id,
                "status": "unmonitored"
            }

        previous = self.last_arrival_timestamps.get(can_id)

        # Ignore older frames for watchdog state.
        if previous is None or timestamp >= previous:

            self.last_arrival_timestamps[can_id] = timestamp
            self.message_status[can_id] = "received"

        return {
            "monitored": True,
            "can_id": can_id,
            "status": self.message_status[can_id]
        }

    def check(self, current_timestamp):

        if (
            not isinstance(current_timestamp, (int, float))
            or isinstance(current_timestamp, bool)
            or not math.isfinite(current_timestamp)
            or current_timestamp < 0
        ):
            raise ValueError("Invalid watchdog timestamp")

        warnings = []
        statuses = {}

        self.total_checks += 1

        for can_id, rule in self.message_rules.items():

            timeout = rule["timeout_seconds"]

            last_seen = self.last_arrival_timestamps.get(can_id)

            if last_seen is None:

                status = "never_received"

                warnings.append({
                    "type": "missing_can_message",
                    "can_id": can_id,
                    "message": "Expected CAN message has never arrived"
                })

            else:

                elapsed = current_timestamp - last_seen

                if elapsed < 0:
                    status = "clock_before_last_arrival"

                elif elapsed > timeout:
                    status = "timeout"

                    warnings.append({
                        "type": "can_message_timeout",
                        "can_id": can_id,
                        "elapsed_seconds": elapsed,
                        "timeout_seconds": timeout,
                        "message": "Expected CAN message is overdue"
                    })

                else:
                    status = "received"

            self.message_status[can_id] = status
            statuses[can_id] = status

        self.total_warnings += len(warnings)

        return {
            "timestamp": current_timestamp,
            "healthy": len(warnings) == 0,
            "statuses": statuses,
            "warnings": warnings,
            "warning_count": len(warnings)
        }

    def get_statistics(self):

        return {
            "total_checks": self.total_checks,
            "total_warnings": self.total_warnings,
            "monitored_messages": len(self.message_rules),
            "received_messages": len(
                self.last_arrival_timestamps
            )
        }
