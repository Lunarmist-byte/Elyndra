
from typing import Iterator, Optional
from queue import Queue, Empty, Full
from threading import Thread, Event, Lock, current_thread

import can

from can_frame import CanFrame
from can_reader import CANReader


class LiveCANReader(CANReader):
    """
    Buffered live CAN reader.

    A background thread receives CAN frames and places them
    into a bounded queue. The processing pipeline consumes
    frames independently.

    Buffer policy:
        When the buffer is full, the newest incoming frame
        is dropped. Existing buffered frames are preserved.
    """

    def __init__(
        self,
        interface: str = "socketcan",
        channel: str = "can0",
        bitrate: Optional[int] = None,
        buffer_size: int = 10000,
    ):

        # Validate buffer size
        if isinstance(buffer_size, bool) or not isinstance(
            buffer_size, int
        ):
            raise TypeError("Buffer size must be an integer")

        if buffer_size <= 0:
            raise ValueError("Buffer size must be positive")

        self.interface = interface
        self.channel = channel
        self.bitrate = bitrate

        self.bus = None
        self.buffer = Queue(maxsize=buffer_size)

        self.stop_event = Event()
        self.receiver_thread = None

        # Statistics
        self.received_count = 0
        self.dropped_count = 0
        self.conversion_error_count = 0
        self.reception_error_count = 0

        self.last_error = None

        # Thread-safety locks
        self._stats_lock = Lock()
        self._lifecycle_lock = Lock()

    def connect(self):
        """
        Connect to the CAN interface and start the receiver thread.

        Repeated calls while already connected do not create
        additional receiver threads.
        """

        with self._lifecycle_lock:

            if self.receiver_thread is not None:

                if self.receiver_thread.is_alive():

                    if not self.stop_event.is_set():
                        return

                    raise RuntimeError(
                        "Previous CAN receiver thread is still stopping"
                    )

                # Previous receiver thread has finished.
                old_bus = self.bus

                self.receiver_thread = None
                self.bus = None

                if old_bus is not None:
                    try:
                        old_bus.shutdown()
                    except Exception:
                        pass

            elif self.bus is not None:

                # Clean up an unused or partially retained bus.
                old_bus = self.bus
                self.bus = None

                try:
                    old_bus.shutdown()
                except Exception:
                    pass

            config = {
                "interface": self.interface,
                "channel": self.channel,
            }

            if self.bitrate is not None:
                config["bitrate"] = self.bitrate

            # Create the CAN connection.
            new_bus = can.Bus(**config)

            self.bus = new_bus
            self.stop_event.clear()

            thread = Thread(
                target=self._receive_loop,
                args=(new_bus,),
                daemon=True,
                name="Elyndra-CAN-Receiver",
            )

            self.receiver_thread = thread

            try:
                thread.start()

            except Exception:
                self.stop_event.set()

                try:
                    new_bus.shutdown()
                except Exception:
                    pass

                self.bus = None
                self.receiver_thread = None

                raise

        print(
            f"Connected to CAN interface: "
            f"{self.interface} / {self.channel}"
        )

    def _receive_loop(self, bus):
        """
        Continuously receive CAN messages.

        Reception errors stop the receiver.
        Individual frame conversion errors are counted and skipped.
        """

        while not self.stop_event.is_set():

            # Receive a CAN message.
            try:
                message = bus.recv(timeout=0.2)

            except Exception as error:

                if not self.stop_event.is_set():

                    with self._stats_lock:
                        self.reception_error_count += 1
                        self.last_error = str(error)

                    print("CAN reception error:", error)
                    self.stop_event.set()

                break

            if message is None:
                continue

            with self._stats_lock:
                self.received_count += 1

            # Convert the message into our standard CanFrame.
            try:

                frame = CanFrame(
                    timestamp=message.timestamp,
                    arbitration_id=message.arbitration_id,
                    data=bytes(message.data),
                    is_extended_id=message.is_extended_id,
                    dlc=message.dlc,
                    source=f"LIVE:{self.channel}",
                )

            except Exception as error:

                with self._stats_lock:
                    self.conversion_error_count += 1
                    self.last_error = str(error)

                print("CAN frame conversion error:", error)
                continue

            # Add the frame to the bounded buffer.
            try:
                self.buffer.put_nowait(frame)

            except Full:

                with self._stats_lock:
                    self.dropped_count += 1

    def read_frames(self) -> Iterator[CanFrame]:
        """
        Yield buffered CAN frames one by one.

        Automatically connects if necessary and drains remaining
        buffered frames before finishing.
        """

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
        """
        Return a thread-safe snapshot of reader statistics.
        """

        with self._stats_lock:

            statistics = {
                "received_frames": self.received_count,
                "dropped_frames": self.dropped_count,
                "conversion_errors": self.conversion_error_count,
                "reception_errors": self.reception_error_count,
                "last_error": self.last_error,
                "buffer_size": self.buffer.qsize(),
                "buffer_capacity": self.buffer.maxsize,
            }

        return statistics

    def close(self):
        """
        Stop reception, shut down the bus and join the receiver thread.

        If the thread does not stop within the timeout, its reference
        is retained to prevent another receiver from being started.
        """

        with self._lifecycle_lock:

            self.stop_event.set()

            bus = self.bus
            thread = self.receiver_thread

        # Shut down the bus to help unblock a pending receive call.
        if bus is not None:

            try:
                bus.shutdown()
            except Exception as error:

                with self._stats_lock:
                    self.last_error = str(error)

        # Do not attempt to join the current thread.
        if (
            thread is not None
            and thread is not current_thread()
        ):

            thread.join(timeout=2.0)

        with self._lifecycle_lock:

            if thread is None or not thread.is_alive():

                if self.receiver_thread is thread:
                    self.receiver_thread = None

                if self.bus is bus:
                    self.bus = None

            else:
                print(
                    "Warning: CAN receiver thread has not stopped yet."
                )

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
