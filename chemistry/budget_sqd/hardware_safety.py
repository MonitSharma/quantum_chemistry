"""Safety gates for the BUDGET-SQD hardware boundary."""
from __future__ import annotations
import hashlib, json
from pathlib import Path

APPROVAL = Path("approvals/ALLOW_FE2S2_BUDGET_SQD_HARDWARE.txt")

def sha256_file(path: str | Path) -> str:
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()

def check_submission_safety(*, submit: bool, target: str | None, protocol_hash: str,
                            system_hash: str, circuit_hash: str, predicted_hqc: float,
                            campaign_hqc: float, max_job_hqc: float, pending_manifest: str | Path,
                            approval_file: str | Path = APPROVAL) -> dict:
    checks={"dry_run_default": not submit, "explicit_target": bool(target),
      "protocol_hash_present": bool(protocol_hash),"system_hash_present":bool(system_hash),
      "circuit_hash_present":bool(circuit_hash),"predicted_hqc_within_job":predicted_hqc<=max_job_hqc,
      "campaign_hqc_within_cap":campaign_hqc<=5000,"approval_present":Path(approval_file).is_file(),
      "duplicate_submission_rejected":Path(pending_manifest).is_file()}
    if submit:
        if not checks["explicit_target"]: raise RuntimeError("--target is required with --submit")
        if not all(checks[k] for k in ("protocol_hash_present","system_hash_present","circuit_hash_present","predicted_hqc_within_job","campaign_hqc_within_cap")):
            raise RuntimeError(f"hardware safety gate failed: {checks}")
        if not checks["approval_present"]: raise RuntimeError(f"missing explicit human approval artifact: {approval_file}")
        if checks["duplicate_submission_rejected"]: raise RuntimeError(f"pending manifest already exists: {pending_manifest}")
    return {"checks":checks,"submit":submit,"target":target,"predicted_hqc":predicted_hqc,"campaign_hqc":campaign_hqc,"approval_file":str(approval_file)}
