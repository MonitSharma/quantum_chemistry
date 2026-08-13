"""Run Ext-SQD-style recovery on frozen B4 streams and matched controls."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.ext_sqd import recover_ext_sqd
from chemistry.budget_sqd.fixed_budget import rank_quantum_samples
from scripts.qat_phase_b2.run_phase_b2 import load_integrals

NELEC = (15, 15)
PROPOSALS = ROOT / "results/budget_sqd_2fe2s/proposal_supports.json"
OUT = ROOT / "results/qat_phase_b5_2fe2s/recovery/frozen_recovery_audit.json"

STREAMS = {
    "H2_v2_25": ROOT / "results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_25/samples.npz",
    "H2_v2_50": ROOT / "results/budget_sqd_2fe2s/physical_h2/v2/discovery/primary_50/samples.npz",
    "H2_v3_confirm_01": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_01/samples.npz",
    "H2_v3_confirm_02": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_02/samples.npz",
    "H2_v3_confirm_03": ROOT / "results/budget_sqd_2fe2s/physical_h2/v3/jobs/h2_v3_r5_confirm_03/samples.npz",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_proposal(method: str) -> list[Determinant]:
    payload = json.loads(PROPOSALS.read_text(encoding="utf-8"))
    record = next(row for row in payload["records"] if row["method"] == method)
    return [Determinant(int(row["alpha"]), int(row["beta"])) for row in record["determinants"]]


def load_stream(path: Path) -> tuple[list[Determinant], dict]:
    with np.load(path, allow_pickle=False) as archive:
        samples = np.asarray(archive["samples"], dtype=bool)
    ordering, metadata = rank_quantum_samples(samples, nelec=NELEC)
    return ordering, {
        "shots": int(len(samples)),
        "sample_sha256": sha256(path),
        "valid_shots": int(metadata["valid_shots"]),
        "invalid_shots": int(metadata["invalid_shots"]),
        "unique_valid": int(len(ordering)),
        "rank_metadata": metadata,
    }


def main() -> int:
    h1e, eri, ecore = load_integrals()
    asci = load_proposal("asci")
    controls = {
        "asci": asci,
        "hf_coupling": load_proposal("hf_coupling"),
        "diagonal_connected": load_proposal("diagonal_connected"),
        "uniform": load_proposal("uniform"),
    }
    rows = []
    for label, path in STREAMS.items():
        quantum_order, stream_meta = load_stream(path)
        for K, r in ((100, 5), (500, 5)):
            anchor = asci[: K - r]
            for proposal_name, proposal in (("quantum_frequency", quantum_order), *controls.items()):
                result = recover_ext_sqd(
                    anchor, proposal, h1e, eri, ecore, NELEC,
                    target_size=K, batch_size=r, max_iterations=1,
                )
                rows.append({
                    "stream": label,
                    "sample_artifact": str(path.relative_to(ROOT)),
                    "proposal": proposal_name,
                    "K": K,
                    "r": r,
                    "anchor_policy": "common frozen ASCI prefix",
                    "stream_metadata": stream_meta,
                    "recovery": result,
                    "status": result["status"],
                    "new_hqc": 0,
                    "provider_calls": 0,
                })
    payload = {
        "schema_version": 1,
        "status": "FROZEN_ZERO_HQC_EXT_SQD_RECOVERY_AUDIT",
        "system": "2fe_2s_30e_20o",
        "hamiltonian_source": "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump",
        "proposal_source": str(PROPOSALS.relative_to(ROOT)),
        "recovery_policy": {
            "target_sizes": [100, 500],
            "r": 5,
            "batch_size": 5,
            "max_iterations": 1,
            "no_hamiltonian_reranking_of_quantum_order": True,
            "no_fallback_padding": True,
        },
        "frozen_stream_count": len(STREAMS),
        "new_hqc": 0,
        "provider_calls": 0,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    summary = {"status": payload["status"], "rows": len(rows), "support_shortfalls": sum(row["status"] == "SUPPORT_SHORTFALL" for row in rows)}
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
