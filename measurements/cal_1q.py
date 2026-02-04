from dataclasses import dataclass
from typing import Any
from measurements.base import BaseMeasurement, BaseResult


class Rabi(BaseMeasurement):

    category    = "1Q Calibration"
    description = "Applies pulses of increasing width to qubits' drive channels."
    color       = "#E11AAA"

    @dataclass
    class Result(BaseResult):
        """
        Fields available in edge conditions:
            result.scale_factor – fit amplitude (0–1); repeat until stable
            result.frequency    – fitted Rabi frequency (MHz)
            result.decay_rate   – T2* decay rate (µs⁻¹)
            result.points       – number of data points used
            result.timestamp    – epoch seconds (set automatically)
        """
        scale_factor: float = 0.0
        frequency:    float = 0.0
        decay_rate:   float = 0.0
        points:       int   = 0

    def __init__(
        self,
        drive_rate: float = 5e6,
        width: float = 0.25e-6,
        pts: int = 11
    ):
        super().__init__()
        self.drive_rate = drive_rate
        self.width = width
        self.pts = pts

    def execute(self, **kwargs) -> Any:
        return "Rabi"
    
# class Ramsey(BaseMeasurement):

#     category    = "1Q Calibration"
#     description = "Puts a variable delay between a XPi2 and YPi2."
#     color       = "#E11AAA"

#     def __init__(
#         self,
#         detuning: float = 5e6,
#         width: float = 0.25e-6,
#         pts: int = 11
#     ):
#         super().__init__()
#         self.detuning = detuning
#         self.width = width
#         self.pts = pts

#     def execute(self, **kwargs) -> Any:
#         return "Ramsey"