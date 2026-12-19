
import subprocess
import sys
import os
from pathlib import Path


TEST_FILES = [
    "test_can_logger.py",
    "test_can_replay.py",
    "test_csv_generalization.py",
    "test_csv_payload_variants.py",
    "test_automatic_watchdog.py",
    "test_can_id_signal_monitor.py",
    "test_can_message_watchdog.py",
    "test_decoder_extended.py",
    "test_ecu_config_manager.py",
    "test_ecu_decoder_integration.py",
    "test_invalid_can_frames.py",
    "test_live_buffer_overflow.py",
    "test_live_can_error_handling.py",
    "test_live_pipeline_integration.py",
    "test_live_watchdog_recovery.py",
    "test_multiple_dbc.py",
    "test_multiple_ecu_profiles.py",
    "test_pipeline_ecu_integration.py",
    "test_pipeline_quality.py",
    "test_pipeline_standardization.py",
    "test_pipeline_watchdog.py",
    "test_signal_quality_monitor.py",
    "test_signal_standardizer.py",
    "test_timestamp_clock_reset.py",
]


def main():
    project_dir = Path(__file__).resolve().parent
    test_dir = project_dir / "tests"

    passed = []
    failed = []
    missing = []

    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(project_dir)
        if not existing_pythonpath
        else str(project_dir) + os.pathsep + existing_pythonpath
    )

    print("\nELYNDRA - MODULE 1 REGRESSION TEST RUNNER")
    print("=" * 65)

    for test_file in TEST_FILES:
        test_path = test_dir / test_file

        if not test_path.exists():
            missing.append(test_file)
            print(f"\nMISSING: {test_file}")
            continue

        print(f"\nRUNNING: {test_file}")
        print("-" * 65)

        try:
            result = subprocess.run(
                [sys.executable, str(test_path)],
                cwd=project_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.stdout:
                print(result.stdout)

            if result.stderr:
                print("ERROR OUTPUT:")
                print(result.stderr)

            if result.returncode == 0:
                passed.append(test_file)
                print(f"RESULT: PASSED - {test_file}")
            else:
                failed.append(test_file)
                print(f"RESULT: FAILED - {test_file}")

        except subprocess.TimeoutExpired:
            failed.append(test_file)
            print(f"RESULT: TIMEOUT - {test_file}")

        except Exception as error:
            failed.append(test_file)
            print(f"RESULT: ERROR - {error}")

    print("\n" + "=" * 65)
    print("MODULE 1 REGRESSION SUMMARY")
    print("=" * 65)

    print("Passed:", len(passed))
    print("Failed:", len(failed))
    print("Missing:", len(missing))
    print("Total selected:", len(TEST_FILES))

    if failed:
        print("\nFAILED TESTS:")
        for name in failed:
            print("-", name)

    if missing:
        print("\nMISSING TEST FILES:")
        for name in missing:
            print("-", name)

    if not failed and not missing:
        print("\nALL SELECTED REGRESSION TESTS PASSED!")

    print("=" * 65)


if __name__ == "__main__":
    main()
