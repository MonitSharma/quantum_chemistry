"""Frozen BUDGET-SQD S-CORE boundary and ablation runner.

This module keeps recovery as a named post-processing stage.  Raw samples and
particle-postselected samples are never overwritten by recovered output, and
multi-iteration runs are explicitly labelled as ablations.  The optional
qiskit-addon-sqd dependency is imported only when recovery is requested.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import numpy as np


@dataclass(frozen=True)
class FrozenSCorePolicy:
    initialization: str = "hf"
    primary_iterations: int = 1
    ablation_iterations: tuple[int, ...] = (3,)
    seed: int = 0
    determinant_cap: int = 2000
    ranking: str = "recovered_frequency_descending"
    duplicate_policy: str = "stable_unique"
    carryover_threshold: float = 1.0e-4
    spin_penalty: float = 0.0
    stopping_condition: str = "one frozen primary iteration"

    def validate(self) -> None:
        if self.initialization != "hf":
            raise ValueError("the frozen primary S-CORE initialization must be hf")
        if self.primary_iterations != 1:
            raise ValueError("the primary S-CORE policy must use exactly one iteration")
        if any(int(value) <= 1 for value in self.ablation_iterations):
            raise ValueError("ablation iterations must be greater than one")
        if self.seed < 0 or self.determinant_cap <= 0 or self.carryover_threshold < 0 or self.spin_penalty < 0:
            raise ValueError("invalid S-CORE policy bounds")

    def to_dict(self) -> dict:
        self.validate()
        result = asdict(self)
        result["ablation_iterations"] = list(self.ablation_iterations)
        return result


def _raw_array(samples, norb: int) -> np.ndarray:
    arr = np.asarray(samples, dtype=np.uint8)
    if arr.ndim != 2 or arr.shape[1] != 2 * norb:
        raise ValueError(f"samples must have shape (shots, {2 * norb})")
    return arr


def apply_frozen_s_core(samples, h1e, eri, norb: int, nelec: tuple[int, int], ecore: float = 0.0,
                        *, policy: FrozenSCorePolicy | None = None) -> dict:
    """Run the primary frozen recovery and return stage-separated provenance."""
    policy = policy or FrozenSCorePolicy()
    policy.validate()
    raw = _raw_array(samples, norb)
    from chemistry.sqd.sqd_recovery import score_recovery
    energy, history, recovered_size = score_recovery(
        raw, h1e, eri, norb, nelec, ecore=ecore,
        n_iter=policy.primary_iterations, seed=policy.seed,
        initialization=policy.initialization, determinant_cap=policy.determinant_cap,
    )
    return {
        "stage": "s_core_primary",
        "status": "ok",
        "policy": policy.to_dict(),
        "raw_sample_count": int(len(raw)),
        "primary_iterations": policy.primary_iterations,
        "energy_Eh": float(energy),
        "energy_history_Eh": [float(value) for value in history],
        "recovered_subspace_size": int(recovered_size),
        "solver_space_label": "recovered_qiskit_addon_sqd_space; separate from exact_joint_primary",
    }


def run_s_core_ablation(samples, h1e, eri, norb: int, nelec: tuple[int, int], ecore: float = 0.0,
                        *, policy: FrozenSCorePolicy | None = None) -> dict:
    """Run the frozen primary and declared multi-iteration ablations."""
    policy = policy or FrozenSCorePolicy()
    policy.validate()
    raw = _raw_array(samples, norb)
    from chemistry.sqd.sqd_recovery import score_recovery
    primary = apply_frozen_s_core(raw, h1e, eri, norb, nelec, ecore, policy=policy)
    ablations = []
    for iterations in policy.ablation_iterations:
        energy, history, recovered_size = score_recovery(
            raw, h1e, eri, norb, nelec, ecore=ecore,
            n_iter=int(iterations), seed=policy.seed,
            initialization=policy.initialization, determinant_cap=policy.determinant_cap,
        )
        ablations.append({"stage": "s_core_ablation", "iterations": int(iterations),
                          "energy_Eh": float(energy),
                          "energy_history_Eh": [float(value) for value in history],
                          "recovered_subspace_size": int(recovered_size),
                          "primary_selection_eligible": False})
    return {"schema_version": 1, "primary": primary, "ablations": ablations,
            "selection_rule": "primary one-iteration result only; ablations cannot select policy"}
