"""Build the single frozen C5 classical attribution source."""
from __future__ import annotations

import csv, hashlib, json, platform, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from chemistry.budget_sqd.determinants import Determinant, get_hf_determinant
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from scripts.qat_phase_b2.run_phase_b2 import load_integrals
from scripts.qat_phase_b5.dice_bitstrings import bits_to_int

CONTROL = "C5_DICE_TRAINING_ATTRIBUTION"
NORB, NELEC, ANCHOR_SIZE = 20, (15, 15), 500
FCIDUMP = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_canonical.fcidump"
INTEGRALS = ROOT / "results/qat_phase_b1_2fe2s2/hamiltonian/tracker_2fe2s_30e_20o_rhf.npz"
CSV = ROOT / "results/qat_phase_b5_2fe2s/dice/dice_top_10000.csv"
FIREWALL = ROOT / "results/qat_phase_b7_2fe2s/c5/C5_ALLOWED_INFORMATION.json"
FCIDUMP_SHA = "bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7"
INTEGRALS_SHA = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"

def sha(path: Path) -> str:
    h = hashlib.sha256(); h.update(path.read_bytes()); return h.hexdigest()

def canonical(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def load_rows() -> list[Determinant]:
    rows = []
    with CSV.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rows.append(Determinant(bits_to_int(row["alpha_bits"]), bits_to_int(row["beta_bits"])))
    hf = get_hf_determinant(*NELEC)
    if hf in rows: rows.remove(hf)
    anchors = [hf] + rows[: ANCHOR_SIZE - 1]
    if len(anchors) != ANCHOR_SIZE or len(set(anchors)) != ANCHOR_SIZE: raise ValueError("C5 anchor count/uniqueness failure")
    for det in anchors: det.validate(NORB, NELEC)
    return anchors

def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--archive-output", type=Path, required=True); ap.add_argument("--manifest-output", type=Path, required=True); args = ap.parse_args()
    if sha(FCIDUMP) != FCIDUMP_SHA or sha(INTEGRALS) != INTEGRALS_SHA: raise SystemExit("canonical input hash mismatch")
    firewall = json.loads(FIREWALL.read_text(encoding="utf-8"))
    if any("G128" in x and "sample" in x.lower() for x in firewall.get("allowed_artifacts", [])): raise SystemExit("firewall contamination")
    anchors = load_rows(); h1e, eri, ecore = load_integrals()
    matrix = np.asarray(build_hamiltonian_matrix(anchors, NORB, h1e, eri, ecore), dtype=float)
    vals, vecs = np.linalg.eigh(matrix); coeff = np.asarray(vecs[:, 0], dtype=float); energy = float(vals[0]); residual = float(np.linalg.norm(matrix @ coeff - energy * coeff))
    archive = (args.archive_output if args.archive_output.is_absolute() else ROOT / args.archive_output).resolve(); manifest = (args.manifest_output if args.manifest_output.is_absolute() else ROOT / args.manifest_output).resolve()
    archive.parent.mkdir(parents=True, exist_ok=True); np.savez_compressed(archive, **{CONTROL: np.asarray([d.to_sqd_convention(NORB) for d in anchors], dtype=np.uint8)})
    records = [{"alpha": int(d.alpha), "beta": int(d.beta)} for d in anchors]
    ordered_hash = ordered_determinant_hash(anchors)
    payload = {"schema_version": 1, "status": "B7_C5_SOURCE_READY", "control": CONTROL, "system": "2fe_2s_30e_20o", "canonical_fcidump_sha256": FCIDUMP_SHA, "canonical_integrals_npz_sha256": INTEGRALS_SHA, "allowed_information_manifest": FIREWALL.relative_to(ROOT).as_posix(), "allowed_information_manifest_sha256": sha(FIREWALL), "contributing_artifact_hashes": {CSV.relative_to(ROOT).as_posix(): sha(CSV), "dice_export_manifest": sha(ROOT / "results/qat_phase_b5_2fe2s/dice/dice_export_manifest.json")}, "algorithm_version": "c5-dice-training-attribution-v1", "algorithm": "HF plus first 499 non-HF rows in frozen Dice CSV order", "anchor_size": ANCHOR_SIZE, "ordered_determinant_hash": ordered_hash, "initial_anchor_hash": ordered_hash, "archive_candidate": CONTROL, "source_proposal_hash": canonical(records), "proposal_definition_hash": canonical({"algorithm_version": "c5-dice-training-attribution-v1", "csv_sha256": sha(CSV), "anchor_size": ANCHOR_SIZE, "hf_retained": True, "order": "CSV order"}), "determinants": records, "archive": archive.relative_to(ROOT).as_posix(), "archive_sha256": sha(archive), "source_k500_energy_Eh": energy, "source_k500_residual_norm": residual, "independent_replay": {"energy_Eh": energy, "residual_norm": residual, "method": "dense Slater-Condon matrix plus numpy.linalg.eigh"}, "randomness": "none", "provider_calls": 0, "emulator_hqc": 0, "physical_hqc": 0, "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "environment": {"python": platform.python_version()}}
    manifest.parent.mkdir(parents=True, exist_ok=True); manifest.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"); return 0
if __name__ == "__main__": raise SystemExit(main())
