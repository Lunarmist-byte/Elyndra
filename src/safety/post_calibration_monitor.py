import math
from collections.abc import Mapping
from datetime import datetime, timezone
from numbers import Real


class PostCalibrationMonitor:
    """Checks post-calibration measurements against configured safe limits."""

    def __init__(self, metric_limits):
        if not isinstance(metric_limits, Mapping) or not metric_limits:
            raise ValueError("metric_limits must be a non-empty mapping")

        self.metric_limits = {}

        for metric, limits in metric_limits.items():
            if not isinstance(metric, str) or not metric.strip():
                raise ValueError("Metric names must be non-empty strings")

            if not isinstance(limits, Mapping):
                raise ValueError(f"Limits for {metric} must be a mapping")

            minimum = limits.get("minimum")
            maximum = limits.get("maximum")

            if (
                isinstance(minimum, bool)
                or isinstance(maximum, bool)
                or not isinstance(minimum, Real)
                or not isinstance(maximum, Real)
                or not math.isfinite(minimum)
                or not math.isfinite(maximum)
                or minimum >= maximum
            ):
                raise ValueError(f"Invalid limits configured for {metric}")

            self.metric_limits[metric] = {
                "minimum": float(minimum),
                "maximum": float(maximum),
            }

    def evaluate(self, measurements):
        timestamp = datetime.now(timezone.utc).isoformat()
        reasons = []
        checks = {}

        if not isinstance(measurements, Mapping):
            return {
                "status": "MONITORING_INVALID",
                "rollback_recommended": True,
                "reasons": ["Measurements must be a mapping"],
                "checks": {},
                "timestamp": timestamp,
            }

        for metric, limits in self.metric_limits.items():
            if metric not in measurements:
                checks[metric] = "MISSING"
                reasons.append(f"Missing measurement: {metric}")
                continue

            value = measurements[metric]

            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not math.isfinite(value)
            ):
                checks[metric] = "INVALID"
                reasons.append(f"Invalid measurement: {metric}")
                continue

            if value < limits["minimum"] or value > limits["maximum"]:
                checks[metric] = "OUT_OF_RANGE"
                reasons.append(
                    f"{metric} is outside configured safe limits"
                )
            else:
                checks[metric] = "WITHIN_RANGE"

        if reasons:
            status = (
                "MONITORING_INVALID"
                if any(value in ("MISSING", "INVALID") for value in checks.values())
                else "MONITORING_ALERT"
            )
        else:
            status = "MONITORING_OK"

        return {
            "status": status,
            "rollback_recommended": status != "MONITORING_OK",
            "reasons": reasons,
            "checks": checks,
            "timestamp": timestamp,
        }
