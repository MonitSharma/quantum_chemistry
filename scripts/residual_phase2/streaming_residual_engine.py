"""Compact, deterministic residual accumulation for 2Fe OO-ARSCI.

The reference residual runner keeps every external determinant as a Python
object.  This module keeps persistent candidate state as packed integer keys
(``alpha | beta << norb``) and numeric arrays/dictionaries, while retaining
the reference excitation and Slater--Condon definitions.  It is intended to
be validated against the reference on small cores before full-parent use.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

try:
    import resource
except ImportError:  # pragma: no cover - Windows development host
    resource = None

import numpy as np

from chemistry.budget_sqd.determinants import Determinant
from chemistry.budget_sqd.dynamic_sci import _diagonal, connected_determinants, joint_matrix_element


def pack_determinant(det: Determinant, norb: int) -> int:
    if det.alpha < 0 or det.beta < 0 or det.alpha.bit_length() > norb or det.beta.bit_length() > norb:
        raise ValueError("determinant does not fit in the requested orbital space")
    return int(det.alpha | (det.beta << norb))


def unpack_determinant(key: int, norb: int) -> Determinant:
    mask = (1 << norb) - 1
    return Determinant(int(key & mask), int(key >> norb))


@dataclass(frozen=True)
class StreamingResidualResult:
    candidate_keys: np.ndarray
    couplings: np.ndarray
    max_hci_couplings: np.ndarray
    diagonal: np.ndarray
    en_pt2: np.ndarray
    raw_connected: int
    wall_seconds: float
    cpu_seconds: float
    peak_rss_kb: int


def peak_rss_kb() -> int:
    if resource is None:
        return 0
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def accumulate_residual(
    parents: list[Determinant],
    coefficients: np.ndarray,
    energy: float,
    norb: int,
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
) -> StreamingResidualResult:
    """Accumulate ``g_a`` with compact keys and deterministic final ordering."""
    if len(parents) != len(coefficients):
        raise ValueError("parent/coefficient length mismatch")
    parent_keys = {pack_determinant(det, norb) for det in parents}
    parent_index = {pack_determinant(det, norb): i for i, det in enumerate(parents)}
    g: dict[int, float] = {}
    hci: dict[int, float] = {}
    raw = 0
    started_wall = time.perf_counter()
    started_cpu = time.process_time()
    for parent in parents:
        ci = float(coefficients[parent_index[pack_determinant(parent, norb)]])
        for target in connected_determinants(parent, norb):
            raw += 1
            key = pack_determinant(target, norb)
            if key in parent_keys:
                continue
            weighted = joint_matrix_element(parent, target, norb, h1e, eri, ecore) * ci
            g[key] = g.get(key, 0.0) + weighted
            magnitude = abs(weighted)
            if magnitude > hci.get(key, 0.0):
                hci[key] = magnitude
    keys = np.asarray(sorted(g), dtype=object)
    couplings = np.asarray([g[int(key)] for key in keys], dtype=np.float64)
    hci_values = np.asarray([hci[int(key)] for key in keys], dtype=np.float64)
    diagonal = np.asarray([
        _diagonal(unpack_determinant(int(key), norb), norb, h1e, eri, ecore)
        for key in keys
    ], dtype=np.float64)
    denominator = np.maximum(np.abs(float(energy) - diagonal), 1e-8)
    en = couplings * couplings / denominator
    return StreamingResidualResult(
        candidate_keys=keys,
        couplings=couplings,
        max_hci_couplings=hci_values,
        diagonal=diagonal,
        en_pt2=en,
        raw_connected=raw,
        wall_seconds=time.perf_counter() - started_wall,
        cpu_seconds=time.process_time() - started_cpu,
        peak_rss_kb=peak_rss_kb(),
    )


def deterministic_order(result: StreamingResidualResult, method: str) -> np.ndarray:
    """Return candidate indices using the reference tie-break semantics."""
    if method == "multireference_en_pt2":
        score = result.en_pt2
    elif method == "hci_like":
        score = result.max_hci_couplings
    else:
        raise ValueError(f"unsupported deterministic method: {method}")
    return np.asarray(sorted(range(len(score)), key=lambda i: (-float(score[i]), int(result.candidate_keys[i]))), dtype=np.int64)
