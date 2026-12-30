
import can

from collections import Counter
from can_replay import CANReplayer


def main():

    channel = "elyndra_replay_test"
    expected_frames = 1000

    receiver = can.Bus(
        interface="virtual",
        channel=channel,
        receive_own_messages=False,
    )

    replayer = CANReplayer(
        file_path="logs/live_pipeline_test.csv",
        interface="virtual",
        channel=channel,
        speed=1.0,
    )

    print("ELYNDRA - CAN REPLAY VERIFICATION")
    print("=" * 50)

    try:

        print("Replaying recorded CAN traffic...")

        replayed = replayer.replay()

        received = []
        received_ids = Counter()

        while True:

            message = receiver.recv(timeout=1.0)

            if message is None:
                break

            received.append(message)
            received_ids[hex(message.arbitration_id)] += 1

        print("\nREPLAY RESULTS")
        print("-" * 50)

        print("Expected frames:", expected_frames)
        print("Frames replayed:", replayed)
        print("Frames received:", len(received))

        print("\nCAN ID DISTRIBUTION")
        print(dict(received_ids))

        assert replayed == expected_frames
        assert len(received) == expected_frames

        assert received_ids == Counter({
            "0x350": 250,
            "0x2c0": 250,
            "0x180": 250,
            "0x420": 250,
        })

        print("\nCAN REPLAY TEST PASSED!")

    finally:
        receiver.shutdown()


if __name__ == "__main__":
    main()
