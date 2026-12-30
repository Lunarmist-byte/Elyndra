
import time
import can

from csv_reader import CSVReader


class CANReplayer:
    """
    Replays recorded CAN traffic through a CAN interface.
    """

    def __init__(
        self,
        file_path: str,
        interface: str = "virtual",
        channel: str = "elyndra_replay",
        speed: float = 1.0,
    ):
        if speed <= 0:
            raise ValueError("Replay speed must be greater than zero")

        self.reader = CSVReader(file_path)
        self.interface = interface
        self.channel = channel
        self.speed = speed

    def replay(self) -> int:
        count = 0
        previous_timestamp = None

        bus = can.Bus(
            interface=self.interface,
            channel=self.channel
        )

        try:
            for frame in self.reader.read_frames():

                if previous_timestamp is not None:
                    delay = (
                        frame.timestamp - previous_timestamp
                    ) / self.speed

                    if delay > 0:
                        time.sleep(delay)

                message = can.Message(
                    arbitration_id=frame.arbitration_id,
                    data=frame.data,
                    is_extended_id=frame.is_extended_id
                )

                bus.send(message)

                previous_timestamp = frame.timestamp
                count += 1

        finally:
            bus.shutdown()

        return count
