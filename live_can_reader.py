
from typing import Iterator, Optional
from queue import Queue, Empty, Full
from threading import Thread, Event

import can

from can_frame import CanFrame
from can_reader import CANReader


class LiveCANReader(CANReader):
    """
    Buffered live CAN reader.

    A background thread receives CAN frames and places them
    into a bounded queue. The processing pipeline consumes
    frames independently.
    """

    def __init__(
        self,
        interface: str = "socketcan",
        channel: str = "can0",
        bitrate: Optional[int] = None,
        buffer_size: int = 10000,
    ):

        if buffer_size <= 0:
            raise ValueError("Buffer size must be positive")

        self.interface = interface
        self.channel = channel
        self.bitrate = bitrate

        self.bus = None
        self.buffer = Queue(maxsize=buffer_size)

        self.stop_event = Event()
        self.receiver_thread = None

        self.received_count = 0
        self.dropped_count = 0
        self.conversion_error_count = 0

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

        self.stop_event.clear()

        self.receiver_thread = Thread(
            target=self._receive_loop,
            daemon=True,
        )

        self.receiver_thread.start()

        print(
            f"Connected to CAN interface: "
            f"{self.interface} / {self.channel}"
        )

    def _receive_loop(self):

        while not self.stop_event.is_set():

            try:
                message = self.bus.recv(timeout=0.2)

                if message is None:
                    continue

                frame = CanFrame(
                    timestamp=message.timestamp,
                    arbitration_id=message.arbitration_id,
                    data=bytes(message.data),
                    is_extended_id=message.is_extended_id,
                    dlc=message.dlc,
                    source=f"LIVE:{self.channel}",
                )

                self.received_count += 1

                try:
                    self.buffer.put_nowait(frame)

                except Full:
                    self.dropped_count += 1

            except Exception as error:

                if not self.stop_event.is_set():
                    print("CAN reception error:", error)
                    self.conversion_error_count += 1

                    self.stop_event.set()

    def read_frames(self) -> Iterator[CanFrame]:

        if self.bus is None:
            self.connect()

        try:

            while (
                not self.stop_event.is_set()
                or not self.buffer.empty()
            ):

                try:
                    frame = self.buffer.get(timeout=0.2)
                    yield frame

                except Empty:
                    continue

        except KeyboardInterrupt:
            print("\nLive CAN reading stopped.")

        finally:
            self.close()

    def get_statistics(self):

        return {
            "received_frames": self.received_count,
            "dropped_frames": self.dropped_count,
            "conversion_errors": self.conversion_error_count,
            "buffer_size": self.buffer.qsize(),
            "buffer_capacity": self.buffer.maxsize,
        }

    def close(self):

        self.stop_event.set()

        if self.receiver_thread is not None:
            self.receiver_thread.join(timeout=2.0)
            self.receiver_thread = None

        if self.bus is not None:
            self.bus.shutdown()
            self.bus = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
