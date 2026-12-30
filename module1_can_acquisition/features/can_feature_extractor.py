
from collections import Counter, defaultdict
from math import floor


class CANFeatureExtractor:
    """
    Extracts signal-independent CAN traffic features
    using fixed time windows.

    Input: Standard CanFrame objects.
    Output: One feature record per non-empty time window.
    """

    def __init__(self, window_seconds=1.0):

        if window_seconds <= 0:
            raise ValueError("Window size must be positive")

        self.window_seconds = window_seconds

    def extract(self, frames):

        current_window = None

        frame_count = 0
        id_counts = Counter()

        normal_frames = 0
        attack_frames = 0
        unlabeled_frames = 0

        interval_sums = defaultdict(float)
        interval_counts = Counter()

        last_timestamp = {}
        out_of_order_count = 0

        for frame in frames:

            timestamp = frame.timestamp
            can_id = frame.arbitration_id

            window_number = floor(
                timestamp / self.window_seconds
            )

            if current_window is None:
                current_window = window_number

            elif window_number != current_window:

                if window_number < current_window:
                    raise ValueError(
                        "Frames must be supplied in timestamp order"
                    )

                yield self._build_features(
                    current_window,
                    frame_count,
                    normal_frames,
                    attack_frames,
                    unlabeled_frames,
                    id_counts,
                    interval_sums,
                    interval_counts,
                    out_of_order_count
                )

                current_window = window_number
                frame_count = 0
                id_counts = Counter()

                normal_frames = 0
                attack_frames = 0
                unlabeled_frames = 0

                interval_sums = defaultdict(float)
                interval_counts = Counter()
                out_of_order_count = 0

            frame_count += 1
            id_counts[can_id] += 1

            # Count frame labels.
            label = (frame.label or "unknown").strip().upper()

            if label == "R":
                normal_frames += 1

            elif label == "T":
                attack_frames += 1

            else:
                unlabeled_frames += 1

            # Calculate inter-arrival time for each CAN ID.
            if can_id in last_timestamp:

                interval = timestamp - last_timestamp[can_id]

                if interval >= 0:
                    interval_sums[can_id] += interval
                    interval_counts[can_id] += 1

                else:
                    out_of_order_count += 1

            last_timestamp[can_id] = timestamp

        # Emit the final window.
        if current_window is not None:

            yield self._build_features(
                current_window,
                frame_count,
                normal_frames,
                attack_frames,
                unlabeled_frames,
                id_counts,
                interval_sums,
                interval_counts,
                out_of_order_count
            )

    def _build_features(
        self,
        window_number,
        frame_count,
        normal_frames,
        attack_frames,
        unlabeled_frames,
        id_counts,
        interval_sums,
        interval_counts,
        out_of_order_count
    ):

        average_interarrival = {}

        for can_id, count in interval_counts.items():

            average_interarrival[hex(can_id)] = (
                interval_sums[can_id] / count
            )

        if normal_frames > 0 and attack_frames > 0:
            window_label = "mixed"

        elif attack_frames > 0:
            window_label = "attack"

        elif normal_frames > 0:
            window_label = "normal"

        else:
            window_label = "unlabeled"

        return {
            "window_start": (
                window_number * self.window_seconds
            ),

            "window_end": (
                (window_number + 1) * self.window_seconds
            ),

            "total_frames": frame_count,
            "normal_frames": normal_frames,
            "attack_frames": attack_frames,
            "unlabeled_frames": unlabeled_frames,
            "window_label": window_label,

            "unique_can_ids": len(id_counts),

            "frames_per_can_id": {
                hex(can_id): count
                for can_id, count in id_counts.items()
            },

            "average_interarrival_seconds": average_interarrival,

            "out_of_order_timestamps": out_of_order_count,
        }
