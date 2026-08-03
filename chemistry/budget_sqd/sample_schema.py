"""Common sample-stream schema and deterministic analysis helpers."""
from __future__ import annotations
from collections import Counter
import hashlib, json
import numpy as np
from .determinants import Determinant, hash_determinant_set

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

def analyze_samples(stream, nelec=(15,15), classical_sets=None):
    validate_sample_stream(stream)
    arr=np.asarray(stream["samples"], dtype=bool)
    dets=[Determinant.from_sqd_convention(row) for row in arr]
    valid=[d for d in dets if d.is_valid(*nelec)]
    unique=set(valid); counts=Counter(valid)
    entropy=0.0
    if valid:
        p=np.asarray(list(counts.values()),float)/len(valid); entropy=float(-(p*np.log2(p)).sum())
    return {"sample_count":len(dets),"particle_valid_rate":len(valid)/len(dets) if dets else 0.0,
      "unique_valid_joint_determinants":len(unique),"duplicate_rate":1-len(unique)/len(valid) if valid else 0.0,
      "empirical_entropy_bits":entropy,"valid_determinant_hash":hash_determinant_set(unique),
      "novelty_vs_classical":{name:len(unique-set(ds)) for name,ds in (classical_sets or {}).items()}}
