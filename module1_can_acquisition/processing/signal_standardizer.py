
class SignalStandardizer:
    """
    Converts ECU-specific decoded signal names into
    Elyndra's common signal format.

    Preserves raw CAN frame information for downstream
    quality monitoring and diagnostics.
    """

    def standardize(self, decoded_data, ecu_profile):

        if not isinstance(decoded_data, dict):
            raise TypeError(
                "decoded_data must be a dictionary"
            )

        if not isinstance(ecu_profile, dict):
            raise TypeError(
                "ecu_profile must be a dictionary"
            )

        profile_signals = ecu_profile.get("signals", {})

        if not isinstance(profile_signals, dict):
            raise ValueError(
                "ECU profile signals must be a dictionary"
            )

        standardized_signals = {}
        unmapped_signals = {}

        decoded_signals = decoded_data.get("signals", {})

        if not isinstance(decoded_signals, dict):
            raise ValueError(
                "Decoded signals must be a dictionary"
            )

        for original_name, value in decoded_signals.items():

            signal_config = profile_signals.get(original_name)

            if signal_config is None:
                unmapped_signals[original_name] = value
                continue

            standard_name = signal_config.get("standard_name")

            if (
                not isinstance(standard_name, str)
                or not standard_name.strip()
            ):
                unmapped_signals[original_name] = value
                continue

            standardized_signals[standard_name] = {
                "value": value,
                "unit": signal_config.get("unit", ""),
                "description": signal_config.get(
                    "description", ""
                ),
                "source_name": original_name
            }

        return {
            "timestamp": decoded_data.get("timestamp"),
            "can_id": decoded_data.get("can_id"),
            "can_id_hex": decoded_data.get("can_id_hex"),
            "is_extended_id": decoded_data.get("is_extended_id"),
            "dlc": decoded_data.get("dlc"),
            "raw_data": decoded_data.get("raw_data"),
            "source": decoded_data.get("source"),

            "ecu_profile_id": ecu_profile.get("profile_id"),
            "ecu_profile_name": ecu_profile.get("profile_name"),

            "decoded": decoded_data.get("decoded", False),
            "message_name": decoded_data.get("message_name"),

            "signals": standardized_signals,
            "unmapped_signals": unmapped_signals,
            "error": decoded_data.get("error")
        }
