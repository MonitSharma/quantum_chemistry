"""Compare compact streaming residuals with the reference reducer on small cores."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from pyscf.tools import fcidump

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element
from chemistry.budget_sqd.slater_condon import build_hamiltonian_matrix
from scripts.residual_phase2.streaming_residual_engine import accumulate_residual, pack_determinant


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-dir", required=True, type=Path)
    ap.add_argument("--core-json", required=True, type=Path)
    ap.add_argument("--core-k", action="append", required=True, type=int)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    source = args.source_dir.resolve()
    payload = json.loads(args.core_json.read_text())
    inp = fcidump.read(str(source / "input.fcidump"), verbose=0)
    h1 = np.load(source / "final_h1.npy")
    eri = np.load(source / "final_eri.npy")
    norb = h1.shape[0]
    ecore = float(inp.get("ECORE", 0.0))
    checks = []
    for requested_k in args.core_k:
        row = next(item for item in payload["cores"] if int(item["k"]) == requested_k)
        core = [Determinant(int(d["alpha"]), int(d["beta"])) for d in row["determinants"]]
        sector = (core[0].alpha.bit_count(), core[0].beta.bit_count())
        hcc = build_hamiltonian_matrix(core, norb, h1, eri, ecore, nelec=sector)
        eigenvalues, eigenvectors = np.linalg.eigh(hcc)
        energy = float(eigenvalues[0])
        coefficients = np.asarray(eigenvectors[:, 0], dtype=float)
        reference_g = {}
        reference_hci = {}
        core_set = set(core)
        index = {det: i for i, det in enumerate(core)}
        for parent in core:
            for target in connected_determinants(parent, norb):
                if target in core_set:
                    continue
                weighted = joint_matrix_element(parent, target, norb, h1, eri, ecore) * float(coefficients[index[parent]])
                reference_g[target] = reference_g.get(target, 0.0) + weighted
                reference_hci[target] = max(reference_hci.get(target, 0.0), abs(weighted))
        streamed = accumulate_residual(core, coefficients, energy, norb, h1, eri, ecore)
        stream_keys = [unpack for unpack in (streamed.candidate_keys.tolist())]
        reference_keys = sorted(pack_determinant(det, norb) for det in reference_g)
        key_match = reference_keys == [int(key) for key in stream_keys]
        ref_g = np.asarray([reference_g[Determinant(int(key) & ((1 << norb) - 1), int(key) >> norb)] for key in reference_keys])
        ref_hci = np.asarray([reference_hci[Determinant(int(key) & ((1 << norb) - 1), int(key) >> norb)] for key in reference_keys])
        g_match = key_match and np.allclose(ref_g, streamed.couplings, rtol=0.0, atol=2e-13)
        hci_match = key_match and np.allclose(ref_hci, streamed.max_hci_couplings, rtol=0.0, atol=2e-13)
        checks.append({"k": requested_k, "candidate_count": len(reference_keys), "key_match": key_match, "g_match": g_match, "hci_match": hci_match, "status": "PASS" if key_match and g_match and hci_match else "FAIL"})
    result = {"status": "PASS" if all(check["status"] == "PASS" for check in checks) else "FAIL_SCIENTIFIC", "checks": checks, "fcidump_sha256": None}
    import hashlib
    result["fcidump_sha256"] = hashlib.sha256((source / "input.fcidump").read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
