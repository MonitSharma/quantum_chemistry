"""Common sample-stream schema and deterministic analysis helpers."""
from __future__ import annotations
from collections import Counter
import hashlib, json
import numpy as np
from .determinants import Determinant, get_hf_determinant, hash_determinant_set

def make_sample_stream(samples, *, system_hash, circuit_hash, backend, backend_type,
                       compiler_version, seed=None, bit_order="beta_msb_then_alpha_msb",
                       ideal_noisy_hardware="ideal", parent_job_id=None, timestamp=None):
    arr=np.asarray(samples, dtype=bool)
    if arr.ndim != 2 or arr.shape[1] != 40: raise ValueError("samples must have shape (shots, 40)")
    raw=arr.astype(np.uint8).tobytes()
    return {"schema_version":1,"system_hash":system_hash,"circuit_hash":circuit_hash,"backend":backend,
      "backend_type":backend_type,"compiler_version":compiler_version,"sample_count":int(arr.shape[0]),
      "seed":seed,"bit_order":bit_order,"timestamp":timestamp,"raw_data_hash":hashlib.sha256(raw).hexdigest(),
      "parent_job_identifier":parent_job_id,"ideal_noisy_hardware":ideal_noisy_hardware,
      "samples":arr.astype(np.uint8).tolist()}

def validate_sample_stream(stream):
    required={"schema_version","system_hash","circuit_hash","backend","backend_type","compiler_version","sample_count","bit_order","raw_data_hash","ideal_noisy_hardware","samples"}
    missing=required-set(stream)
    if missing: raise ValueError(f"sample stream missing fields: {sorted(missing)}")
    arr=np.asarray(stream["samples"],dtype=np.uint8)
    if arr.ndim != 2 or arr.shape[1] != 40 or int(stream["sample_count"]) != arr.shape[0]: raise ValueError("sample stream count/shape mismatch")
    digest=hashlib.sha256(arr.astype(bool).astype(np.uint8).tobytes()).hexdigest()
    if digest != stream["raw_data_hash"]: raise ValueError("sample stream raw-data hash mismatch")
    return True

def analyze_samples(stream, nelec=(15,15), classical_sets=None, *, energy_context=None,
                    hqc=None):
    """Analyze one stream without mixing raw, postselected, or recovered data.

    ``energy_context`` is optional because sample ingestion must remain usable
    without a Hamiltonian.  When supplied it must contain ``anchor``, ``h1e``,
    ``eri``, ``ecore``, and ``nelec``; the exact-joint solver then reports the
    marginal gain of the novel valid support over that anchor.  No padding is
    performed.
    """
    validate_sample_stream(stream)
    arr=np.asarray(stream["samples"], dtype=bool)
    dets=[Determinant.from_sqd_convention(row) for row in arr]
    valid=[d for d in dets if d.is_valid(*nelec)]
    unique=set(valid); counts=Counter(valid)
    hf = get_hf_determinant(*nelec)
    rank_counts = Counter(d.excitation_rank(hf) for d in valid)
    entropy=0.0
    if valid:
        p=np.asarray(list(counts.values()),float)/len(valid); entropy=float(-(p*np.log2(p)).sum())
    classical_sets = classical_sets or {}
    overlap = {}
    novelty = {}
    for name, values in classical_sets.items():
        baseline = set(values)
        intersection = len(unique & baseline)
        union = len(unique | baseline)
        overlap[name] = {"intersection": intersection,
                         "jaccard": intersection / union if union else 1.0,
                         "sample_support_fraction": intersection / len(unique) if unique else 0.0}
        novelty[name] = len(unique - baseline)
    support_growth = []
    running = set()
    for shot, determinant in enumerate(dets, start=1):
        if determinant.is_valid(*nelec):
            running.add(determinant)
        support_growth.append({"shots": shot, "unique_valid": len(running)})
    marginal_gain = None
    gain_per_shot = None
    gain_per_hqc = None
    if energy_context is not None:
        required = {"anchor", "h1e", "eri", "ecore", "nelec"}
        missing = required - set(energy_context)
        if missing:
            raise ValueError(f"energy_context missing fields: {sorted(missing)}")
        from .fixed_subspace_solver import solve_exact_joint_subspace
        anchor = list(energy_context["anchor"])
        solver_nelec = tuple(energy_context["nelec"])
        if tuple(nelec) != solver_nelec:
            raise ValueError("sample nelec and energy_context nelec differ")
        base = solve_exact_joint_subspace(anchor, energy_context["h1e"], energy_context["eri"],
                                          energy_context["ecore"], solver_nelec)
        additions = [d for d in valid if d not in set(anchor)]
        final_basis = anchor + list(dict.fromkeys(additions))
        final = solve_exact_joint_subspace(final_basis, energy_context["h1e"], energy_context["eri"],
                                           energy_context["ecore"], solver_nelec)
        marginal_gain = float(base.variational_energy - final.variational_energy)
        gain_per_shot = marginal_gain / len(dets) if dets else 0.0
        if hqc is not None:
            if float(hqc) <= 0.0:
                raise ValueError("hqc must be positive when supplied")
            gain_per_hqc = marginal_gain / float(hqc)
    return {"sample_count":len(dets),"particle_valid_rate":len(valid)/len(dets) if dets else 0.0,
      "spin_sector_valid_rate":len(valid)/len(dets) if dets else 0.0,
      "target_spin_sector":{"N_alpha":nelec[0],"N_beta":nelec[1]},
      "unique_valid_joint_determinants":len(unique),"duplicate_rate":1-len(unique)/len(valid) if valid else 0.0,
      "empirical_entropy_bits":entropy,"valid_determinant_hash":hash_determinant_set(unique),
      "excitation_rank_distribution":{str(rank):count for rank,count in sorted(rank_counts.items())},
      "support_growth":support_growth,"overlap_vs_classical":overlap,
      "novelty_vs_classical":novelty,"marginal_energy_gain":marginal_gain,
      "gain_per_shot":gain_per_shot,"gain_per_hqc":gain_per_hqc}
