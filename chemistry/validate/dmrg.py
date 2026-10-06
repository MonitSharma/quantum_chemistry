"""Production-oriented block2 DMRG utilities for FCIDUMP benchmarks.

Design goals
------------
* Never label a partial run as complete.
* Record every sweep returned by block2.
* Use immutable Hamiltonian/configuration fingerprints.
* Resume from the MPS stored in the block2 scratch directory when possible.
* Support a forward convergence schedule and a separate zero-noise reverse
  schedule for discarded-weight extrapolation.
* Record resource usage and optional wavefunction diagnostics.

The largest-bond-dimension DMRG energy is variational.  An extrapolated energy
is an estimate and is stored separately; it must not be described as a strict
upper bound.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

import numpy as np

SCHEMA_VERSION = 2


# ---------------------------------------------------------------------------
# Serialization and provenance helpers
# ---------------------------------------------------------------------------


def _json_default(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def atomic_write_json(path: str | Path, payload: Any) -> None:
    """Write JSON atomically so an interrupted process cannot corrupt it."""
    destination = Path(path).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True, default=_json_default)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, destination)


def sha256_file(path: str | Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def stable_hash(payload: Any) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=_json_default)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def detect_hardware() -> dict[str, Any]:
    information: dict[str, Any] = {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python": sys.version.replace("\n", " "),
        "logical_cpus": os.cpu_count(),
    }
    try:
        import psutil  # type: ignore

        information["physical_cpus"] = psutil.cpu_count(logical=False)
        information["ram_bytes"] = int(psutil.virtual_memory().total)
    except Exception:
        information["physical_cpus"] = None
        information["ram_bytes"] = None
    return information


def package_versions() -> dict[str, Optional[str]]:
    versions: dict[str, Optional[str]] = {"numpy": np.__version__}
    for package in ("block2", "pyblock2", "psutil"):
        try:
            from importlib.metadata import version

            versions[package] = version(package)
        except Exception:
            versions[package] = None
    return versions


def current_git_sha() -> Optional[str]:
    """Return the execution checkout revision when the run has one."""
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return os.environ.get("DMRG_GIT_SHA") or os.environ.get("GIT_SHA")


def directory_size_bytes(path: str | Path) -> int:
    root = Path(path)
    if not root.exists():
        return 0
    total = 0
    for item in root.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total


class ResourceMonitor:
    """Sample process RSS/CPU and scratch size while a calculation is running."""

    def __init__(self, scratch: str | Path, interval_s: float = 1.0) -> None:
        self.scratch = Path(scratch)
        self.interval_s = max(float(interval_s), 0.1)
        self.peak_rss_bytes = 0
        self.peak_scratch_bytes = 0
        self.cpu_time_s = 0.0
        self.current_rss_bytes = 0
        self.current_scratch_bytes = 0
        self.stage_peak_rss_bytes = 0
        self.stage_peak_scratch_bytes = 0
        self.stage_start_cpu_time_s = 0.0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._process: Any = None

    def start(self) -> "ResourceMonitor":
        try:
            import psutil  # type: ignore

            self._process = psutil.Process()
        except Exception:
            self._process = None

        def loop() -> None:
            while not self._stop.is_set():
                self.sample()
                self._stop.wait(self.interval_s)
            self.sample()

        self._thread = threading.Thread(target=loop, name="resource-monitor", daemon=True)
        self._thread.start()
        return self

    def sample(self) -> None:
        if self._process is not None:
            try:
                procs = [self._process]
                try:
                    procs.extend(self._process.children(recursive=True))
                except Exception:
                    pass
                total_rss = 0
                total_cpu = 0.0
                for proc in procs:
                    try:
                        total_rss += proc.memory_info().rss
                        times = proc.cpu_times()
                        total_cpu += times.user + times.system
                    except Exception:
                        pass
                self.peak_rss_bytes = max(self.peak_rss_bytes, int(total_rss))
                self.cpu_time_s = max(self.cpu_time_s, float(total_cpu))
                self.current_rss_bytes = int(total_rss)
            except Exception:
                pass
        try:
            current_scratch = directory_size_bytes(self.scratch)
            self.current_scratch_bytes = current_scratch
            self.peak_scratch_bytes = max(self.peak_scratch_bytes, current_scratch)
            self.stage_peak_scratch_bytes = max(self.stage_peak_scratch_bytes, current_scratch)
            self.stage_peak_rss_bytes = max(self.stage_peak_rss_bytes, self.current_rss_bytes)
        except Exception:
            pass

    def reset_stage(self) -> None:
        """Begin stage-local accounting without resetting run totals."""
        self.stage_peak_rss_bytes = self.current_rss_bytes
        self.stage_peak_scratch_bytes = self.current_scratch_bytes
        self.stage_start_cpu_time_s = self.cpu_time_s

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=max(2.0, self.interval_s * 3.0))
        self.sample()

    def __enter__(self) -> "ResourceMonitor":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop()


# ---------------------------------------------------------------------------
# Result schema
# ---------------------------------------------------------------------------


@dataclass
class SweepRecord:
    phase: str
    stage_bond_dimension: int
    sweep_index: int
    actual_bond_dimension: int
    energy: float
    delta_energy: Optional[float]
    discarded_weight: Optional[float]
    requested_noise: Optional[float]
    requested_davidson_threshold: Optional[float]
    retained_energy: Optional[float] = None


@dataclass
class StageResult:
    phase: str
    requested_bond_dimension: int
    energy: float
    discarded_weight: Optional[float]
    wall_time_s: float
    n_sweeps_completed: int
    converged: bool
    sweep_history: list[SweepRecord] = field(default_factory=list)
    peak_rss_bytes: Optional[int] = None
    peak_scratch_bytes: Optional[int] = None
    cpu_time_s: Optional[float] = None


@dataclass
class ExtrapolationResult:
    accepted: bool
    reason: str
    energy_at_zero_discarded_weight: Optional[float] = None
    uncertainty: Optional[float] = None
    slope: Optional[float] = None
    intercept: Optional[float] = None
    r_squared: Optional[float] = None
    leave_one_out_intercepts: list[float] = field(default_factory=list)
    discarded_weights: list[float] = field(default_factory=list)
    energies: list[float] = field(default_factory=list)


@dataclass
class DMRGResult:
    schema_version: int
    run_id: str
    instance: str
    status: str
    converged: bool
    error_message: Optional[str]
    traceback: Optional[str]

    fcidump_path: str
    fcidump_sha256: str
    config_hash: str

    symmetry: str
    point_group: str
    n_sites: int
    n_electrons: int
    two_s: int
    multiplicity: int
    ecore: float
    orbital_symmetries: Optional[list[int]]

    ordering_method: str
    ordering_indices: Optional[list[int]]
    requested_bond_dimensions: list[int]
    completed_bond_dimensions: list[int]
    reverse_bond_dimensions: list[int]

    seed: int
    n_threads: int
    scratch: str
    mps_tag: str
    ordering_sha256: Optional[str] = None

    forward_stages: list[StageResult] = field(default_factory=list)
    reverse_stages: list[StageResult] = field(default_factory=list)

    latest_variational_energy: Optional[float] = None
    final_variational_energy: Optional[float] = None
    # These fields deliberately distinguish a historical sweep minimum from
    # the state that was actually retained.  A sweep minimum is not promotable
    # unless the corresponding MPS is persisted and replayed.
    best_sweep_energy: Optional[float] = None
    best_sweep_stage_bond_dimension: Optional[int] = None
    best_sweep_index: Optional[int] = None
    final_in_memory_energy: Optional[float] = None
    persisted_checkpoint_energy: Optional[float] = None
    persisted_checkpoint_path: Optional[str] = None
    replayed_checkpoint_energy: Optional[float] = None
    replay_tolerance_eh: Optional[float] = None
    energy_match: Optional[bool] = None
    extrapolation: Optional[ExtrapolationResult] = None

    wall_time_s: Optional[float] = None
    cpu_time_s: Optional[float] = None
    peak_rss_bytes: Optional[int] = None
    peak_scratch_bytes: Optional[int] = None

    hardware: dict[str, Any] = field(default_factory=dict)
    software: dict[str, Optional[str]] = field(default_factory=dict)
    environment: dict[str, Optional[str]] = field(default_factory=dict)
    analysis_files: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    # Explicit Phase-2 provenance fields.  Defaults preserve compatibility with
    # result records written before this schema extension.
    git_sha: Optional[str] = None
    orbital_transform_sha256: Optional[str] = None
    zero_noise_spread: Optional[float] = None
    optimization_converged: Optional[bool] = None
    representation_converged: Optional[bool] = None
    mps_location: Optional[str] = None
    mps_manifest: Optional[str] = None
    failure_reason: Optional[str] = None
    continuation_events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def save(self, path: str | Path) -> None:
        atomic_write_json(path, self.to_dict())

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "DMRGResult":
        payload = dict(payload)
        payload["forward_stages"] = [
            _stage_from_dict(item) for item in payload.get("forward_stages", [])
        ]
        payload["reverse_stages"] = [
            _stage_from_dict(item) for item in payload.get("reverse_stages", [])
        ]
        extrap = payload.get("extrapolation")
        payload["extrapolation"] = ExtrapolationResult(**extrap) if extrap else None
        return cls(**payload)


def _stage_from_dict(payload: dict[str, Any]) -> StageResult:
    item = dict(payload)
    item["sweep_history"] = [SweepRecord(**row) for row in item.get("sweep_history", [])]
    return StageResult(**item)


def load_dmrg_result(path: str | Path) -> DMRGResult:
    with Path(path).open("r", encoding="utf-8") as handle:
        return DMRGResult.from_dict(json.load(handle))


# ---------------------------------------------------------------------------
# Validation and extrapolation
# ---------------------------------------------------------------------------


def validate_bond_dimensions(values: Sequence[int], *, descending: bool = False) -> list[int]:
    cleaned = [int(value) for value in values]
    if not cleaned:
        raise ValueError("At least one bond dimension is required")
    if any(value <= 0 for value in cleaned):
        raise ValueError(f"Bond dimensions must be positive: {cleaned}")
    if len(set(cleaned)) != len(cleaned):
        raise ValueError(f"Bond dimensions must be unique: {cleaned}")
    expected = sorted(cleaned, reverse=descending)
    if cleaned != expected:
        direction = "descending" if descending else "ascending"
        raise ValueError(f"Bond dimensions must be strictly {direction}: {cleaned}")
    return cleaned


def robust_discarded_weight_extrapolation(
    stages: Iterable[StageResult],
    *,
    min_points: int = 3,
    minimum_r_squared: float = 0.90,
    monotonic_tolerance: float = 1e-10,
) -> ExtrapolationResult:
    """Fit E = E_inf + a*w only when the reverse-schedule data are sensible."""
    points = [
        (float(stage.discarded_weight), float(stage.energy))
        for stage in stages
        if stage.converged
        and stage.discarded_weight is not None
        and math.isfinite(stage.discarded_weight)
        and stage.discarded_weight > 0.0
        and math.isfinite(stage.energy)
    ]
    points.sort(key=lambda pair: pair[0])

    if len(points) < min_points:
        return ExtrapolationResult(
            accepted=False,
            reason=f"Need at least {min_points} converged reverse-schedule points; got {len(points)}",
            discarded_weights=[point[0] for point in points],
            energies=[point[1] for point in points],
        )

    x = np.asarray([point[0] for point in points], dtype=float)
    y = np.asarray([point[1] for point in points], dtype=float)

    # Larger discarded weight should not systematically produce a lower energy.
    if np.any(np.diff(y) < -monotonic_tolerance):
        return ExtrapolationResult(
            accepted=False,
            reason="Energy is not monotone nondecreasing with discarded weight",
            discarded_weights=x.tolist(),
            energies=y.tolist(),
        )

    design = np.column_stack((x, np.ones_like(x)))
    slope, intercept = np.linalg.lstsq(design, y, rcond=None)[0]
    prediction = slope * x + intercept
    residual_sum = float(np.sum((y - prediction) ** 2))
    total_sum = float(np.sum((y - np.mean(y)) ** 2))
    r_squared = 1.0 if total_sum == 0.0 else 1.0 - residual_sum / total_sum

    if slope < -monotonic_tolerance:
        return ExtrapolationResult(
            accepted=False,
            reason="Fitted slope is negative",
            slope=float(slope),
            intercept=float(intercept),
            r_squared=float(r_squared),
            discarded_weights=x.tolist(),
            energies=y.tolist(),
        )

    leave_one_out: list[float] = []
    for omitted in range(len(x)):
        mask = np.ones(len(x), dtype=bool)
        mask[omitted] = False
        if int(np.sum(mask)) < 2:
            continue
        local_design = np.column_stack((x[mask], np.ones(int(np.sum(mask)))))
        _, local_intercept = np.linalg.lstsq(local_design, y[mask], rcond=None)[0]
        leave_one_out.append(float(local_intercept))

    best_energy = float(y[np.argmin(x)])
    extrapolation_distance = abs(best_energy - float(intercept))
    leave_one_out_spread = (
        max(abs(value - float(intercept)) for value in leave_one_out)
        if leave_one_out
        else 0.0
    )
    uncertainty = max(extrapolation_distance, leave_one_out_spread)

    accepted = bool(r_squared >= minimum_r_squared and intercept <= best_energy + monotonic_tolerance)
    reason = "accepted" if accepted else (
        f"Fit rejected: R^2={r_squared:.6f} or intercept is above the best variational energy"
    )

    return ExtrapolationResult(
        accepted=accepted,
        reason=reason,
        energy_at_zero_discarded_weight=float(intercept) if accepted else None,
        uncertainty=float(uncertainty) if accepted else None,
        slope=float(slope),
        intercept=float(intercept),
        r_squared=float(r_squared),
        leave_one_out_intercepts=leave_one_out,
        discarded_weights=x.tolist(),
        energies=y.tolist(),
    )


# ---------------------------------------------------------------------------
# Main DMRG workflow
# ---------------------------------------------------------------------------


def _make_schedules(
    maximum_sweeps: int,
    minimum_sweeps: int,
    zero_noise_sweeps: int,
    noise: float,
    final_davidson_threshold: float,
    early_davidson_threshold: float,
) -> tuple[list[float], list[float]]:
    if maximum_sweeps < 2:
        raise ValueError("maximum_sweeps must be at least 2")
    zero_noise_sweeps = min(max(int(zero_noise_sweeps), 2), maximum_sweeps)
    # block2 terminates only on a zero-noise sweep. Keeping at least
    # minimum_sweeps-1 noisy warm-up sweeps prevents a nominally converged
    # calculation from stopping before the requested minimum amount of work.
    noisy_sweeps = min(
        maximum_sweeps - zero_noise_sweeps,
        max(int(minimum_sweeps) - 1, 0),
    )
    zero_sweeps = maximum_sweeps - noisy_sweeps
    noises = [float(noise)] * noisy_sweeps + [0.0] * zero_sweeps
    thresholds = [float(early_davidson_threshold)] * noisy_sweeps + [
        float(final_davidson_threshold)
    ] * zero_sweeps
    return noises, thresholds


def _parse_stage(
    driver: Any,
    *,
    phase: str,
    requested_bond_dimension: int,
    wall_time_s: float,
    noises: Sequence[float],
    thresholds: Sequence[float],
    energy_tolerance: float,
    n_stable_sweeps: int = 3,
    peak_rss_bytes: Optional[int] = None,
    peak_scratch_bytes: Optional[int] = None,
    cpu_time_s: Optional[float] = None,
) -> StageResult:
    bond_dimensions, discarded_weights, energies = driver.get_dmrg_results()
    bond_dimensions = np.asarray(bond_dimensions, dtype=int).ravel()
    discarded_weights = np.asarray(discarded_weights, dtype=float).ravel()
    energies_array = np.asarray(energies, dtype=float)
    if energies_array.ndim > 1:
        energies_array = energies_array[:, 0]
    energies_array = energies_array.ravel()

    n = int(len(energies_array))
    records: list[SweepRecord] = []
    previous: Optional[float] = None
    for index in range(n):
        current = float(energies_array[index])
        delta = None if previous is None else current - previous
        previous = current
        dw: Optional[float]
        if index < len(discarded_weights) and math.isfinite(float(discarded_weights[index])):
            dw = float(discarded_weights[index])
        else:
            dw = None
        records.append(
            SweepRecord(
                phase=phase,
                stage_bond_dimension=int(requested_bond_dimension),
                sweep_index=index + 1,
                actual_bond_dimension=(
                    int(bond_dimensions[index])
                    if index < len(bond_dimensions)
                    else int(requested_bond_dimension)
                ),
                energy=current,
                delta_energy=delta,
                discarded_weight=dw,
                requested_noise=float(noises[index]) if index < len(noises) else None,
                requested_davidson_threshold=(
                    float(thresholds[index]) if index < len(thresholds) else None
                ),
            )
        )

    final_energy = float(energies_array[-1])
    final_dw = (
        float(discarded_weights[-1])
        if len(discarded_weights) and math.isfinite(float(discarded_weights[-1]))
        else None
    )
    n_stable = max(int(n_stable_sweeps), 1)
    completed_noises = list(noises[:n])
    if n < n_stable + 1:
        converged = False
    else:
        tail_noises = completed_noises[-n_stable:]
        tail_deltas = np.diff(energies_array[-(n_stable + 1):])
        converged = bool(
            len(completed_noises) >= n_stable
            and all(noise == 0.0 for noise in tail_noises)
            and np.max(np.abs(tail_deltas)) <= energy_tolerance
        )

    return StageResult(
        phase=phase,
        requested_bond_dimension=int(requested_bond_dimension),
        energy=final_energy,
        discarded_weight=final_dw,
        wall_time_s=round(float(wall_time_s), 3),
        n_sweeps_completed=n,
        converged=converged,
        sweep_history=records,
        peak_rss_bytes=peak_rss_bytes,
        peak_scratch_bytes=peak_scratch_bytes,
        cpu_time_s=cpu_time_s,
    )


def _run_stage_with_best_checkpoint(
    driver: Any,
    mpo: Any,
    ket: Any,
    *,
    bond_dimension: int,
    noises: Sequence[float],
    thresholds: Sequence[float],
    tol: float,
    iprint: int,
    best_tag: str,
    best_energy: Optional[float],
    copy_warnings: list[str],
) -> tuple[list[SweepRecord], Optional[float]]:
    """Run a stage one sweep at a time and persist its best retained state.

    ``DMRGDriver.dmrg`` only exposes sweep statistics after a multi-sweep call,
    by which time the in-memory ket is the final sweep.  Calling it one sweep
    at a time lets us copy the actual best state immediately, preventing a
    better state from disappearing at a restart boundary.
    """
    records: list[SweepRecord] = []
    previous: Optional[float] = None
    for index, (noise, threshold) in enumerate(zip(noises, thresholds), start=1):
        driver.dmrg(
            mpo,
            ket,
            n_sweeps=1,
            bond_dims=[bond_dimension],
            noises=[noise],
            thrds=[threshold],
            iprint=iprint,
            tol=tol,
        )
        _bond_dims, discarded_weights, energies = driver.get_dmrg_results()
        energy_array = np.asarray(energies, dtype=float)
        if energy_array.ndim > 1:
            energy_array = energy_array[:, 0]
        energy = float(energy_array[-1])
        discarded = None
        if len(discarded_weights) and math.isfinite(float(discarded_weights[-1])):
            discarded = float(discarded_weights[-1])
        records.append(
            SweepRecord(
                phase="forward",
                stage_bond_dimension=int(bond_dimension),
                sweep_index=index,
                actual_bond_dimension=int(bond_dimension),
                energy=energy,
                delta_energy=None if previous is None else energy - previous,
                discarded_weight=discarded,
                requested_noise=float(noise),
                requested_davidson_threshold=float(threshold),
            )
        )
        previous = energy
        # Ritz values precede truncation; rank the actual retained states.
        retained_energy = float(driver.expectation(ket, mpo, ket, iprint=0))
        if not math.isfinite(retained_energy):
            raise RuntimeError("Non-finite retained MPS energy")
        records[-1].retained_energy = retained_energy
        if best_energy is None or retained_energy < best_energy:
            try:
                driver.copy_mps(ket, best_tag)
                best_energy = retained_energy
            except Exception as exc:
                raise RuntimeError(
                    f"Could not persist best MPS at sweep {index} of M={bond_dimension}"
                ) from exc
    return records, best_energy


def _result_config_payload(
    *,
    fcidump_sha256: str,
    symm: str,
    point_group: str,
    reorder: str,
    bond_dims: Sequence[int],
    reverse_bond_dims: Sequence[int],
    seed: int,
    n_threads: int,
    minimum_sweeps: int,
    maximum_sweeps: int,
    zero_noise_sweeps: int,
    energy_tolerance: float,
    final_davidson_threshold: float,
    early_davidson_threshold: float,
    max_peak_rss_gib_before_next_stage: Optional[float],
    experiment_profile_sha256: Optional[str] = None,
) -> dict[str, Any]:
    payload = {
        "fcidump_sha256": fcidump_sha256,
        "symmetry": symm.upper(),
        "point_group": point_group.lower(),
        "ordering": reorder.lower(),
        "bond_dimensions": list(map(int, bond_dims)),
        "reverse_bond_dimensions": list(map(int, reverse_bond_dims)),
        "seed": int(seed),
        "n_threads": int(n_threads),
        "minimum_sweeps": int(minimum_sweeps),
        "maximum_sweeps": int(maximum_sweeps),
        "zero_noise_sweeps": int(zero_noise_sweeps),
        "energy_tolerance": float(energy_tolerance),
        "final_davidson_threshold": float(final_davidson_threshold),
        "early_davidson_threshold": float(early_davidson_threshold),
    }
    # Preserve the historical configuration hash when the new gate is unused,
    # so existing non-HPC checkpoints remain resumable.
    if max_peak_rss_gib_before_next_stage is not None:
        payload["max_peak_rss_gib_before_next_stage"] = float(
            max_peak_rss_gib_before_next_stage
        )
    if experiment_profile_sha256 is not None:
        payload["experiment_profile_sha256"] = str(experiment_profile_sha256)
    return payload


def _rss_promotion_stop_message(
    *,
    measured_peak_bytes: int,
    limit_gib: float,
    next_bond_dimension: int,
) -> Optional[str]:
    """Return the checkpoint-stop reason when an inter-stage RSS gate trips."""
    limit_bytes = int(float(limit_gib) * (1024**3))
    if int(measured_peak_bytes) < limit_bytes:
        return None
    return (
        "Stopped before forward bond dimension "
        f"M={int(next_bond_dimension)}: measured peak RSS "
        f"{int(measured_peak_bytes) / (1024**3):.3f} GiB reached the "
        f"{float(limit_gib):.3f} GiB promotion limit"
    )


def _resume_compatible(
    previous: DMRGResult,
    *,
    fcidump_sha256: str,
    symm: str,
    point_group: str,
    reorder: str,
    ordering_indices: Optional[list[int]],
    seed: int,
    n_threads: int,
    scratch_path: Path,
    mps_tag: str,
    forward_dims: Sequence[int],
    reverse_dims: Sequence[int],
    ordering_sha256: Optional[str] = None,
) -> bool:
    """Check whether an existing MPS may be extended in place.

    A bond-dimension extension intentionally changes the configuration hash,
    but it is still a valid warm start when all Hamiltonian/solver identity
    fields match and every completed stage is present in the new schedule.
    This prevents an M=250,500 checkpoint from being discarded merely because
    the caller requests M=1000.
    """
    completed = list(previous.completed_bond_dimensions)
    requested = list(previous.requested_bond_dimensions)
    forward = list(map(int, forward_dims))
    reverse = list(map(int, reverse_dims))
    current_order_hash = stable_hash({
        "ordering_indices": ordering_indices if ordering_indices is not None
        else list(range(previous.n_sites))
    })
    previous_order_hash = stable_hash({
        "ordering_indices": previous.ordering_indices if previous.ordering_indices is not None
        else list(range(previous.n_sites))
    })
    return bool(
        previous.fcidump_sha256 == fcidump_sha256
        and previous.symmetry.upper() == symm.upper()
        and previous.point_group.lower() == point_group.lower()
        and previous.ordering_method.lower() == reorder.lower()
        and previous.ordering_indices == ordering_indices
        and current_order_hash == previous_order_hash
        and (ordering_sha256 is None or ordering_sha256 == current_order_hash)
        and (previous.ordering_sha256 is None or previous.ordering_sha256 == previous_order_hash)
        and previous.seed == int(seed)
        and previous.n_threads == int(n_threads)
        and Path(previous.scratch).resolve() == scratch_path
        and previous.mps_tag == mps_tag
        and completed == forward[:len(completed)]
        and requested == forward[:len(requested)]
        and not previous.reverse_stages
        and not reverse
    )


def _needs_top_continuation(result: DMRGResult, forward_dims: Sequence[int]) -> bool:
    return bool(
        list(result.completed_bond_dimensions) == list(forward_dims)
        and result.forward_stages
        and result.forward_stages[-1].requested_bond_dimension == forward_dims[-1]
        and not result.forward_stages[-1].converged
        and not result.reverse_stages
    )


def run_dmrg(
    fcidump_path: str | Path,
    instance: str,
    bond_dims: Sequence[int],
    *,
    reverse_bond_dims: Sequence[int] = (),
    symm: str = "SU2",
    point_group: str = "c1",
    reorder: str = "fiedler",
    n_threads: Optional[int] = None,
    scratch: str | Path = "./scratch",
    checkpoint_path: str | Path = "dmrg_result.json",
    seed: int = 1234,
    minimum_sweeps: int = 6,
    maximum_sweeps: int = 20,
    zero_noise_sweeps: int = 4,
    n_stable_sweeps: int = 3,
    energy_tolerance: float = 1e-8,
    final_davidson_threshold: float = 1e-9,
    early_davidson_threshold: float = 1e-6,
    stack_mem_gb: float = 8.0,
    max_peak_rss_gib_before_next_stage: Optional[float] = None,
    experiment_profile_sha256: Optional[str] = None,
    resume: bool = True,
    require_resume: bool = False,
    skip_if_complete: bool = True,
    continue_unconverged_top: bool = False,
    compute_observables: bool = False,
    sample_csf_count: int = 0,
    iprint: int = 1,
    mps_tag: str = "KET",
) -> DMRGResult:
    """Run a staged two-site DMRG calculation with optional reverse schedule.

    Notes
    -----
    * ``maximum_sweeps`` is a cap. block2 may stop earlier once its energy
      tolerance is met during a zero-noise sweep.
    * ``minimum_sweeps`` is recorded and checked as part of the final status;
      block2 itself does not expose a separate minimum-sweep argument.
    * Resume requires matching Hamiltonian/solver identity. A schedule may be
      extended (for example M=250,500 to M=250,500,1000) without discarding
      the existing MPS; the result record receives the new configuration hash.
    * ``require_resume`` refuses a missing or incompatible warm start rather
      than creating a random state; rejected existing result bytes are preserved.
    * When ``max_peak_rss_gib_before_next_stage`` is set, the runner
      checkpoints and returns a partial result instead of beginning another
      bond-dimension stage after the measured peak reaches that limit.
    """
    # pyrefly: ignore [missing-import]
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    fcidump = Path(fcidump_path).expanduser().resolve()
    if not fcidump.is_file():
        raise FileNotFoundError(f"FCIDUMP not found: {fcidump}")
    checkpoint = Path(checkpoint_path).expanduser().resolve()
    scratch_path = Path(scratch).expanduser().resolve()
    scratch_path.mkdir(parents=True, exist_ok=True)

    forward_dims = validate_bond_dimensions(bond_dims, descending=False)
    reverse_dims = (
        validate_bond_dimensions(reverse_bond_dims, descending=True)
        if reverse_bond_dims
        else []
    )
    if reverse_dims and reverse_dims[0] > forward_dims[-1]:
        raise ValueError("The reverse schedule cannot exceed the largest forward bond dimension")
    if minimum_sweeps < 2 or maximum_sweeps < minimum_sweeps:
        raise ValueError("Require 2 <= minimum_sweeps <= maximum_sweeps")
    if (
        max_peak_rss_gib_before_next_stage is not None
        and max_peak_rss_gib_before_next_stage <= 0
    ):
        raise ValueError("max_peak_rss_gib_before_next_stage must be positive")

    if n_threads is None:
        n_threads = int(os.environ.get("OMP_NUM_THREADS", os.cpu_count() or 4))
    n_threads = max(1, int(n_threads))

    fcidump_digest = sha256_file(fcidump)
    config_payload = _result_config_payload(
        fcidump_sha256=fcidump_digest,
        symm=symm,
        point_group=point_group,
        reorder=reorder,
        bond_dims=forward_dims,
        reverse_bond_dims=reverse_dims,
        seed=seed,
        n_threads=n_threads,
        minimum_sweeps=minimum_sweeps,
        maximum_sweeps=maximum_sweeps,
        zero_noise_sweeps=zero_noise_sweeps,
        energy_tolerance=energy_tolerance,
        final_davidson_threshold=final_davidson_threshold,
        early_davidson_threshold=early_davidson_threshold,
        max_peak_rss_gib_before_next_stage=max_peak_rss_gib_before_next_stage,
        experiment_profile_sha256=experiment_profile_sha256,
    )
    config_hash = stable_hash(config_payload)

    previous: Optional[DMRGResult] = None
    if checkpoint.exists():
        try:
            previous = load_dmrg_result(checkpoint)
        except Exception:
            previous = None

    if (
        previous is not None
        and previous.config_hash == config_hash
        and previous.fcidump_sha256 == fcidump_digest
        and previous.status == "complete"
        and previous.converged
        and skip_if_complete
    ):
        return previous

    if continue_unconverged_top and (not resume or previous is None or reverse_dims):
        raise ValueError("Top-M continuation requires an existing forward-only checkpoint and resume")
    if require_resume and (not resume or previous is None):
        raise ValueError("Required warm start needs a readable checkpoint and resume")

    symmetry_name = symm.upper()
    if symmetry_name == "SU2":
        symmetry_type = SymmetryTypes.SU2
    elif symmetry_name == "SZ":
        symmetry_type = SymmetryTypes.SZ
    else:
        raise ValueError("symm must be 'SU2' or 'SZ'")

    np.random.seed(seed)
    start_time = time.perf_counter()
    monitor = ResourceMonitor(scratch_path).start()
    driver: Any = None
    result: Optional[DMRGResult] = None

    try:
        driver = DMRGDriver(
            scratch=str(scratch_path),
            symm_type=symmetry_type,
            n_threads=n_threads,
            stack_mem=int(float(stack_mem_gb) * 1e9),
        )
        driver.read_fcidump(filename=str(fcidump), pg=point_group.lower(), iprint=iprint)

        n_sites = int(driver.n_sites)
        h1e = np.asarray(driver.h1e)
        g2e = driver.unpack_g2e(driver.g2e, n_sites=n_sites)
        ecore = float(driver.ecore)
        orbital_symmetries = (
            [int(value) for value in driver.orb_sym]
            if driver.orb_sym is not None
            else None
        )

        ordering_indices: Optional[list[int]] = None
        ordering = reorder.lower()
        if ordering not in {"none", "fiedler", "gaopt"}:
            raise ValueError("reorder must be one of: none, fiedler, gaopt")
        if ordering != "none":
            indices = np.asarray(
                driver.orbital_reordering(h1e, g2e, method=ordering),
                dtype=int,
            )
            h1e = h1e[np.ix_(indices, indices)]
            g2e = g2e[np.ix_(indices, indices, indices, indices)]
            if orbital_symmetries is not None:
                orbital_symmetries = [orbital_symmetries[index] for index in indices]
            ordering_indices = indices.tolist()
        ordering_sha256 = stable_hash({"ordering_indices": ordering_indices or list(range(n_sites))})

        driver.initialize_system(
            n_sites=n_sites,
            n_elec=int(driver.n_elec),
            spin=int(driver.spin),
            orb_sym=orbital_symmetries,
        )
        mpo = driver.get_qc_mpo(
            h1e=h1e,
            g2e=g2e,
            ecore=ecore,
            unpack_g2e=False,
            iprint=iprint,
        )

        if (
            resume
            and previous is not None
            and _resume_compatible(
                previous,
                fcidump_sha256=fcidump_digest,
                symm=symm,
                point_group=point_group,
                reorder=reorder,
                ordering_indices=ordering_indices,
                seed=seed,
                n_threads=n_threads,
                scratch_path=scratch_path,
                mps_tag=mps_tag,
                ordering_sha256=ordering_sha256,
                forward_dims=forward_dims,
                reverse_dims=reverse_dims,
            )
        ):
            source_snapshot = previous.to_dict()
            result = previous
            result.config_hash = config_hash
            result.requested_bond_dimensions = forward_dims
            result.reverse_bond_dimensions = reverse_dims
            result.status = "running"
            result.error_message = None
            result.traceback = None
            result.warnings.append(
                "Resumed from existing checkpoint and scratch MPS; "
                "configuration schedule may have been extended"
            )
            try:
                ket = driver.load_mps(mps_tag, nroots=1)
                driver.fix_restarting_mps(ket)
            except Exception as exc:
                raise RuntimeError("Cannot resume retained MPS; source scratch must be restored") from exc
            if continue_unconverged_top and _needs_top_continuation(result, forward_dims):
                block = len(result.continuation_events) + 1
                source_tag = f"{mps_tag}_SOURCE_{block:03d}"
                source_json = checkpoint.with_name(f"{checkpoint.stem}_before_continuation_{block:03d}.json")
                if source_json.exists():
                    raise FileExistsError(source_json)
                driver.copy_mps(ket, source_tag)
                source = source_snapshot
                source["mps_tag"] = source_tag
                source["mps_location"] = f"{scratch_path}::{source_tag}"
                source["persisted_checkpoint_path"] = str(source_json)
                atomic_write_json(source_json, source)
                result.continuation_events.append({
                    "block": block, "source_result": str(source_json),
                    "source_mps_tag": source_tag, "bond_dimension": forward_dims[-1],
                    "maximum_sweeps": maximum_sweeps, "noise": 0.0,
                    "davidson_threshold": final_davidson_threshold,
                    "git_sha": current_git_sha(), "started_unix": time.time(),
                })
            # Seed BEST from the canonical retained state, including legacy runs.
            driver.copy_mps(ket, f"{mps_tag}_BEST")
            result.persisted_checkpoint_energy = float(driver.expectation(ket, mpo, ket))
            result.replayed_checkpoint_energy = None
            result.energy_match = None
            result.replay_tolerance_eh = None
            result.analysis_files.pop("retained_checkpoint_replay", None)
            result.ordering_sha256 = ordering_sha256
            result.converged = False
            result.final_variational_energy = None
        else:
            if continue_unconverged_top or require_resume:
                raise ValueError("Existing checkpoint is incompatible with required continuation")
            run_id = f"{instance}-{int(time.time())}-{config_hash[:10]}"
            result = DMRGResult(
                schema_version=SCHEMA_VERSION,
                run_id=run_id,
                instance=instance,
                status="running",
                converged=False,
                error_message=None,
                traceback=None,
                fcidump_path=str(fcidump),
                fcidump_sha256=fcidump_digest,
                config_hash=config_hash,
                symmetry=symmetry_name,
                point_group=point_group.lower(),
                n_sites=n_sites,
                n_electrons=int(driver.n_elec),
                two_s=int(driver.spin),
                multiplicity=int(driver.spin) + 1,
                ecore=ecore,
                orbital_symmetries=orbital_symmetries,
                ordering_method=ordering,
                ordering_indices=ordering_indices,
                requested_bond_dimensions=forward_dims,
                completed_bond_dimensions=[],
                reverse_bond_dimensions=reverse_dims,
                seed=int(seed),
                n_threads=n_threads,
                scratch=str(scratch_path),
                mps_tag=mps_tag,
                ordering_sha256=ordering_sha256,
                hardware=detect_hardware(),
                software=package_versions(),
                environment={
                    name: os.environ.get(name)
                    for name in (
                        "OMP_NUM_THREADS",
                        "MKL_NUM_THREADS",
                        "OPENBLAS_NUM_THREADS",
                        "VECLIB_MAXIMUM_THREADS",
                    )
                },
            )
            ket = driver.get_random_mps(
                tag=mps_tag,
                bond_dim=forward_dims[0],
                nroots=1,
            )

        result.git_sha = result.git_sha or current_git_sha()
        result.mps_location = f"{scratch_path}::{mps_tag}"
        result.optimization_converged = result.converged
        result.representation_converged = False
        result.failure_reason = result.error_message
        result.save(checkpoint)
        completed = set(result.completed_bond_dimensions)
        continue_top = continue_unconverged_top and _needs_top_continuation(result, forward_dims)
        best_retained_energy = result.persisted_checkpoint_energy

        for stage_index, bond_dimension in enumerate(forward_dims):
            continuing = continue_top and bond_dimension == forward_dims[-1]
            if bond_dimension in completed and not continuing:
                continue
            if stage_index > 0 and max_peak_rss_gib_before_next_stage is not None:
                monitor.sample()
                measured_peak = max(
                    int(result.peak_rss_bytes or 0),
                    int(monitor.peak_rss_bytes),
                )
                message = _rss_promotion_stop_message(
                    measured_peak_bytes=measured_peak,
                    limit_gib=max_peak_rss_gib_before_next_stage,
                    next_bond_dimension=bond_dimension,
                )
                if message is not None:
                    if message not in result.warnings:
                        result.warnings.append(message)
                    result.wall_time_s = round(time.perf_counter() - start_time, 3)
                    result.peak_rss_bytes = measured_peak
                    result.peak_scratch_bytes = max(
                        int(result.peak_scratch_bytes or 0),
                        int(monitor.peak_scratch_bytes),
                    )
                    result.cpu_time_s = max(
                        float(result.cpu_time_s or 0.0),
                        float(monitor.cpu_time_s),
                    )
                    result.save(checkpoint)
                    break
            stage_noise = 1e-4 if stage_index == 0 else 1e-5
            noises, thresholds = _make_schedules(
                maximum_sweeps,
                minimum_sweeps,
                zero_noise_sweeps,
                stage_noise,
                final_davidson_threshold,
                early_davidson_threshold,
            )
            if continuing:
                noises = [0.0] * maximum_sweeps
                thresholds = [float(final_davidson_threshold)] * maximum_sweeps
            stage_start = time.perf_counter()
            monitor.reset_stage()
            stage_records, best_retained_energy = _run_stage_with_best_checkpoint(
                driver,
                mpo,
                ket,
                bond_dimension=bond_dimension,
                noises=noises,
                thresholds=thresholds,
                tol=energy_tolerance,
                iprint=iprint,
                best_tag=f"{mps_tag}_BEST",
                best_energy=best_retained_energy,
                copy_warnings=result.warnings,
            )
            stage_energies = np.asarray([record.energy for record in stage_records])
            stage_deltas = np.diff(stage_energies)
            stage_converged = bool(
                len(stage_records) >= max(int(n_stable_sweeps), 1) + 1
                and all(
                    record.requested_noise == 0.0
                    for record in stage_records[-max(int(n_stable_sweeps), 1):]
                )
                and np.max(np.abs(stage_deltas[-max(int(n_stable_sweeps), 1):]))
                <= energy_tolerance
            )
            stage = StageResult(
                phase="forward",
                requested_bond_dimension=int(bond_dimension),
                energy=float(stage_records[-1].energy),
                discarded_weight=stage_records[-1].discarded_weight,
                wall_time_s=round(time.perf_counter() - stage_start, 3),
                n_sweeps_completed=len(stage_records),
                converged=stage_converged,
                sweep_history=stage_records,
                peak_rss_bytes=(monitor.sample() or monitor.stage_peak_rss_bytes),
                peak_scratch_bytes=monitor.stage_peak_scratch_bytes,
                cpu_time_s=max(0.0, monitor.cpu_time_s - monitor.stage_start_cpu_time_s),
            )
            if continuing:
                stage.phase = "forward_continuation"
                for record in stage.sweep_history:
                    record.phase = "forward_continuation"
            result.forward_stages.append(stage)
            if bond_dimension not in completed:
                result.completed_bond_dimensions.append(bond_dimension)
                completed.add(bond_dimension)
            result.latest_variational_energy = stage.energy
            result.final_in_memory_energy = stage.energy
            sweep_candidates = [
                (sweep.energy, completed_stage.requested_bond_dimension, sweep.sweep_index)
                for completed_stage in result.forward_stages
                for sweep in completed_stage.sweep_history
            ]
            if sweep_candidates:
                best = min(sweep_candidates, key=lambda item: item[0])
                result.best_sweep_energy = float(best[0])
                result.best_sweep_stage_bond_dimension = int(best[1])
                result.best_sweep_index = int(best[2])
            # Make the canonical KET tag refer to the best state, so existing
            # replay and resume paths load the state whose energy is recorded.
            best_ket = driver.load_mps(f"{mps_tag}_BEST", nroots=1)
            # Keep BEST immutable during the next stage: optimize a distinct KET.
            ket = driver.copy_mps(best_ket, mps_tag)
            result.persisted_checkpoint_energy = float(driver.expectation(ket, mpo, ket))
            if not math.isfinite(result.persisted_checkpoint_energy):
                raise RuntimeError("Non-finite canonical checkpoint energy")
            if abs(result.persisted_checkpoint_energy - float(best_retained_energy)) > 1e-8:
                raise RuntimeError("Canonical checkpoint does not match the selected retained state")
            result.latest_variational_energy = result.persisted_checkpoint_energy
            # The checkpoint energy is intentionally not called a replay until
            # an independent read-only evaluation has been performed.
            result.persisted_checkpoint_path = str(checkpoint)
            result.wall_time_s = round(time.perf_counter() - start_time, 3)
            result.peak_rss_bytes = monitor.peak_rss_bytes
            result.peak_scratch_bytes = monitor.peak_scratch_bytes
            result.cpu_time_s = monitor.cpu_time_s
            result.save(checkpoint)

        all_forward_done = result.completed_bond_dimensions == forward_dims
        final_stage = result.forward_stages[-1] if result.forward_stages else None
        forward_converged = bool(
            all_forward_done
            and final_stage is not None
            and final_stage.requested_bond_dimension == forward_dims[-1]
            and final_stage.converged
        )
        if forward_converged:
            result.final_variational_energy = result.persisted_checkpoint_energy
            result.final_in_memory_energy = final_stage.energy

        # Reverse schedule: independent zero-noise points for extrapolation.
        if forward_converged and reverse_dims:
            result.reverse_stages = []
            try:
                reverse_ket = driver.copy_mps(ket, f"{mps_tag}_REVERSE")
            except Exception:
                reverse_ket = ket
                result.warnings.append(
                    "Reverse schedule reuses the best MPS because copy_mps failed"
                )

            reverse_noises = [0.0] * maximum_sweeps
            reverse_thresholds = [float(final_davidson_threshold)] * maximum_sweeps
            for bond_dimension in reverse_dims:
                stage_start = time.perf_counter()
                monitor.reset_stage()
                driver.dmrg(
                    mpo,
                    reverse_ket,
                    n_sweeps=maximum_sweeps,
                    bond_dims=[bond_dimension] * maximum_sweeps,
                    noises=reverse_noises,
                    thrds=reverse_thresholds,
                    iprint=iprint,
                    tol=energy_tolerance,
                )
                stage = _parse_stage(
                    driver,
                    phase="reverse",
                    requested_bond_dimension=bond_dimension,
                    wall_time_s=time.perf_counter() - stage_start,
                    noises=reverse_noises,
                    thresholds=reverse_thresholds,
                    energy_tolerance=energy_tolerance,
                    n_stable_sweeps=n_stable_sweeps,
                    peak_rss_bytes=(monitor.sample() or monitor.stage_peak_rss_bytes),
                    peak_scratch_bytes=monitor.stage_peak_scratch_bytes,
                    cpu_time_s=max(0.0, monitor.cpu_time_s - monitor.stage_start_cpu_time_s),
                )
                result.reverse_stages.append(stage)
                result.wall_time_s = round(time.perf_counter() - start_time, 3)
                result.peak_rss_bytes = monitor.peak_rss_bytes
                result.peak_scratch_bytes = monitor.peak_scratch_bytes
                result.cpu_time_s = monitor.cpu_time_s
                result.save(checkpoint)

            result.extrapolation = robust_discarded_weight_extrapolation(
                result.reverse_stages
            )

        # Optional diagnostics are deliberately isolated: failure here does not
        # invalidate a variational energy. A completed top-M stage is sufficient
        # for diagnostics even when it did not satisfy the strict stable-sweep
        # convergence gate. This matters for long, capped production runs: the
        # latest MPS is still a valid variational state and its 1-RDM/natural
        # orbitals are useful inputs for follow-up calculations. Such artifacts
        # are explicitly labelled through a warning and must not be presented as
        # diagnostics of a converged state.
        analysis_ready = bool(
            all_forward_done
            and final_stage is not None
            and final_stage.requested_bond_dimension == forward_dims[-1]
        )
        if analysis_ready and (compute_observables or sample_csf_count > 0):
            analysis_dir = checkpoint.parent / f"{checkpoint.stem}_analysis"
            analysis_dir.mkdir(parents=True, exist_ok=True)
            if forward_converged:
                try:
                    best_ket = driver.load_mps(f"{mps_tag}_BEST", nroots=1)
                except Exception:
                    best_ket = ket
            else:
                best_ket = ket
                result.warnings.append(
                    "Analysis computed from the latest completed top-M MPS, "
                    "which did not pass the strict convergence gate"
                )

            if compute_observables:
                try:
                    one_pdm = np.asarray(driver.get_1pdm(best_ket, iprint=0))
                    one_pdm_path = analysis_dir / "one_pdm.npy"
                    np.save(one_pdm_path, one_pdm)
                    result.analysis_files["one_pdm"] = str(one_pdm_path)

                    hermitian_one_pdm = 0.5 * (one_pdm + one_pdm.T.conj())
                    natural_occupations, natural_orbitals = np.linalg.eigh(
                        hermitian_one_pdm
                    )
                    descending = np.argsort(natural_occupations)[::-1]
                    natural_occupations = natural_occupations[descending]
                    natural_orbitals = natural_orbitals[:, descending]
                    occupations_path = analysis_dir / "natural_occupations.json"
                    atomic_write_json(
                        occupations_path,
                        {"natural_occupations": natural_occupations.tolist()},
                    )
                    result.analysis_files["natural_occupations"] = str(occupations_path)
                    orbitals_path = analysis_dir / "natural_orbital_coefficients.npy"
                    np.save(orbitals_path, natural_orbitals)
                    result.analysis_files["natural_orbital_coefficients"] = str(
                        orbitals_path
                    )
                except Exception as exc:
                    result.warnings.append(f"1PDM analysis failed: {exc!r}")

                try:
                    entropies = np.asarray(
                        driver.get_orbital_entropies_use_npdm(
                            best_ket,
                            orb_type=1,
                            iprint=0,
                        )
                    )
                    entropy_path = analysis_dir / "single_orbital_entropies.npy"
                    np.save(entropy_path, entropies)
                    result.analysis_files["single_orbital_entropies"] = str(entropy_path)
                except Exception as exc:
                    result.warnings.append(f"Orbital-entropy analysis failed: {exc!r}")

                try:
                    interaction = np.asarray(
                        driver.get_orbital_interaction_matrix(
                            best_ket,
                            use_npdm=True,
                            iprint=0,
                        )
                    )
                    interaction_path = analysis_dir / "orbital_interaction_matrix.npy"
                    np.save(interaction_path, interaction)
                    result.analysis_files["orbital_interaction_matrix"] = str(
                        interaction_path
                    )
                except Exception as exc:
                    result.warnings.append(f"Orbital-interaction analysis failed: {exc!r}")

                try:
                    bipartite = np.asarray(driver.get_bipartite_entanglement(best_ket))
                    bipartite_path = analysis_dir / "bipartite_entanglement.npy"
                    np.save(bipartite_path, bipartite)
                    result.analysis_files["bipartite_entanglement"] = str(
                        bipartite_path
                    )
                except Exception as exc:
                    result.warnings.append(f"Bipartite-entanglement analysis failed: {exc!r}")

            if sample_csf_count > 0:
                try:
                    # Current block2 exposes deterministic coefficient extraction
                    # as get_csf_coefficients (not sample_csf_coefficients).  Use a
                    # frozen cutoff to avoid an exponential all-CI enumeration,
                    # then rank by |coefficient| and truncate deterministically.
                    if not hasattr(driver, "get_csf_coefficients"):
                        raise RuntimeError("installed block2 driver lacks get_csf_coefficients")
                    configurations, coefficients = driver.get_csf_coefficients(
                        best_ket, cutoff=1e-3, max_print=int(sample_csf_count),
                        fci_conv=True, iprint=0,
                    )
                    configurations = np.asarray(configurations, dtype=np.uint8)
                    coefficients = np.asarray(coefficients)
                    order = np.argsort(-np.abs(coefficients), kind="stable")[:int(sample_csf_count)]
                    configurations = configurations[order]
                    coefficients = coefficients[order]
                    sample_path = analysis_dir / "mps_csf_samples.npz"
                    np.savez_compressed(
                        sample_path,
                        configurations=np.asarray(configurations, dtype=np.uint8),
                        coefficients=np.asarray(coefficients),
                    )
                    result.analysis_files["mps_csf_samples"] = str(sample_path)
                except Exception as exc:
                    result.warnings.append(f"CSF sampling failed: {exc!r}")

        result.converged = forward_converged
        if forward_converged:
            result.status = "complete"
        elif result.completed_bond_dimensions:
            result.status = "partial"
        else:
            result.status = "failed"
        result.wall_time_s = round(time.perf_counter() - start_time, 3)
        monitor.sample()
        result.peak_rss_bytes = monitor.peak_rss_bytes
        result.peak_scratch_bytes = monitor.peak_scratch_bytes
        result.cpu_time_s = monitor.cpu_time_s
        result.git_sha = result.git_sha or current_git_sha()
        result.optimization_converged = result.converged
        result.representation_converged = False
        result.failure_reason = result.error_message
        zero_noise_energies = [
            sweep.energy
            for stage in result.forward_stages
            for sweep in stage.sweep_history
            if sweep.requested_noise == 0.0
        ]
        result.zero_noise_spread = (
            float(max(zero_noise_energies) - min(zero_noise_energies))
            if zero_noise_energies
            else None
        )
        result.save(checkpoint)
        return result

    except Exception as exc:
        if result is None and previous is not None and resume:
            # Rejected resume must not overwrite an existing source result.
            raise
        if result is None:
            # If failure occurs before FCIDUMP metadata is available, create a
            # minimal valid result rather than losing all provenance.
            result = DMRGResult(
                schema_version=SCHEMA_VERSION,
                run_id=f"{instance}-{int(time.time())}-{config_hash[:10]}",
                instance=instance,
                status="failed",
                converged=False,
                error_message=str(exc),
                traceback=traceback.format_exc(),
                fcidump_path=str(fcidump),
                fcidump_sha256=fcidump_digest,
                config_hash=config_hash,
                symmetry=symmetry_name,
                point_group=point_group.lower(),
                n_sites=-1,
                n_electrons=-1,
                two_s=-1,
                multiplicity=-1,
                ecore=float("nan"),
                orbital_symmetries=None,
                ordering_method=reorder.lower(),
                ordering_indices=None,
                requested_bond_dimensions=forward_dims,
                completed_bond_dimensions=[],
                reverse_bond_dimensions=reverse_dims,
                seed=int(seed),
                n_threads=n_threads,
                scratch=str(scratch_path),
                mps_tag=mps_tag,
                hardware=detect_hardware(),
                software=package_versions(),
            )
        else:
            result.status = "partial" if result.completed_bond_dimensions else "failed"
            result.converged = False
            result.error_message = str(exc)
            result.traceback = traceback.format_exc()
        result.wall_time_s = round(time.perf_counter() - start_time, 3)
        monitor.sample()
        result.peak_rss_bytes = monitor.peak_rss_bytes
        result.peak_scratch_bytes = monitor.peak_scratch_bytes
        result.cpu_time_s = monitor.cpu_time_s
        result.git_sha = result.git_sha or current_git_sha()
        result.mps_location = f"{scratch_path}::{mps_tag}"
        result.failure_reason = result.error_message
        result.save(checkpoint)
        raise

    finally:
        monitor.stop()
        if driver is not None:
            try:
                driver.finalize()
            except Exception:
                pass


def remove_scratch(path: str | Path) -> None:
    """Explicit cleanup helper; never called automatically by run_dmrg."""
    scratch = Path(path).expanduser().resolve()
    if scratch.exists():
        shutil.rmtree(scratch)
