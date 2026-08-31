"""Safety gates for the BUDGET-SQD hardware boundary."""
from __future__ import annotations
import hashlib, json, re, math
from pathlib import Path

APPROVAL = Path("docs/operations/approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")

def sha256_file(path: str | Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def _is_sha256(value: str) -> bool:
    return isinstance(value, str) and SHA256_RE.fullmatch(value) is not None

def check_submission_safety(*, submit: bool, target: str | None, protocol_hash: str,
                            system_hash: str, circuit_hash: str, predicted_hqc: float,
                            campaign_hqc: float, max_job_hqc: float, pending_manifest: str | Path,
                            approval_file: str | Path = APPROVAL,
                            campaign_cap_hqc: float = 5000.0) -> dict:
    numeric = all(math.isfinite(float(value)) and float(value) >= 0.0
                  for value in (predicted_hqc, campaign_hqc, max_job_hqc, campaign_cap_hqc))
    checks={"dry_run_default": not submit, "explicit_target": bool(target),
      "protocol_hash_valid": _is_sha256(protocol_hash),
      "system_hash_valid": _is_sha256(system_hash),
      "circuit_hash_valid": _is_sha256(circuit_hash),
      "numeric_inputs_valid": numeric,
      "predicted_hqc_within_job": numeric and predicted_hqc<=max_job_hqc,
      "campaign_hqc_within_cap": numeric and campaign_hqc<=campaign_cap_hqc,
      "approval_present":Path(approval_file).is_file(),
      "duplicate_submission_rejected":Path(pending_manifest).is_file()}
    if submit:
        if not checks["explicit_target"]: raise RuntimeError("--target is required with --submit")
        if not all(checks[k] for k in ("protocol_hash_valid","system_hash_valid","circuit_hash_valid","numeric_inputs_valid","predicted_hqc_within_job","campaign_hqc_within_cap")):
            raise RuntimeError(f"hardware safety gate failed: {checks}")
        if not checks["approval_present"]: raise RuntimeError(f"missing explicit human approval artifact: {approval_file}")
        if checks["duplicate_submission_rejected"]: raise RuntimeError(f"pending manifest already exists: {pending_manifest}")
    return {"checks":checks,"submit":submit,"target":target,"predicted_hqc":predicted_hqc,
            "campaign_hqc":campaign_hqc,"campaign_cap_hqc":campaign_cap_hqc,
            "approval_file":str(approval_file)}
