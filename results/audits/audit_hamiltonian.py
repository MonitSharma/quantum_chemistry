"""Gate 1 Auditor: Independent FCIDUMP provenance & orthogonal orbital transform U verifier.

Pure NumPy/stdlib implementation (independent of PySCF/block2) that verifies:
1. Pinned FCIDUMP SHA-256 against results/project_state/CANONICAL_STATUS.json
   (supporting both LF and CRLF canonical hashes + line-ending normalized verification).
2. Exact header & particle/spin sector arithmetic (NORB, NELEC, MS2, Nalpha, Nbeta).
3. Orthogonal orbital transformation matrix U (shape, finiteness, max |U^T U - I| < 1e-12).
4. Exact tensor equivalence between a pinned source FCIDUMP rotated by U (and optional
   orbital permutation `order`) and a target/rotated FCIDUMP:
     max |Delta h1|   < 1e-12 Eh
     max |Delta ERI|  < 1e-12 Eh
     |Delta ECORE|    < 1e-12 Eh
5. Optional invariant comparison between two FCIDUMPs without U (explicitly noting that
   matching eigenvalues alone does NOT prove tensor-level equivalence).

Never writes next to inputs; outputs JSON report to stdout or --output.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CANONICAL = REPO_ROOT / "results/project_state/CANONICAL_STATUS.json"

DEFAULT_ORTHO_TOL = 1e-12
DEFAULT_TENSOR_TOL = 1e-12
DEFAULT_ECORE_TOL = 1e-12
DEFAULT_INVARIANT_TOL = 1e-10


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_line_ending_normalized(path: Path) -> tuple[str, str]:
    """Return (lf_sha256, crlf_sha256) by normalizing line endings in memory."""
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    return hashlib.sha256(lf).hexdigest(), hashlib.sha256(crlf).hexdigest()


def read_fcidump(path: Path) -> dict[str, Any]:
    """Read an ASCII FCIDUMP file into dense (h1, eri, ecore) using pure NumPy."""
    text = path.read_text(encoding="utf-8", errors="replace")
    end = re.search(r"&END|/\s*$", text, flags=re.IGNORECASE | re.MULTILINE)
    if end is None:
        raise ValueError(f"{path}: missing &END or / header terminator")
    header, body = text[: end.start()], text[end.end() :]

    def field(name: str) -> int | None:
        m = re.search(rf"\b{name}\s*=\s*(-?\d+)", header, flags=re.IGNORECASE)
        return int(m.group(1)) if m else None

    norb = field("NORB")
    nelec = field("NELEC")
    ms2 = field("MS2")
    if norb is None or nelec is None:
        raise ValueError(f"{path}: header missing NORB or NELEC")
    if ms2 is None:
        ms2 = 0
    if (nelec + ms2) % 2 != 0:
        raise ValueError(f"{path}: inconsistent parity NELEC={nelec}, MS2={ms2}")
    nalpha = (nelec + ms2) // 2
    nbeta = (nelec - ms2) // 2

    h1 = np.zeros((norb, norb), dtype=np.float64)
    eri = np.zeros((norb, norb, norb, norb), dtype=np.float64)
    ecore = 0.0
    ecore_lines = 0
    for line in body.splitlines():
        parts = line.split()
        if len(parts) != 5:
            continue
        val = float(parts[0].replace("D", "E").replace("d", "e"))
        i, j, k, l = (int(x) - 1 for x in parts[1:])
        if i < 0 and j < 0 and k < 0 and l < 0:
            ecore += val
            ecore_lines += 1
        elif k < 0 and l < 0:
            h1[i, j] = h1[j, i] = val
        else:
            for p, q, r, s in (
                (i, j, k, l), (j, i, k, l), (i, j, l, k), (j, i, l, k),
                (k, l, i, j), (l, k, i, j), (k, l, j, i), (l, k, j, i),
            ):
                eri[p, q, r, s] = val

    lf_sha, crlf_sha = sha256_line_ending_normalized(path)
    return {
        "path": str(path.resolve()),
        "sha256": sha256_file(path),
        "sha256_lf": lf_sha,
        "sha256_crlf": crlf_sha,
        "bytes": path.stat().st_size,
        "norb": norb,
        "nelec": nelec,
        "ms2": ms2,
        "nalpha": nalpha,
        "nbeta": nbeta,
        "ecore": float(ecore),
        "ecore_lines": ecore_lines,
        "h1": h1,
        "eri": eri,
    }


def load_canonical_spec(canonical_path: Path, system: str, geometry: str | None = None) -> dict[str, Any]:
    data = json.loads(canonical_path.read_text(encoding="utf-8"))
    systems = data.get("systems", {})
    if system not in systems:
        raise ValueError(f"Unknown system '{system}'; expected one of {sorted(systems)}")
    rec = systems[system]
    fci = rec["fcidump"]
    header = dict(fci["header"])
    accepted_hashes: set[str] = set()
    if system == "n2":
        if not geometry:
            raise ValueError("System 'n2' requires --geometry (e.g. 1.10A, 3.00A)")
        geoms = rec.get("geometries", {})
        if geometry not in geoms:
            raise ValueError(f"Unknown N2 geometry '{geometry}'; expected one of {sorted(geoms)}")
        grec = geoms[geometry]
        if grec.get("fcidump_sha256"):
            accepted_hashes.add(grec["fcidump_sha256"])
        heq = grec.get("our_best_variational", {}).get("hamiltonian_equivalence", {})
        if heq.get("live_fcidump_sha256"):
            accepted_hashes.add(heq["live_fcidump_sha256"])
        if heq.get("tracker_fcidump_sha256"):
            accepted_hashes.add(heq["tracker_fcidump_sha256"])
        ham_id = grec.get("hamiltonian_id", f"n2_{geometry}")
    else:
        if fci.get("sha256"):
            accepted_hashes.add(fci["sha256"])
        for h in fci.get("historical_hashes", []):
            accepted_hashes.add(h)
        for h in fci.get("line_ending_equivalent_sha256", {}).values():
            if h:
                accepted_hashes.add(h)
        ham_id = rec["hamiltonian_id"]

    return {
        "system": system,
        "geometry": geometry,
        "hamiltonian_id": ham_id,
        "header": header,
        "accepted_sha256": sorted(accepted_hashes),
    }


def load_matrix_u(path: Path, key: str | None = None) -> tuple[np.ndarray, str]:
    """Load orbital transformation matrix U from .npz, .npy, or .json."""
    suffix = path.suffix.lower()
    if suffix == ".npy":
        return np.asarray(np.load(path), dtype=np.float64), "npy"
    if suffix == ".json":
        obj = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(obj, dict):
            k = key or next((cand for cand in ("U", "u", "rotation", "orbital_rotation") if cand in obj), None)
            if k is None:
                raise ValueError(f"{path}: no U key found in JSON")
            return np.asarray(obj[k], dtype=np.float64), k
        return np.asarray(obj, dtype=np.float64), "json_root"
    if suffix == ".npz":
        z = np.load(path, allow_pickle=False)
        k = key or next((cand for cand in ("U", "u", "C", "rotation", "orbital_rotation") if cand in z.files), None)
        if k is None:
            raise ValueError(f"{path}: no U key found in NPZ files {z.files}")
        return np.asarray(z[k], dtype=np.float64), k
    raise ValueError(f"Unsupported U file format: {path}")


def load_order(order_arg: str) -> list[int]:
    p = Path(order_arg)
    if p.is_file():
        if p.suffix.lower() == ".json":
            obj = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(obj, dict):
                for k in ("order", "site_to_orbital", "orbital_order"):
                    if k in obj:
                        return [int(x) for x in obj[k]]
            return [int(x) for x in obj]
        if p.suffix.lower() == ".npz":
            z = np.load(p, allow_pickle=False)
            for k in ("order", "site_to_orbital"):
                if k in z.files:
                    return [int(x) for x in z[k].tolist()]
        if p.suffix.lower() == ".npy":
            return [int(x) for x in np.load(p).tolist()]
    return [int(x.strip()) for x in order_arg.split(",") if x.strip()]


def check_orthogonality(U: np.ndarray, norb: int, tol: float = DEFAULT_ORTHO_TOL) -> dict[str, Any]:
    finite = bool(np.isfinite(U).all())
    shape_ok = U.ndim == 2 and U.shape == (norb, norb)
    if not (finite and shape_ok):
        return {
            "passed": False,
            "shape": list(U.shape),
            "expected_shape": [norb, norb],
            "finite": finite,
            "max_abs_utu_minus_i": None,
            "max_abs_uut_minus_i": None,
            "abs_det_minus_1": None,
        }
    eye = np.eye(norb, dtype=np.float64)
    err_utu = float(np.abs(U.T @ U - eye).max(initial=0.0))
    err_uut = float(np.abs(U @ U.T - eye).max(initial=0.0))
    det_err = float(abs(abs(np.linalg.det(U)) - 1.0))
    passed = err_utu < tol and err_uut < tol and det_err < max(tol * 100.0, 1e-10)
    return {
        "passed": passed,
        "shape": list(U.shape),
        "expected_shape": [norb, norb],
        "finite": finite,
        "max_abs_utu_minus_i": err_utu,
        "max_abs_uut_minus_i": err_uut,
        "abs_det_minus_1": det_err,
        "tolerance": tol,
    }


def rotate_integrals(h1: np.ndarray, eri: np.ndarray, U: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Transform integrals: phi'_a = sum_p phi_p U[p, a]."""
    h1_rot = U.T @ h1 @ U
    eri_rot = np.einsum("pqrs,pa,qb,rc,sd->abcd", eri, U, U, U, U, optimize=True)
    return h1_rot, eri_rot


def rotation_invariants(h1: np.ndarray, eri: np.ndarray) -> dict[str, Any]:
    n = h1.shape[0]
    return {
        "h1_eigvals": np.linalg.eigvalsh(h1),
        "eri_super_eigvals": np.linalg.eigvalsh(eri.reshape(n * n, n * n)),
        "h1_trace": float(np.trace(h1)),
        "eri_frobenius": float(np.linalg.norm(eri)),
    }


def audit_hamiltonian(
    fcidump_path: Path,
    *,
    system: str | None = None,
    geometry: str | None = None,
    expected_sha256: list[str] | None = None,
    canonical_path: Path = DEFAULT_CANONICAL,
    u_path: Path | None = None,
    u_key: str | None = None,
    u_matrix: np.ndarray | None = None,
    rotated_fcidump_path: Path | None = None,
    order: list[int] | None = None,
    ortho_tol: float = DEFAULT_ORTHO_TOL,
    tensor_tol: float = DEFAULT_TENSOR_TOL,
    ecore_tol: float = DEFAULT_ECORE_TOL,
) -> dict[str, Any]:
    src = read_fcidump(fcidump_path)
    checks: dict[str, bool] = {}
    defects: list[str] = []

    spec = None
    allowed_hashes: set[str] = set(expected_sha256 or [])
    if system:
        spec = load_canonical_spec(canonical_path, system, geometry)
        allowed_hashes.update(spec["accepted_sha256"])

    # 1. Header & sector check
    sector_arith_ok = (
        src["nalpha"] + src["nbeta"] == src["nelec"]
        and src["nalpha"] - src["nbeta"] == src["ms2"]
    )
    checks["sector_arithmetic"] = sector_arith_ok
    if not sector_arith_ok:
        defects.append("Source FCIDUMP particle/spin sector arithmetic inconsistent")

    if spec is not None:
        hdr = spec["header"]
        header_match = (
            src["norb"] == hdr["NORB"]
            and src["nelec"] == hdr["NELEC"]
            and src["ms2"] == hdr["MS2"]
            and src["nalpha"] == hdr["Nalpha"]
            and src["nbeta"] == hdr["Nbeta"]
        )
        checks["canonical_header_match"] = header_match
        if not header_match:
            defects.append(
                f"Header mismatch vs canonical {spec['hamiltonian_id']}: "
                f"got ({src['norb']},{src['nelec']},{src['ms2']}), expected {hdr}"
            )

    # 2. Pinned SHA-256 check (direct OR LF/CRLF line-ending normalized)
    if allowed_hashes:
        direct_match = src["sha256"] in allowed_hashes
        norm_match = (src["sha256_lf"] in allowed_hashes) or (src["sha256_crlf"] in allowed_hashes)
        checks["fcidump_sha256_pinned"] = direct_match or norm_match
        if not checks["fcidump_sha256_pinned"]:
            defects.append(
                f"FCIDUMP SHA-256 mismatch: raw={src['sha256']}, lf={src['sha256_lf']}, "
                f"crlf={src['sha256_crlf']} not in accepted={sorted(allowed_hashes)}"
            )
        hash_match_mode = "direct" if direct_match else ("line_ending_normalized" if norm_match else "mismatch")
    else:
        hash_match_mode = "unpinned_no_expected_hash"
        checks["fcidump_sha256_pinned"] = False
        defects.append("No expected canonical system or --expected-sha256 provided to pin FCIDUMP")

    # 3. Orbital transform U check
    u_report: dict[str, Any] | None = None
    U: np.ndarray | None = None
    if u_matrix is not None:
        U = np.asarray(u_matrix, dtype=np.float64)
        u_source = "in_memory"
    elif u_path is not None:
        U, u_loaded_key = load_matrix_u(u_path, u_key)
        u_source = f"{u_path.resolve()}::{u_loaded_key}"
    else:
        u_source = None

    if U is not None:
        u_report = check_orthogonality(U, src["norb"], tol=ortho_tol)
        u_report["source"] = u_source
        if u_path is not None:
            u_report["file_sha256"] = sha256_file(u_path)
        checks["u_orthogonal"] = u_report["passed"]
        if not u_report["passed"]:
            defects.append(
                f"Orbital transformation U failed orthogonality check: "
                f"max|U^TU-I|={u_report['max_abs_utu_minus_i']}, shape={u_report['shape']}"
            )

    # 4. Rotated FCIDUMP tensor equivalence check
    rot_report: dict[str, Any] | None = None
    if rotated_fcidump_path is not None:
        rot = read_fcidump(rotated_fcidump_path)
        rot_header_ok = (
            rot["norb"] == src["norb"]
            and rot["nelec"] == src["nelec"]
            and rot["ms2"] == src["ms2"]
        )
        ecore_diff = abs(rot["ecore"] - src["ecore"])
        checks["rotated_header_match"] = rot_header_ok
        checks["ecore_exact"] = ecore_diff < ecore_tol
        if not rot_header_ok:
            defects.append("Rotated FCIDUMP header differs from source FCIDUMP")
        if not checks["ecore_exact"]:
            defects.append(f"ECORE mismatch: |Delta ECORE|={ecore_diff:.3e} >= {ecore_tol:.1e}")

        # Always compute rotation invariants as secondary diagnostic
        inv_src = rotation_invariants(src["h1"], src["eri"])
        inv_rot = rotation_invariants(rot["h1"], rot["eri"])
        inv_diffs = {
            "h1_eigvals_max_diff": float(np.abs(inv_src["h1_eigvals"] - inv_rot["h1_eigvals"]).max(initial=0.0)),
            "eri_super_eigvals_max_diff": float(
                np.abs(inv_src["eri_super_eigvals"] - inv_rot["eri_super_eigvals"]).max(initial=0.0)
            ),
            "h1_trace_diff": abs(inv_src["h1_trace"] - inv_rot["h1_trace"]),
            "eri_frobenius_diff": abs(inv_src["eri_frobenius"] - inv_rot["eri_frobenius"]),
        }

        if U is None or not u_report["passed"]:
            checks["tensor_equivalence_proven"] = False
            defects.append(
                "Rotated FCIDUMP supplied without valid orthogonal U; "
                "invariants alone do NOT prove tensor equivalence"
            )
            rot_report = {
                "rotated_fcidump": {k: rot[k] for k in ("path", "sha256", "norb", "nelec", "ms2", "ecore")},
                "ecore_abs_diff_eh": ecore_diff,
                "rotation_invariant_diffs": inv_diffs,
                "tensor_equivalence_proven": False,
            }
        else:
            U_eff = U
            if order is not None:
                if sorted(order) != list(range(src["norb"])):
                    checks["order_valid"] = False
                    defects.append(f"Invalid orbital ordering permutation: len={len(order)}")
                    U_eff = U
                else:
                    checks["order_valid"] = True
                    U_eff = U[:, order]
            h1_pred, eri_pred = rotate_integrals(src["h1"], src["eri"], U_eff)
            dh1 = float(np.abs(h1_pred - rot["h1"]).max(initial=0.0))
            deri = float(np.abs(eri_pred - rot["eri"]).max(initial=0.0))
            # Also check U.T convention just to give a crisp diagnostic if author transposed U
            h1_pred_t, eri_pred_t = rotate_integrals(src["h1"], src["eri"], U_eff.T)
            dh1_t = float(np.abs(h1_pred_t - rot["h1"]).max(initial=0.0))
            deri_t = float(np.abs(eri_pred_t - rot["eri"]).max(initial=0.0))

            h1_ok = dh1 < tensor_tol
            eri_ok = deri < tensor_tol
            checks["h1_tensor_match"] = h1_ok
            checks["eri_tensor_match"] = eri_ok
            checks["tensor_equivalence_proven"] = bool(rot_header_ok and checks["ecore_exact"] and h1_ok and eri_ok)
            if not h1_ok:
                hint = " (note: U.T matches!)" if dh1_t < tensor_tol else ""
                defects.append(f"max |Delta h1| = {dh1:.3e} Eh >= {tensor_tol:.1e} Eh{hint}")
            if not eri_ok:
                hint = " (note: U.T matches!)" if deri_t < tensor_tol else ""
                defects.append(f"max |Delta ERI| = {deri:.3e} Eh >= {tensor_tol:.1e} Eh{hint}")
            rot_report = {
                "rotated_fcidump": {k: rot[k] for k in ("path", "sha256", "norb", "nelec", "ms2", "ecore")},
                "order": order,
                "ecore_abs_diff_eh": ecore_diff,
                "max_abs_delta_h1_eh": dh1,
                "max_abs_delta_eri_eh": deri,
                "transpose_diagnostic_max_abs_delta_h1_eh": dh1_t,
                "transpose_diagnostic_max_abs_delta_eri_eh": deri_t,
                "rotation_invariant_diffs": inv_diffs,
                "tensor_equivalence_proven": checks["tensor_equivalence_proven"],
            }

    passed = all(checks.values()) and len(checks) > 0
    return {
        "schema_version": 1,
        "gate": "gate_1_hamiltonian_provenance",
        "tool": "results/audits/audit_hamiltonian.py",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "canonical_spec": spec,
        "source_fcidump": {
            k: src[k]
            for k in ("path", "sha256", "sha256_lf", "sha256_crlf", "bytes", "norb", "nelec", "ms2", "nalpha", "nbeta", "ecore")
        },
        "hash_match_mode": hash_match_mode,
        "orbital_transform_u": u_report,
        "rotated_fcidump_check": rot_report,
        "tolerances": {
            "orthogonality": ortho_tol,
            "tensor_eh": tensor_tol,
            "ecore_eh": ecore_tol,
        },
        "checks": checks,
        "defects": defects,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fcidump", type=Path, help="Pinned source FCIDUMP path")
    ap.add_argument("--system", choices=("2fe2s", "n2", "4fe4s"), default=None)
    ap.add_argument("--geometry", default=None, help="Required for --system n2 (e.g. 1.10A)")
    ap.add_argument("--expected-sha256", action="append", default=[], help="Additional accepted SHA-256 hash")
    ap.add_argument("--canonical-status", type=Path, default=DEFAULT_CANONICAL)
    ap.add_argument("--u-file", type=Path, default=None, help="Orbital transformation U (.npz/.npy/.json)")
    ap.add_argument("--u-key", default=None, help="Key inside .npz/.json for U")
    ap.add_argument("--rotated-fcidump", type=Path, default=None, help="Rotated FCIDUMP to verify tensor equivalence")
    ap.add_argument("--order", default=None, help="Optional orbital permutation (comma-separated or file)")
    ap.add_argument("--ortho-tol", type=float, default=DEFAULT_ORTHO_TOL)
    ap.add_argument("--tensor-tol", type=float, default=DEFAULT_TENSOR_TOL)
    ap.add_argument("--output", type=Path, default=None)
    args = ap.parse_args(argv)

    order = load_order(args.order) if args.order else None
    report = audit_hamiltonian(
        args.fcidump,
        system=args.system,
        geometry=args.geometry,
        expected_sha256=args.expected_sha256,
        canonical_path=args.canonical_status,
        u_path=args.u_file,
        u_key=args.u_key,
        rotated_fcidump_path=args.rotated_fcidump,
        order=order,
        ortho_tol=args.ortho_tol,
        tensor_tol=args.tensor_tol,
    )
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
