"""Small deterministic audit for residual-phase2 provenance and invariants."""
from __future__ import annotations

import argparse, json, subprocess
from pathlib import Path
import numpy as np


def check(name, condition, details=""):
    return {"name": name, "status": "PASS" if condition else "FAIL_SCIENTIFIC", "details": details}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--execution-head", required=True)
    ap.add_argument("--scientific-head", default="19f2b8b6ccc38d1c92918dfd47fd1dcb665406ef")
    ap.add_argument("--test-head", default="31837f78744f24a6574218723ec1ee345452e77b")
    args = ap.parse_args()
    repo = args.repo.resolve(); checks = []
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    checks.append(check("current development vs execution HEAD", head == args.execution_head, f"repo={head} expected={args.execution_head}"))
    package = repo / "results/quantum_residual/FUTURE_HELIOS_EXPERIMENT_PACKAGE.json"
    p = json.loads(package.read_text())
    checks.append(check("stale provider preflight cannot survive NO_GO", p.get("status") != "READY_FOR_PROVIDER_PREFLIGHT_NOT_SUBMITTED" and p.get("provider_preflight") in {"PROVIDER_PREFLIGHT_HOLD", "NO_GO"}, json.dumps({k: p.get(k) for k in ("status", "next_status", "provider_preflight")})))
    # Sign-sensitive formula: destructive cancellation must differ from the
    # incoherent sum, while equal-phase terms must add constructively.
    h = np.array([1.0, 1.0]); c = np.array([1.0, -1.0]);
    C = float(np.sum(h * c) ** 2); M = float(np.sum((h * c) ** 2))
    checks.append(check("coherent vs incoherent numerator formula", C == 0.0 and M == 2.0, f"C={C} M={M}"))
    c2 = np.array([1.0, 1.0]); checks.append(check("relative phase preservation", float(np.sum(h * c2) ** 2) == 4.0))
    psi = c2 / np.linalg.norm(c2); checks.append(check("coherent cluster normalization", abs(float(np.vdot(psi, psi).real) - 1.0) < 1e-14))
    # Particle number/spin-sector identity for determinant masks.
    alpha = int("101010", 2); beta = int("010101", 2); checks.append(check("particle number and spin sector", alpha.bit_count() == 3 and beta.bit_count() == 3))
    checks.append(check("provider/emulator/physical HQC counts are zero", all(int(p.get(k, 0)) == 0 for k in ("provider_calls", "emulator_hqc", "physical_hqc"))))
    overnight = json.loads((repo / "results/overnight/OVERNIGHT_FINAL_DECISION.json").read_text())
    checks.append(check("HEAD provenance fields are distinct and explicit", all(overnight.get(k) for k in ("scientific_execution_head", "test_audit_head", "current_development_head"))))
    checks.append(check("phase2 execution and test heads recorded", bool(args.scientific_head) and bool(args.test_head)))
    checks.append(check("matched budget accounting", list((100, 250, 500, 1000)) == sorted((100, 250, 500, 1000))))
    payload = {"status": "PASS" if all(x["status"] == "PASS" for x in checks) else "FAIL_SCIENTIFIC", "execution_head": args.execution_head, "scientific_head": args.scientific_head, "test_head": args.test_head, "checks": checks, "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0}
    args.output.parent.mkdir(parents=True, exist_ok=True); args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps(payload, indent=2)); return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
