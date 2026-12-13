
from pathlib import Path
from typing import Optional

import cantools

from can_frame import CanFrame


class CANDecoder:
    """
    Decodes CAN frames using a supplied DBC file.

    Unknown CAN IDs are preserved as raw frames.
    """

    def __init__(self, dbc_path: Optional[str] = None):
        self.db = None

        if dbc_path is not None:
            path = Path(dbc_path)

            if not path.is_file():
                raise FileNotFoundError(
                    f"DBC file not found: {path}"
                )

            self.db = cantools.database.load_file(str(path))

    def decode(self, frame: CanFrame) -> dict:
        result = {
            "timestamp": frame.timestamp,
            "can_id": frame.arbitration_id,
            "can_id_hex": hex(frame.arbitration_id),
            "source": frame.source,
            "raw_data": frame.data.hex(" "),
            "decoded": False,
            "signals": {},
            "error": None,
        }

        if self.db is None:
            result["error"] = "No DBC file loaded"
            return result

        try:
            message = self.db.get_message_by_frame_id(
                frame.arbitration_id
            )

            signals = message.decode(
                frame.data,
                decode_choices=False
            )

            result["decoded"] = True
            result["message_name"] = message.name
            result["signals"] = signals

        except KeyError:
            result["error"] = "CAN ID not found in DBC"

        except Exception as error:
            result["error"] = str(error)

        return result
