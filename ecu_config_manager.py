
import json
from pathlib import Path


class ECUConfigManager:
    """
    Manages multiple ECU configuration profiles for Elyndra.
    """

    def __init__(self, config_directory="ecu_configs"):
        self.project_directory = Path.cwd()
        self.config_directory = (
            self.project_directory / config_directory
        )
        self.active_profile = None

    def list_profiles(self):
        """List all available ECU profile files."""

        if not self.config_directory.is_dir():
            return []

        return sorted(
            path.name
            for path in self.config_directory.glob("*.json")
            if path.is_file()
        )

    def load_profile(self, profile_filename):
        """Load and validate an ECU profile."""

        profile_path = self.config_directory / profile_filename

        if not profile_path.is_file():
            raise FileNotFoundError(
                f"ECU profile not found: {profile_path}"
            )

        with profile_path.open("r", encoding="utf-8") as file:
            profile = json.load(file)

        self.validate_profile(profile)

        self.active_profile = profile

        return profile

    def validate_profile(self, profile):
        """Validate the ECU profile and its configuration."""

        if not isinstance(profile, dict):
            raise ValueError("ECU profile must be a JSON object")

        required_fields = [
            "profile_name",
            "profile_id",
            "ecu_type",
            "protocol",
            "can_settings",
            "dbc_file",
        ]

        for field in required_fields:
            if field not in profile:
                raise ValueError(
                    f"Missing required field: {field}"
                )

        for field in [
            "profile_name",
            "profile_id",
            "ecu_type",
            "protocol",
            "dbc_file",
        ]:
            if (
                not isinstance(profile[field], str)
                or not profile[field].strip()
            ):
                raise ValueError(
                    f"{field} must be a non-empty string"
                )

        settings = profile["can_settings"]

        if not isinstance(settings, dict):
            raise ValueError("can_settings must be an object")

        bitrate = settings.get("bitrate")

        if (
            not isinstance(bitrate, int)
            or isinstance(bitrate, bool)
            or bitrate <= 0
        ):
            raise ValueError("Invalid CAN bitrate")

        max_dlc = settings.get("max_dlc")

        if (
            not isinstance(max_dlc, int)
            or isinstance(max_dlc, bool)
            or not 0 <= max_dlc <= 8
        ):
            raise ValueError("Invalid maximum DLC")

        if not isinstance(settings.get("is_extended_id"), bool):
            raise ValueError(
                "is_extended_id must be true or false"
            )

        if "signals" in profile and not isinstance(
            profile["signals"], dict
        ):
            raise ValueError("signals must be an object")

        dbc_path = Path(profile["dbc_file"])

        if not dbc_path.is_absolute():
            dbc_path = self.project_directory / dbc_path

        if not dbc_path.is_file():
            raise FileNotFoundError(
                f"DBC file not found: {dbc_path}"
            )

        return True

    def select_profile(self, profile_id):
        """Select an ECU profile using its unique profile ID."""

        for filename in self.list_profiles():

            profile_path = self.config_directory / filename

            with profile_path.open(
                "r", encoding="utf-8"
            ) as file:
                profile = json.load(file)

            if profile.get("profile_id") == profile_id:
                return self.load_profile(filename)

        raise ValueError(
            f"ECU profile ID not found: {profile_id}"
        )

    def configure_decoder(self, decoder):
        """Load the active ECU profile's DBC into the CAN decoder."""

        if self.active_profile is None:
            raise RuntimeError(
                "No active ECU profile selected"
            )

        dbc_path = Path(self.active_profile["dbc_file"])

        if not dbc_path.is_absolute():
            dbc_path = self.project_directory / dbc_path

        if not dbc_path.is_file():
            raise FileNotFoundError(
                f"DBC file not found: {dbc_path}"
            )

        decoder.load_dbc(dbc_path)

        return str(dbc_path)

    def get_active_profile(self):
        """Return the currently selected ECU profile."""

        return self.active_profile
