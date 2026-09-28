"""Small frozen Q2b protocol helpers. This module has no reference-energy input."""
from __future__ import annotations

EXPECTED_HAMILTONIAN_SHA256 = "60910788e7f606a21c7bf704b6ca43710b5e7602a39ad507b331d5999ddd26ba"
EXPECTED_CHOL_SHA256 = "3048c3b40ee7571a3c1d98b594a749cdf5bd041766ac10927106767ed8e5e3fb"
EXPECTED_TRIAL_SHA256 = {
    100: "5e00a73ba1cc1a91c55f4dd58264ddc47cdee40380e490ded7359e572ccc6c43",
    250: "6293f5a19812d5f7140a6d14648534e61860819fdf0449c2a8e51829159779b1",
    500: "21db3160bd182bcaf35cde4660728fde2f6c70c2f0d77151c2e3abe19150fe52",
    1000: "9f137df516b4c6f95b28943857d65ee8fdbfbea1893a716065d0660bb6ffd68e",
}
PRIMARY_SEEDS = (2801, 2802, 2803)
DT = 0.005
TOTAL_WALKERS = 1024


def walker_layout(total_walkers: int, ranks: int) -> dict:
    if total_walkers <= 0 or ranks <= 0 or total_walkers % ranks:
        raise ValueError("positive global walker count must be divisible by positive MPI ranks")
    return {"total_walkers": total_walkers, "ranks": ranks,
            "walkers_per_rank": total_walkers // ranks}


def imaginary_time(blocks: int, steps_per_block: int, dt: float) -> float:
    if blocks < 0 or steps_per_block <= 0 or dt <= 0:
        raise ValueError("blocks must be nonnegative and step count/timestep positive")
    return blocks * steps_per_block * dt


def assert_actual_k(requested: int, actual: int) -> None:
    if requested <= 0 or actual != requested:
        raise ValueError(f"ipie determinant count mismatch: requested={requested}, actual={actual}")


def can_freeze_protocol(classification: str) -> bool:
    return classification in {"Q2B_PLATEAU_GO", "Q2B_STRONG_TRIAL_GO"}


def resumed_calibration_ks(classification: str) -> tuple[int, ...]:
    if classification == "Q2B_PLATEAU_GO":
        return (100, 250, 500, 1000)
    if classification == "Q2B_STRONG_TRIAL_GO":
        return (250, 500, 1000)
    return ()
