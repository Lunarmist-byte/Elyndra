"""Run standalone dataset integration tests against files in data/."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = [
    "test_all_attack_datasets.py",
    "test_attack_features.py",
    "test_can_pipeline.py",
    "test_dos_pipeline.py",
    "test_full_dataset.py",
    "test_fuzzy_pipeline.py",
    "test_gear_pipeline.py",
    "test_hcrl_attack_reader.py",
    "test_hcrl_reader.py",
    "test_normal_features.py",
    "test_normal_pipeline.py",
    "test_rpm_pipeline.py",
]


def main() -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    passed = 0
    print("HCRL DATASET TESTS")
    print("=" * 60)
    for name in TESTS:
        result = subprocess.run(
            [sys.executable, str(ROOT / "tests" / name)],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=180,
        )
        output = (result.stdout + result.stderr).strip()
        last = output.splitlines()[-1] if output else ""
        status = "PASS" if result.returncode == 0 else "FAIL"
        passed += result.returncode == 0
        print(f"{status:4}  tests/{name:<30} {last[:60]}")
    print("=" * 60)
    print(f"Summary: {passed}/{len(TESTS)} dataset tests passed")
    return 0 if passed == len(TESTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
