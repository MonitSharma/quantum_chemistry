"""Fail-closed phase-two preflight; no provider job is created here."""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.phase2_protocol import load_authorization, verify_pilot_ancestry


def _python_command(*args: str) -> list[str]:
    """Run checks in the scientific WSL environment when launched from Windows."""
    if os.name != "nt":
        return [sys.executable, *args]
    wsl_root = "/mnt/" + str(ROOT)[0].lower() + str(ROOT)[2:].replace("\\", "/")
    command = "cd %s && .venv-qtm/bin/python %s" % (
        shlex.quote(wsl_root),
        " ".join(shlex.quote(arg) for arg in args),
    )
    return ["wsl", "bash", "-lc", command]


def main() -> int:
    auth = load_authorization()
    verify_pilot_ancestry(auth["immutable_pilot_commit"])
    tests = subprocess.run(_python_command("-m", "pytest", "-q"), capture_output=True, text=True, check=False)
    validator = subprocess.run(_python_command("scripts/validation/validate_result_package.py"), capture_output=True, text=True, check=False)
    result = {
        "schema_version": 1,
        "target": auth["target"],
        "physical_execution_allowed": auth["physical_execution_allowed"],
        "tests_passed": tests.returncode == 0,
        "tests_output_tail": tests.stdout[-2000:] + tests.stderr[-2000:],
        "pilot_validator_passed": validator.returncode == 0,
        "pilot_validator_output_tail": validator.stdout[-2000:] + validator.stderr[-2000:],
        "provider_jobs_submitted": 0,
    }
    Path("results/budget_sqd_2fe2s/phase2_preflight.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if tests.returncode != 0 or validator.returncode != 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
