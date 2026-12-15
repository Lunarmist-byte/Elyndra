
from pathlib import Path
from typing import Optional, Union

import cantools

from can_frame import CanFrame


class CANDecoder:
    """
    Generalized CAN decoder.

    Supports:
    - Standard and extended CAN IDs
    - Configurable DBC files
    - Unknown CAN ID preservation
    - Payload and DLC validation
    - Consistent decoded signal output
    """

    def __init__(self, dbc_path: Optional[Union[str, Path]] = None):

        self.db = None
        self.dbc_path = None

        if dbc_path is not None:
            self.load_dbc(dbc_path)

    def load_dbc(self, dbc_path: Union[str, Path]):
        """Load or replace the active DBC configuration."""

        path = Path(dbc_path)

        if not path.is_file():
            raise FileNotFoundError(f"DBC file not found: {path}")

        database = cantools.database.load_file(str(path))

        self.db = database
        self.dbc_path = str(path)

    def unload_dbc(self):
        """Disable DBC decoding while preserving raw CAN processing."""

        self.db = None
        self.dbc_path = None

    def decode(self, frame: CanFrame) -> dict:

        result = {
            "timestamp": frame.timestamp,
            "can_id": frame.arbitration_id,
            "can_id_hex": hex(frame.arbitration_id),
            "is_extended_id": frame.is_extended_id,
            "dlc": frame.dlc,
            "source": frame.source,
            "raw_data": frame.data.hex(" "),
            "decoded": False,
            "message_name": None,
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

            if message.is_extended_frame != frame.is_extended_id:
                result["error"] = "CAN ID format does not match DBC"
                return result

            if len(frame.data) != message.length:
                result["error"] = (
                    f"Payload length mismatch: expected "
                    f"{message.length}, received {len(frame.data)}"
                )
                return result

            signals = message.decode(
                frame.data,
                decode_choices=False,
                allow_truncated=False,
            )

            result["decoded"] = True
            result["message_name"] = message.name
            result["signals"] = signals

        except KeyError:
            result["error"] = "CAN ID not found in DBC"

        except Exception as error:
            result["error"] = str(error)

        return result
