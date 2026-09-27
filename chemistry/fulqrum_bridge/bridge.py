"""Pinned Fulqrum bridge for the frozen 2Fe-2S selected spaces."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Sequence

import numpy as np

from chemistry.budget_sqd.determinants import Determinant, hash_determinant_set
from chemistry.budget_sqd.fixed_budget import ordered_determinant_hash

HAMILTONIAN_SHA256 = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
CORE_HASH = "b5fda58727e63135567bae926624c60a11812367ebce81a79e6e3d9fd6f03f81"
ORDERED_CORE_HASH = "194eee3e31c832c95c843eb963142a756f2252e414cce597877c48cf02d7272c"
CORE_ENERGY_EH = -116.32894235281775


@dataclass(frozen=True)
class FrozenProblem:
    root: Path
    hamiltonian_path: Path
    hamiltonian_sha256: str
    h1e: np.ndarray
    eri: np.ndarray
    ecore: float
    norb: int
    nelec: tuple[int, int]
    core: tuple[Determinant, ...]
    core_coefficients: np.ndarray
    core_manifest: dict
    core_coefficients_file_sha256: str
    arm_a_top: tuple[Determinant, ...]
    arm_a_sha256: str


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def determinant_to_fulqrum_full_string(det: Determinant, norb: int) -> str:
    """Encode full-string as beta[norb-1..0] followed by alpha[norb-1..0].

    Repository bit 0 is spatial orbital 0. Thus the leftmost character of each
    spin half is orbital norb-1 (most significant); the rightmost is orbital 0.
    Fulqrum receives beta first, then alpha, and the string has 2*norb bits.
    """
    if norb <= 0:
        raise ValueError("norb must be positive")
    if det.alpha < 0 or det.beta < 0:
        raise ValueError("occupation integers must be non-negative")
    if det.alpha.bit_length() > norb or det.beta.bit_length() > norb:
        raise ValueError("occupation lies outside the active orbital space")
    return format(det.beta, f"0{norb}b") + format(det.alpha, f"0{norb}b")


def fulqrum_full_string_to_determinant(
    bitstring: str, norb: int, nelec: tuple[int, int] | None = None
) -> Determinant:
    """Decode beta-high-to-low | alpha-high-to-low Fulqrum full-string layout."""
    if len(bitstring) != 2 * norb or set(bitstring) - {"0", "1"}:
        raise ValueError("full-string must contain exactly 2*norb binary characters")
    beta = int(bitstring[:norb], 2)
    alpha = int(bitstring[norb:], 2)
    det = Determinant(alpha=alpha, beta=beta)
    if nelec is not None:
        det.validate(norb, nelec)
    return det


def load_frozen_problem(root: str | Path) -> FrozenProblem:
    """Load only the frozen NPZ Hamiltonian, historical K=1000 core and Arm A list."""
    root = Path(root).resolve()
    ham_path = root / "results/fe2s2_classical/fe2s2_40q_rhf_basis.npz"
    core_dir = root / "results/dynamical_sci/k1000_v1/input"
    manifest_path = core_dir / "core_manifest.json"
    coeff_path = core_dir / "core_coefficients.npy"
    arm_a_path = root / "results/dynamical_sci/k1000_stage2b/cache/arm_a_top_L.json"

    ham_sha = sha256_file(ham_path)
    if ham_sha != HAMILTONIAN_SHA256:
        raise ValueError(f"frozen Hamiltonian hash mismatch: {ham_sha}")
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("hamiltonian_sha256") != HAMILTONIAN_SHA256:
        raise ValueError("K=1000 manifest does not identify the canonical NPZ Hamiltonian")
    if manifest.get("core_hash") != CORE_HASH:
        raise ValueError("K=1000 core set hash differs from the frozen identity")
    if manifest.get("ordered_core_hash") != ORDERED_CORE_HASH:
        raise ValueError("K=1000 determinant ordering differs from the frozen identity")

    with np.load(ham_path, allow_pickle=False) as z:
        h1e = np.ascontiguousarray(z["h1e"], dtype=np.float64)
        eri = np.ascontiguousarray(z["eri"], dtype=np.float64)
        ecore = float(z["ecore"])
        norb = int(z["norb"])
        nelec = tuple(int(x) for x in z["nelec"])
    if (norb, nelec, h1e.shape, eri.shape) != (20, (15, 15), (20, 20), (20, 20, 20, 20)):
        raise ValueError("frozen NPZ dimensions or particle sector do not match CAS(30e,20o)")

    core = tuple(
        Determinant(int(x["alpha"]), int(x["beta"]))
        for x in manifest["determinants"]
    )
    if len(core) != 1000 or len(set(core)) != 1000:
        raise ValueError("historical frozen core must contain exactly 1000 unique determinants")
    for det in core:
        det.validate(norb, nelec)
    if hash_determinant_set(core) != CORE_HASH:
        raise ValueError("recomputed frozen core set hash mismatch")
    if ordered_determinant_hash(core) != ORDERED_CORE_HASH:
        raise ValueError("recomputed frozen core order hash mismatch")

    coeffs = np.asarray(np.load(coeff_path, allow_pickle=False), dtype=np.float64)
    if coeffs.shape != (1000,) or not np.all(np.isfinite(coeffs)):
        raise ValueError("frozen K=1000 coefficient vector is malformed")
    norm = float(np.linalg.norm(coeffs))
    if abs(norm - 1.0) > 1e-10:
        raise ValueError(f"frozen coefficient vector is not normalized: norm={norm}")

    arm = json.loads(arm_a_path.read_text())
    raw_arm = arm.get("determinants", [])
    if len(raw_arm) < 9000:
        raise ValueError("Stage 2b Arm A list is too short to form the requested nested spaces")
    arm_a = tuple(Determinant(int(x["alpha"]), int(x["beta"])) for x in raw_arm)
    if len(set(arm_a)) != len(arm_a):
        raise ValueError("Stage 2b Arm A ranking contains duplicate determinants")
    if set(core) & set(arm_a):
        raise ValueError("Stage 2b Arm A additions overlap the frozen K=1000 core")
    for det in arm_a:
        det.validate(norb, nelec)

    return FrozenProblem(
        root=root,
        hamiltonian_path=ham_path,
        hamiltonian_sha256=ham_sha,
        h1e=h1e,
        eri=eri,
        ecore=ecore,
        norb=norb,
        nelec=nelec,
        core=core,
        core_coefficients=coeffs,
        core_manifest=manifest,
        core_coefficients_file_sha256=sha256_file(coeff_path),
        arm_a_top=arm_a,
        arm_a_sha256=sha256_file(arm_a_path),
    )


def build_fulqrum_operator(problem: FrozenProblem):
    """Convert the authoritative in-memory PySCF-convention integrals directly."""
    import fulqrum as fq

    fop = fq.convert.integrals_to_fq_fermionic_op(
        np.ascontiguousarray(problem.h1e),
        np.ascontiguousarray(problem.eri),
        constant=problem.ecore,
    )
    qop = fop.extended_jw_transformation()
    if int(fop.width) != 2 * problem.norb or int(qop.width) != 2 * problem.norb:
        raise ValueError("Fulqrum operator has incorrect spin-orbital width")
    return fop, qop


def build_fulqrum_subspace(qop, determinants: Sequence[Determinant], norb: int):
    import fulqrum as fq

    strings = [determinant_to_fulqrum_full_string(d, norb) for d in determinants]
    if len(set(strings)) != len(strings):
        raise ValueError("Fulqrum string mapping collapsed distinct determinants")
    return fq.Subspace([strings])


def nested_arm_a_space(problem: FrozenProblem, total_size: int) -> tuple[Determinant, ...]:
    if total_size < 1000 or total_size > 10000:
        raise ValueError("requested scaling size must be between 1000 and 10000")
    if total_size - 1000 > len(problem.arm_a_top):
        raise ValueError("Arm A list does not contain enough additions")
    return problem.core + problem.arm_a_top[: total_size - 1000]
