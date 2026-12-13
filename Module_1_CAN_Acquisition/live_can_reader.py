
from typing import Iterator, Optional

import can

from can_frame import CanFrame
from can_reader import CANReader


class LiveCANReader(CANReader):
    """
    Reads CAN frames from a live CAN interface.

    Supports interfaces provided by python-can,
    such as virtual CAN and SocketCAN.
    """

    def __init__(
        self,
        interface: str = "socketcan",
        channel: str = "can0",
        bitrate: Optional[int] = None,
    ):
        self.interface = interface
        self.channel = channel
        self.bitrate = bitrate
        self.bus = None

    def connect(self):
        if self.bus is not None:
            return

        config = {
            "interface": self.interface,
            "channel": self.channel,
        }

        if self.bitrate is not None:
            config["bitrate"] = self.bitrate

        self.bus = can.Bus(**config)

        print(
            f"Connected to CAN interface: "
            f"{self.interface} / {self.channel}"
        )

    def read_frames(self) -> Iterator[CanFrame]:

        if self.bus is None:
            self.connect()

        try:
            while True:
                message = self.bus.recv(timeout=1.0)

                if message is None:
                    continue

                yield CanFrame(
                    timestamp=message.timestamp,
                    arbitration_id=message.arbitration_id,
                    data=bytes(message.data),
                    is_extended_id=message.is_extended_id,
                    dlc=message.dlc,
                    source=f"LIVE:{self.channel}",
                )

        except KeyboardInterrupt:
            print("\nLive CAN reading stopped.")

    def close(self):
        if self.bus is not None:
            self.bus.shutdown()
            self.bus = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
