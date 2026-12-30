"""Member 4 integration layer for vehicle diagnosis and safety checks."""

from dataclasses import dataclass
from typing import Any, Callable, Mapping

import pandas as pd

from src.generalization.ood_detection import OODDetector


@dataclass
class VehiclePipelineResult:
    """Structured result returned by the integrated pipeline."""

    status: str
    ood_predictions: pd.DataFrame
    diagnosis: Any = None
    safety_approved: bool = False
    message: str = ""


class VehiclePipeline:
    """Coordinate OOD detection, diagnosis and safety validation.

    The diagnosis and safety functions are injected through the constructor.
    This keeps the integration independent of other members' implementations.
    """

    def __init__(
        self,
        ood_detector: OODDetector,
        diagnosis_function: Callable[[pd.DataFrame], Any],
        safety_validator: Callable[[Any], bool],
    ) -> None:
        if not callable(diagnosis_function):
            raise TypeError("diagnosis_function must be callable.")

        if not callable(safety_validator):
            raise TypeError("safety_validator must be callable.")

        self.ood_detector = ood_detector
        self.diagnosis_function = diagnosis_function
        self.safety_validator = safety_validator

    def process(self, vehicle_data: pd.DataFrame) -> VehiclePipelineResult:
        """Run OOD detection before diagnosis and safety validation."""

        if not isinstance(vehicle_data, pd.DataFrame):
            raise TypeError("vehicle_data must be a pandas DataFrame.")

        if vehicle_data.empty:
            raise ValueError("vehicle_data cannot be empty.")

        # Stage 1: Detect unfamiliar vehicle operating conditions.
        ood_result = self.ood_detector.predict(vehicle_data)

        if (ood_result.predictions["status"] == "OUT_OF_DISTRIBUTION").any():
            return VehiclePipelineResult(
                status="REJECTED_OOD",
                ood_predictions=ood_result.predictions,
                message="OOD data detected. Diagnosis was not executed.",
            )

        # Stage 2: Run the connected diagnosis module.
        diagnosis = self.diagnosis_function(vehicle_data.copy())

        if not isinstance(diagnosis, Mapping):
            raise TypeError("Diagnosis function must return a mapping.")

        # Stage 3: Validate the diagnosis result with the safety gate.
        approved = self.safety_validator(diagnosis)

        if not isinstance(approved, bool):
            raise TypeError(
                "Safety validator must return an explicit boolean."
            )
        if not approved:
            return VehiclePipelineResult(
                status="REJECTED_SAFETY",
                ood_predictions=ood_result.predictions,
                diagnosis=diagnosis,
                safety_approved=False,
                message="Safety validation rejected the diagnosis result.",
            )

        return VehiclePipelineResult(
            status="COMPLETED",
            ood_predictions=ood_result.predictions,
            diagnosis=diagnosis,
            safety_approved=True,
            message="Diagnosis and safety validation completed.",
        )
