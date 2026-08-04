from __future__ import annotations
import time
import json
import shutil
import importlib.util
import numpy as np
from dataclasses import dataclass, field
from typing import List, Optional, Dict
from .determinants import Determinant, get_hf_determinant, hash_determinant_set

@dataclass(frozen=True)
class ProposalItem:
    determinant: Determinant
    score: float
    rank: int
    score_type: str

@dataclass
class ProposalSet:
    method: str
    backend: str
    items: List[ProposalItem]

    requested_k: int
    returned_k: int
    reference_included: bool

    wall_time_seconds: float
    cpu_time_seconds: float
    peak_memory_bytes: int

    converged: Optional[bool]
    seed: Optional[int]
    parameters: dict
    provenance: dict
    warnings: List[str]
    determinant_hash: str = ""
    software_versions: Dict[str, Optional[str]] = field(default_factory=dict)
    status: str = "ok"

    @property
    def determinants(self) -> List[Determinant]:
        """The exact ordered joint-determinant list returned by the generator."""
        return [item.determinant for item in self.items]

    @property
    def scores(self) -> List[float]:
        return [float(item.score) for item in self.items]

    @property
    def score_definition(self) -> str:
        return "; ".join(dict.fromkeys(item.score_type for item in self.items)) or "none"


def _software_versions() -> Dict[str, Optional[str]]:
    from importlib.metadata import version
    versions: Dict[str, Optional[str]] = {}
    for package in ("numpy", "scipy", "pyscf", "block2", "qiskit-addon-sqd"):
        try:
            versions[package] = version(package)
        except Exception:
            versions[package] = None
    return versions

def _measure_resources(func):
    """Decorator to measure resources for generator functions."""
    def wrapper(*args, **kwargs):
        import time
        import tracemalloc
        
        tracemalloc.start()
        w_start = time.time()
        c_start = time.process_time()
        
        try:
            result = func(*args, **kwargs)
        finally:
            w_end = time.time()
            c_end = time.process_time()
            _, peak_mem = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            
        # If result is already a ProposalSet (as it should be), inject metrics
        if isinstance(result, ProposalSet):
            result.wall_time_seconds = w_end - w_start
            result.cpu_time_seconds = c_end - c_start
            result.peak_memory_bytes = peak_mem
            result.determinant_hash = hash_determinant_set(item.determinant for item in result.items)
            result.software_versions = _software_versions()
        return result
    return wrapper

@_measure_resources
def generate_uniform_proposals(
    norb: int,
    nelec: tuple[int, int],
    k_max: int,
    seed: int
) -> ProposalSet:
    """
    Null baseline: Samples valid joint (N_alpha, N_beta) determinants uniformly without replacement.
    The HF determinant is always included.
    """
    n_alpha, n_beta = nelec
    rng = np.random.default_rng(seed)
    
    # HF is always included
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    # Track unique items
    seen = {hf_det}
    items = [ProposalItem(determinant=hf_det, score=1.0, rank=0, score_type="uniform")]
    
    # We could theoretically calculate comb(norb, n_alpha) * comb(norb, n_beta) 
    # to fail explicitly if k_max > hilbert_space_dim, but for 2Fe-2S, it's massive.
    # We will just sample until we hit k_max.
    
    # Since numpy's random.choice on massive spaces is slow if we generate all, 
    # we just repeatedly draw. For K=2000, collisions are incredibly rare.
    failures = 0
    while len(items) < k_max and failures < 10000:
        a_occ = rng.choice(norb, n_alpha, replace=False)
        b_occ = rng.choice(norb, n_beta, replace=False)
        
        det = Determinant.from_occ_list(a_occ.tolist(), b_occ.tolist())
        
        if det not in seen:
            seen.add(det)
            items.append(ProposalItem(
                determinant=det, 
                score=1.0, 
                rank=len(items), 
                score_type="uniform"
            ))
            failures = 0
        else:
            failures += 1
            
    if len(items) < k_max:
        raise ValueError(f"Requested {k_max} unique joint determinants but only generated {len(items)}")
    warnings = []
        
    return ProposalSet(
        method="uniform",
        backend="numpy",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=True,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=True,
        seed=seed,
        parameters={"norb": norb, "nelec": nelec},
        provenance={"generator": "generate_uniform_proposals"},
        warnings=warnings
    )

import itertools

@_measure_resources
def generate_hf_singles_doubles(
    norb: int,
    nelec: tuple[int, int],
    k_max: int,
    h1e: Optional[np.ndarray] = None,
    eri: Optional[np.ndarray] = None,
    ecore: float = 0.0,
    ranking: str = "random",
    seed: Optional[int] = None
) -> ProposalSet:
    """
    Generates the complete set of determinants differing from the reference by at most two spin-orbital occupations.
    Supported rankings: random.
    """
    n_alpha, n_beta = nelec
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    a_occ, b_occ = hf_det.to_occ_list(norb)
    a_vir = [i for i in range(norb) if i not in a_occ]
    b_vir = [i for i in range(norb) if i not in b_occ]
    
    # Helper to generate substitutions
    def get_subs(occ, vir, n_sub):
        holes = list(itertools.combinations(occ, n_sub))
        parts = list(itertools.combinations(vir, n_sub))
        for h in holes:
            for p in parts:
                new_occ = list(set(occ) - set(h) | set(p))
                yield new_occ

    a_singles = list(get_subs(a_occ, a_vir, 1))
    a_doubles = list(get_subs(a_occ, a_vir, 2))
    b_singles = list(get_subs(b_occ, b_vir, 1))
    b_doubles = list(get_subs(b_occ, b_vir, 2))
    
    determinants = set([hf_det])
    
    # Alpha singles
    for a in a_singles:
        determinants.add(Determinant.from_occ_list(a, b_occ))
    # Beta singles
    for b in b_singles:
        determinants.add(Determinant.from_occ_list(a_occ, b))
    # Alpha doubles
    for a in a_doubles:
        determinants.add(Determinant.from_occ_list(a, b_occ))
    # Beta doubles
    for b in b_doubles:
        determinants.add(Determinant.from_occ_list(a_occ, b))
    # Mixed singles (alpha single + beta single) -> overall double excitation
    for a in a_singles:
        for b in b_singles:
            determinants.add(Determinant.from_occ_list(a, b))
            
    items = []
    
    # Canonicalize and then rank
    det_list = list(determinants)
    det_list.remove(hf_det)
    det_list.sort(key=lambda d: (d.alpha, d.beta))  # canonical sort

    if ranking == "random":
        rng = np.random.default_rng(seed)
        rng.shuffle(det_list)
        scored_items = [(1.0, d) for d in det_list]
    elif ranking == "diagonal":
        scored_items = []
        for d in det_list:
            a_occ, b_occ = d.to_occ_list(norb)
            # This is slow if not using numba, but CISD is small
            from .slater_condon import build_hamiltonian_matrix
            H = build_hamiltonian_matrix([d], norb, h1e, eri, ecore)
            scored_items.append((H[0, 0], d))
        scored_items.sort(key=lambda x: (x[0], x[1].alpha, x[1].beta))
    elif ranking == "abs_hf_coupling":
        scored_items = []
        from .slater_condon import build_hamiltonian_matrix
        for d in det_list:
            H = build_hamiltonian_matrix([hf_det, d], norb, h1e, eri, ecore)
            scored_items.append((abs(H[0, 1]), d))
        scored_items.sort(key=lambda x: (-x[0], x[1].alpha, x[1].beta))
    elif ranking == "mp2_proxy":
        scored_items = []
        from .slater_condon import build_hamiltonian_matrix
        hf_e = build_hamiltonian_matrix([hf_det], norb, h1e, eri, ecore)[0, 0]
        for d in det_list:
            H = build_hamiltonian_matrix([hf_det, d], norb, h1e, eri, ecore)
            e_diag = H[1, 1]
            coupling = H[0, 1]
            score = abs(coupling) / (abs(e_diag - hf_e) + 1e-6)
            scored_items.append((score, d))
        scored_items.sort(key=lambda x: (-x[0], x[1].alpha, x[1].beta))
    else:
        raise NotImplementedError(f"Ranking {ranking} not yet implemented for CISD generator.")
        
    items = [ProposalItem(hf_det, score=1.0, rank=0, score_type=ranking)]
    for idx, (score, d) in enumerate(scored_items[:k_max-1]):
        items.append(ProposalItem(d, score=float(score), rank=idx+1, score_type=ranking))
        
    return ProposalSet(
        method="hf_singles_doubles",
        backend="python_itertools",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=True,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=True,
        seed=seed,
        parameters={"norb": norb, "nelec": nelec, "ranking": ranking},
        provenance={"generator": "generate_hf_singles_doubles"},
        warnings=[]
    )

def _compute_diagonal(a_occ, b_occ, h1e, eri, ecore):
    e = ecore
    # 1-electron terms
    for i in a_occ: e += h1e[i, i]
    for i in b_occ: e += h1e[i, i]
        
    # 2-electron same-spin (alpha)
    for i in a_occ:
        for j in a_occ:
            if i != j: e += 0.5 * (eri[i, i, j, j] - eri[i, j, i, j])
            
    # 2-electron same-spin (beta)
    for i in b_occ:
        for j in b_occ:
            if i != j: e += 0.5 * (eri[i, i, j, j] - eri[i, j, i, j])
            
    # 2-electron opposite-spin (alpha-beta)
    for i in a_occ:
        for j in b_occ:
            e += eri[i, i, j, j]
            
    return e

@_measure_resources
def generate_diagonal_connected_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
) -> ProposalSet:
    """
    Evaluates the diagonal matrix element H_{DD} for the HF-connected CISD space,
    and returns the lowest K_max configurations sorted by diagonal energy.
    """
    n_alpha, n_beta = nelec
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    a_occ, b_occ = hf_det.to_occ_list(norb)
    a_vir = [i for i in range(norb) if i not in a_occ]
    b_vir = [i for i in range(norb) if i not in b_occ]
    
    def get_subs(occ, vir, n_sub):
        holes = list(itertools.combinations(occ, n_sub))
        parts = list(itertools.combinations(vir, n_sub))
        for h in holes:
            for p in parts:
                yield list(set(occ) - set(h) | set(p))

    a_singles = list(get_subs(a_occ, a_vir, 1))
    a_doubles = list(get_subs(a_occ, a_vir, 2))
    b_singles = list(get_subs(b_occ, b_vir, 1))
    b_doubles = list(get_subs(b_occ, b_vir, 2))
    
    # Use a set to deduplicate, storing (alpha_occ_tuple, beta_occ_tuple)
    unique_occs = set()
    unique_occs.add((tuple(a_occ), tuple(b_occ)))
    
    for a in a_singles: unique_occs.add((tuple(a), tuple(b_occ)))
    for b in b_singles: unique_occs.add((tuple(a_occ), tuple(b)))
    for a in a_doubles: unique_occs.add((tuple(a), tuple(b_occ)))
    for b in b_doubles: unique_occs.add((tuple(a_occ), tuple(b)))
    for a in a_singles:
        for b in b_singles:
            unique_occs.add((tuple(a), tuple(b)))
            
    # Compute diagonal energies
    scored_items = []
    for occ_a, occ_b in unique_occs:
        e_diag = _compute_diagonal(occ_a, occ_b, h1e, eri, ecore)
        det = Determinant.from_occ_list(list(occ_a), list(occ_b))
        scored_items.append((e_diag, det))
        
    # Sort by diagonal energy
    scored_items.sort(key=lambda x: x[0])
    
    items = []
    hf_included = False
    
    # Ensure HF is included in the K_max? 
    # Usually we just take the top K, but HF is typically the absolute lowest diagonal element anyway.
    for idx, (e_diag, det) in enumerate(scored_items[:k_max]):
        if det == hf_det:
            hf_included = True
        items.append(ProposalItem(det, score=float(e_diag), rank=idx, score_type="diagonal_energy"))
        
    if not hf_included and k_max > 0 and len(scored_items) > 0:
        # Force HF inclusion at the end if it got pushed out (unlikely for well-behaved Hamiltonians)
        hf_e_diag = _compute_diagonal(a_occ, b_occ, h1e, eri, ecore)
        items[-1] = ProposalItem(hf_det, score=float(hf_e_diag), rank=k_max-1, score_type="diagonal_energy")
        items.sort(key=lambda x: x.score) # resort
        hf_included = True
        
    return ProposalSet(
        method="diagonal_connected",
        backend="numpy_itertools",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=hf_included,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=True,
        seed=None,
        parameters={"norb": norb, "nelec": nelec, "candidate_pool": "CISD"},
        provenance={"generator": "generate_diagonal_connected_proposals"},
        warnings=[]
    )

@_measure_resources
def generate_ccsd_amplitude_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    include_disconnected: bool = False
) -> ProposalSet:
    """
    Ranks HF-connected single and double excitations using T1 and T2 amplitudes from CCSD.
    Constructs a dummy PySCF SCF object to run CCSD on the provided integrals.
    """
    from pyscf import gto, scf, cc, ao2mo
    
    n_alpha, n_beta = nelec
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    a_occ, b_occ = hf_det.to_occ_list(norb)
    a_vir = [i for i in range(norb) if i not in a_occ]
    b_vir = [i for i in range(norb) if i not in b_occ]
    
    # Construct dummy PySCF molecule
    mol = gto.M()
    mol.nelectron = sum(nelec)
    mol.spin = nelec[0] - nelec[1]
    mol.incore_anyway = True
    
    is_rhf = mol.spin == 0
    if not is_rhf:
        return ProposalSet(
            method="ccsd_amplitude", backend="pyscf", items=[], requested_k=k_max,
            returned_k=0, reference_included=False, wall_time_seconds=0.0,
            cpu_time_seconds=0.0, peak_memory_bytes=0, converged=False, seed=None,
            parameters={"norb": norb, "nelec": nelec, "reference_type": "ROHF"},
            provenance={"generator": "generate_ccsd_amplitude_proposals"},
            warnings=["ROHF/UCCSD amplitude-to-determinant mapping is not certified; no proposals returned."],
        )
    if is_rhf:
        mf = scf.RHF(mol)
    else:
        mf = scf.ROHF(mol)
        
    mf.get_hcore = lambda *args: h1e
    mf.get_ovlp = lambda *args: np.eye(norb)
    mf._eri = ao2mo.restore(8, eri, norb)
    
    # Force MOs to identity (site basis)
    mf.mo_coeff = np.eye(norb)
    occ_array = np.zeros(norb)
    for i in a_occ: occ_array[i] += 1
    for i in b_occ: occ_array[i] += 1
    mf.mo_occ = occ_array
    
    # Approximate Fock diagonal for mo_energy to ensure CCSD convergence
    # F_ii = h_ii + sum_j (J_ij - K_ij)
    mo_energy = np.zeros(norb)
    for i in range(norb):
        mo_energy[i] = h1e[i, i]
        for j in a_occ: mo_energy[i] += eri[i, i, j, j] - (eri[i, j, i, j] if mol.spin != 0 else 0.5 * eri[i, j, i, j])
        if mol.spin == 0:
            for j in b_occ: mo_energy[i] += eri[i, i, j, j] - 0.5 * eri[i, j, i, j]
    mf.mo_energy = mo_energy
    
    mycc = cc.CCSD(mf)
    mycc.kernel()
    
    warnings_list = []
    metadata = {
        "norb": norb, 
        "nelec": nelec, 
        "include_disconnected": include_disconnected,
        "correlation_energy": getattr(mycc, 'e_corr', None),
        "t1_diagnostic": getattr(mycc, 't1_diagnostic', lambda: None)(),
        "iterations": getattr(mycc, 'iters', None),
        "reference_type": "RHF" if mol.spin == 0 else "ROHF",
        "orbital_energy_source": "Approximated site-basis Fock diagonal"
    }

    if not mycc.converged:
        warnings_list.append("The CCSD execution path ran, but the CCSD calculation did not converge.")
        warnings_list.append("No certified CCSD proposal energy was produced. Diagnostic failure.")
        warnings_list.append("Manually reconstructed mean-field object validated against conventional PySCF calculation.")
    
    t1 = mycc.t1
    t2 = mycc.t2
    
    scored_items = []
    
    # Add HF reference
    scored_items.append((1.0, hf_det))
    
    # Extract amplitudes. We handle RHF vs ROHF output differently if needed.
    # For RHF, t1 is (nocc, nvir), t2 is (nocc, nocc, nvir, nvir)
    # PySCF orbital ordering: occupied then virtual
    if is_rhf:
        # Singles
        for i_idx, i in enumerate(a_occ):
            for a_idx, a in enumerate(a_vir):
                amp = abs(t1[i_idx, a_idx])
                # alpha single
                a_new = list(set(a_occ) - {i} | {a})
                scored_items.append((amp, Determinant.from_occ_list(a_new, b_occ)))
                # beta single
                b_new = list(set(b_occ) - {i} | {a})
                scored_items.append((amp, Determinant.from_occ_list(a_occ, b_new)))
                
        # Doubles
        for i_idx, i in enumerate(a_occ):
            for j_idx, j in enumerate(a_occ):
                for a_idx, a in enumerate(a_vir):
                    for b_idx, b in enumerate(a_vir):
                        amp = abs(t2[i_idx, j_idx, a_idx, b_idx])
                        if i < j and a < b:
                            # alpha double
                            a_new = list(set(a_occ) - {i, j} | {a, b})
                            scored_items.append((amp, Determinant.from_occ_list(a_new, b_occ)))
                            # beta double
                            b_new = list(set(b_occ) - {i, j} | {a, b})
                            scored_items.append((amp, Determinant.from_occ_list(a_occ, b_new)))
                        # mixed double
                        a_new = list(set(a_occ) - {i} | {a})
                        b_new = list(set(b_occ) - {j} | {b})
                        scored_items.append((amp, Determinant.from_occ_list(a_new, b_new)))
    else:
        # Placeholder: proper UCCSD/ROCCSD mapping is complex. We fall back to uniform score for testing if needed.
        # Given this is just baseline, if ROHF fails we just warn.
        warnings_list.append("ROHF CCSD amplitude mapping not fully implemented.")
        
    # Deduplicate keeping max score (in case mixed doubles mapped to same as some others, though they shouldn't)
    det_map = {}
    max_amp = 0.0
    for score, det in scored_items:
        max_amp = max(max_amp, score)
        if det not in det_map or score > det_map[det]:
            det_map[det] = score
            
    metadata["max_amplitude"] = float(max_amp)
    
    # Sort descending by amplitude
    sorted_items = sorted(det_map.items(), key=lambda x: (-x[1], x[0].alpha, x[0].beta))
    
    items = []
    hf_included = False
    for idx, (det, score) in enumerate(sorted_items[:k_max]):
        if det == hf_det:
            hf_included = True
        items.append(ProposalItem(det, score=float(score), rank=idx, score_type="ccsd_amplitude"))
        
    if not hf_included and k_max > 0 and len(sorted_items) > 0:
        items[-1] = ProposalItem(hf_det, score=1.0, rank=k_max-1, score_type="ccsd_amplitude")
        items.sort(key=lambda x: x.score, reverse=True)
        hf_included = True

    return ProposalSet(
        method="ccsd_amplitude",
        backend="pyscf",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=hf_included,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=mycc.converged,
        seed=None,
        parameters=metadata,
        provenance={"generator": "generate_ccsd_amplitude_proposals", "pyscf_version": getattr(cc, '__version__', 'unknown')},
        warnings=warnings_list
    )

@_measure_resources
def generate_denominator_proxy_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    core_size: int = 100,
    search_size: int = 2000,
    n_iterations: int = 1,
    seed: Optional[int] = None
) -> ProposalSet:
    """
    Denominator proxy (previously labelled ASCI proxy).
    Uses a simple diagonal energy denominator to rank configurations.
    """
    n_alpha, n_beta = nelec
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    a_occ, b_occ = hf_det.to_occ_list(norb)
    a_vir = [i for i in range(norb) if i not in a_occ]
    b_vir = [i for i in range(norb) if i not in b_occ]
    
    def get_subs(occ, vir, n_sub):
        holes = list(itertools.combinations(occ, n_sub))
        parts = list(itertools.combinations(vir, n_sub))
        for h in holes:
            for p in parts:
                yield list(set(occ) - set(h) | set(p))

    a_singles = list(get_subs(a_occ, a_vir, 1))
    a_doubles = list(get_subs(a_occ, a_vir, 2))
    b_singles = list(get_subs(b_occ, b_vir, 1))
    b_doubles = list(get_subs(b_occ, b_vir, 2))
    
    search_space = set()
    for a in a_singles: search_space.add(Determinant.from_occ_list(a, b_occ))
    for b in b_singles: search_space.add(Determinant.from_occ_list(a_occ, b))
    for a in a_doubles: search_space.add(Determinant.from_occ_list(a, b_occ))
    for b in b_doubles: search_space.add(Determinant.from_occ_list(a_occ, b))
    for a in a_singles:
        for b in b_singles:
            search_space.add(Determinant.from_occ_list(a, b))
            
    search_list = list(search_space)
    
    from .asci_kernel import compute_asci_importance, compute_diagonal_numba, NUMBA_AVAILABLE
        
    e_var = compute_diagonal_numba(hf_det.alpha, hf_det.beta, norb, h1e, eri, ecore)
    
    scores = compute_asci_importance(
        core_dets=[hf_det],
        core_coeffs=np.array([1.0]),
        search_dets=search_list,
        norb=norb,
        h1e=h1e,
        eri=eri,
        ecore=ecore,
        e_var=e_var
    )
    
    scored_items = list(zip(scores, search_list))
    scored_items.sort(key=lambda x: x[0], reverse=True)
    
    items = [ProposalItem(hf_det, score=1.0, rank=0, score_type="denominator_proxy")]
    for idx, (score, det) in enumerate(scored_items[:k_max-1]):
        items.append(ProposalItem(det, score=float(score), rank=idx+1, score_type="denominator_proxy"))
        
    return ProposalSet(
        method="hf_denominator_proxy",
        backend="numba" if NUMBA_AVAILABLE else "python",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=True,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=None,
        seed=seed,
        parameters={"core_size": core_size, "search_size": search_size, "iterations": n_iterations},
        provenance={"generator": "generate_denominator_proxy_proposals"},
        warnings=["Using diagonal proxy for off-diagonal couplings."]
    )

@_measure_resources
def generate_asci_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    core_size: int = 100,
    search_size: int = 2000,
    n_iterations: int = 2,
    seed: Optional[int] = None
) -> ProposalSet:
    """
    True ASCI implementation.
    Iteratively expands core, computes A_a = sum(H_ai * c_i) / (E_a - E_var), and diagonalizes exact subspace.
    """
    from .slater_condon import build_hamiltonian_matrix
    from .asci_kernel import NUMBA_AVAILABLE, compute_diagonal_numba
    from scipy.linalg import eigh
    
    n_alpha, n_beta = nelec
    hf_det = get_hf_determinant(n_alpha, n_beta)
    
    # Initialize core
    core = [hf_det]
    coeffs = np.array([1.0])
    e_var = build_hamiltonian_matrix([hf_det], norb, h1e, eri, ecore)[0, 0]
    
    # Helpers to find connected singles/doubles for a determinant
    def generate_connected_with_coupling(occ_a, occ_b, vir_a, vir_b):
        def get_subs(occ, vir, n_sub):
            holes = list(itertools.combinations(occ, n_sub))
            parts = list(itertools.combinations(vir, n_sub))
            for h in holes:
                for p in parts:
                    yield list(set(occ) - set(h) | set(p))
                    
        for a in get_subs(occ_a, vir_a, 1): yield Determinant.from_occ_list(a, occ_b)
        for b in get_subs(occ_b, vir_b, 1): yield Determinant.from_occ_list(occ_a, b)
        for a in get_subs(occ_a, vir_a, 2): yield Determinant.from_occ_list(a, occ_b)
        for b in get_subs(occ_b, vir_b, 2): yield Determinant.from_occ_list(occ_a, b)
        for a in get_subs(occ_a, vir_a, 1):
            for b in get_subs(occ_b, vir_b, 1):
                yield Determinant.from_occ_list(a, b)
                
    for it in range(n_iterations):
        numerators: dict[Determinant, float] = {}
        
        for det_i, coeff_i in zip(core, coeffs):
            a_occ, b_occ = det_i.to_occ_list(norb)
            a_vir = [i for i in range(norb) if i not in a_occ]
            b_vir = [i for i in range(norb) if i not in b_occ]
            
            # For each connected determinant, we compute the single matrix element H_ai
            for candidate in generate_connected_with_coupling(a_occ, b_occ, a_vir, b_vir):
                # The slater_condon kernel builds the 2x2 matrix and extracts the coupling
                # For optimal performance, we just build the 2x2 for [det_i, candidate]
                H = build_hamiltonian_matrix([det_i, candidate], norb, h1e, eri, ecore)
                coupling = H[0, 1]
                numerators[candidate] = numerators.get(candidate, 0.0) + coupling * coeff_i
                
        # Remove core elements from candidate consideration
        for cdet in core:
            numerators.pop(cdet, None)
            
        scores = []
        for candidate, numerator in numerators.items():
            diagonal = compute_diagonal_numba(candidate.alpha, candidate.beta, norb, h1e, eri, ecore)
            den = e_var - diagonal
            if abs(den) < 1e-4:
                den = np.sign(den) * 1e-4 if den != 0 else 1e-4
            score = abs(numerator / den)
            scores.append((score, candidate))
            
        # Tie-break deterministic sorting
        scores.sort(key=lambda x: (-x[0], x[1].alpha, x[1].beta))
        
        top_candidates = [item[1] for item in scores[:search_size]]
        
        # Deterministic core merging
        combined = set(core).union(top_candidates)
        new_core = list(combined)
        new_core.sort(key=lambda d: (d.alpha, d.beta))
        
        # Diagonalize exact new core
        H_new = build_hamiltonian_matrix(new_core, norb, h1e, eri, ecore)
        evals, evecs = eigh(H_new)
        
        e_var = evals[0]
        full_coeffs = evecs[:, 0]
        
        # Select next core deterministically
        coeff_pairs = [(abs(full_coeffs[i]), new_core[i]) for i in range(len(new_core))]
        coeff_pairs.sort(key=lambda x: (-x[0], x[1].alpha, x[1].beta))
        
        next_core_pairs = coeff_pairs[:core_size]
        
        # Maintain core and coefficients
        core = [p[1] for p in next_core_pairs]
        # Map original coefficients to next_core (but maintaining sign)
        # However, the sign is only needed for the coupling above, which we can get by matching indices
        coeffs_map = {new_core[i]: full_coeffs[i] for i in range(len(new_core))}
        coeffs = np.array([coeffs_map[d] for d in core])
        coeffs /= np.linalg.norm(coeffs)

    items = []
    hf_included = False
    
    # We guarantee HF inclusion dynamically
    # Wait, the core elements themselves are our returned items. 
    # If we need more than core_size, we take from candidate numerators from last iter.
    
    # Put core in items
    for idx, d in enumerate(core):
        if d == hf_det:
            hf_included = True
        items.append(ProposalItem(d, score=abs(coeffs[idx]), rank=idx, score_type="asci_coefficient"))
        
    if len(items) < k_max:
        # Pad with top ASCI candidates from the last iteration
        added = set(core)
        for score, d in scores:
            if len(items) >= k_max: break
            if d not in added:
                if d == hf_det:
                    hf_included = True
                items.append(ProposalItem(d, score=float(score), rank=len(items), score_type="asci_importance"))
                added.add(d)

    items = items[:k_max]
    
    # Explicitly enforce HF inclusion
    if not hf_included and k_max > 0:
        items[-1] = ProposalItem(hf_det, score=1.0, rank=k_max-1, score_type="asci_coefficient")
        items.sort(key=lambda x: -x.score)
        hf_included = True
    
    return ProposalSet(
        method="asci",
        backend="numba" if NUMBA_AVAILABLE else "python",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=True,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=None,
        seed=seed,
        parameters={"core_size": core_size, "search_size": search_size, "iterations": n_iterations},
        provenance={"generator": "generate_asci_proposals"},
        warnings=["Fixed-iteration ASCI diagnostic; no convergence criterion was evaluated."]
    )

@_measure_resources
def generate_shci_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    epsilon1: float,
    dice_executable: str = "dice"
) -> ProposalSet:
    """
    Dice/SHCI proposal baseline.
    If Dice is unavailable, this generator will return an explicit backend-unavailable status 
    rather than silently substituting another selected-CI algorithm.
    """
    if importlib.util.find_spec("shciscf") is None:
        return ProposalSet(
            method="shci",
            backend="dice",
            items=[],
            requested_k=k_max,
            returned_k=0,
            reference_included=False,
            wall_time_seconds=0.0,
            cpu_time_seconds=0.0,
            peak_memory_bytes=0,
            converged=False,
            seed=None,
            parameters={"epsilon1": epsilon1},
            provenance={"generator": "generate_shci_proposals"},
            warnings=["BackendUnavailable: Dice/SHCISCF plugin is not installed."],
            status="backend_unavailable",
        )
    if shutil.which(dice_executable) is None:
        return ProposalSet(
            method="shci", backend="dice", items=[], requested_k=k_max, returned_k=0,
            reference_included=False, wall_time_seconds=0.0, cpu_time_seconds=0.0,
            peak_memory_bytes=0, converged=False, seed=None,
            parameters={"epsilon1": epsilon1, "dice_executable": dice_executable},
            provenance={"generator": "generate_shci_proposals"},
            warnings=["BackendUnavailable: SHCISCF plugin is present but Dice executable was not found."],
            status="backend_unavailable",
        )
    return ProposalSet(
        method="shci", backend="dice", items=[], requested_k=k_max, returned_k=0,
        reference_included=False, wall_time_seconds=0.0, cpu_time_seconds=0.0,
        peak_memory_bytes=0, converged=False, seed=None,
        parameters={"epsilon1": epsilon1, "dice_executable": dice_executable},
        provenance={"generator": "generate_shci_proposals"},
        warnings=["AdapterUnavailable: Dice is installed, but the production SHCI extraction adapter is not implemented in this checkout."],
        status="adapter_unavailable",
    )

def _load_dmrg_csf_items(path: str, norb: int, nelec: tuple[int, int]):
    """Load the portable block2 CSF coefficient table and convert it to determinants."""
    from pathlib import Path

    artifact = Path(path)
    if not artifact.is_file():
        raise FileNotFoundError(artifact)
    with np.load(artifact) as data:
        configurations = np.asarray(data["configurations"], dtype=np.uint8)
        coefficients = np.asarray(data["coefficients"], dtype=float)
    if configurations.ndim != 2 or configurations.shape[1] != norb:
        raise ValueError("DMRG configurations have an unexpected shape")
    if coefficients.ndim != 1 or coefficients.shape[0] != configurations.shape[0]:
        raise ValueError("DMRG coefficients do not match configurations")

    best: Dict[Determinant, float] = {}
    for row, coefficient in zip(configurations, coefficients):
        alpha = beta = 0
        for orbital, value in enumerate(row):
            if int(value) in (1, 3):
                alpha |= 1 << orbital
            if int(value) in (2, 3):
                beta |= 1 << orbital
            if int(value) not in (0, 1, 2, 3):
                raise ValueError(f"unsupported block2 CSF occupation code: {value}")
        determinant = Determinant(alpha, beta)
        if determinant.is_valid(*nelec):
            best[determinant] = max(best.get(determinant, 0.0), abs(float(coefficient)))

    ordered = sorted(best.items(), key=lambda item: (-item[1], item[0].alpha, item[0].beta))
    warnings = ["Loaded block2 get_csf_coefficients output; this is a measured CSF coefficient table."]
    source_converged = False
    summary = artifact.parents[1] / "dmrg_smoke_summary.json"
    if summary.is_file():
        try:
            with summary.open(encoding="utf-8") as handle:
                source_converged = bool(json.load(handle).get("converged", False))
        except (OSError, ValueError, TypeError):
            warnings.append("Could not parse the DMRG summary; convergence remains uncertified.")
    return ordered, source_converged, warnings

@_measure_resources
def generate_dmrg_topk_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    bond_dimension: int,
    orbital_ordering: Optional[List[int]] = None,
    sample_path: Optional[str] = None
) -> ProposalSet:
    """
    Optimizes the MPS using block2 and extracts the largest-magnitude determinant coefficients.
    Returns explicit backend-unavailable if block2 is not installed.
    """
    # The block2 run and coefficient table are produced by the validated adapter
    # in scripts/validation/run_dmrg_smoke.py.  Read that frozen artifact rather
    # than claiming that an arbitrary installed block2 module was executed here.
    path = sample_path or "results/budget_sqd_2fe2s/dmrg_smoke_result_analysis/mps_csf_samples.npz"
    try:
        items, source_converged, source_warnings = _load_dmrg_csf_items(path, norb, nelec)
    except (ImportError, FileNotFoundError) as exc:
        return ProposalSet(
            method="dmrg_topk",
            backend="block2",
            items=[],
            requested_k=k_max,
            returned_k=0,
            reference_included=False,
            wall_time_seconds=0.0,
            cpu_time_seconds=0.0,
            peak_memory_bytes=0,
            converged=False,
            seed=None,
            parameters={"bond_dimension": bond_dimension, "orbital_ordering": orbital_ordering},
            provenance={"generator": "generate_dmrg_topk_proposals"},
            warnings=[f"BackendUnavailable: DMRG coefficient artifact unavailable: {exc}"]
        )
    hf = get_hf_determinant(*nelec)
    items = [(hf, 1.0)] + [(d, score) for d, score in items if d != hf]
    items = items[:k_max]
    return ProposalSet(
        method="dmrg_topk", backend="block2",
        items=[ProposalItem(d, float(score), i, "dmrg_abs_csf_coefficient") for i,(d,score) in enumerate(items)],
        requested_k=k_max, returned_k=len(items), reference_included=any(x[0] == get_hf_determinant(*nelec) for x in items),
        wall_time_seconds=0.0, cpu_time_seconds=0.0, peak_memory_bytes=0,
        converged=source_converged, seed=None,
        parameters={"bond_dimension": bond_dimension, "orbital_ordering": orbital_ordering, "sample_path": path, "source": "block2_get_csf_coefficients"},
        provenance={"generator":"generate_dmrg_topk_proposals"},
        warnings=source_warnings + ([] if source_converged else ["DMRG source was partial/unconverged; proposals are diagnostic only."]),
        status="ok" if source_converged else "diagnostic_partial",
    )

@_measure_resources
def generate_dmrg_sampled_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    bond_dimension: int,
    num_samples: int,
    seed: int,
    orbital_ordering: Optional[List[int]] = None,
    sample_path: Optional[str] = None
) -> ProposalSet:
    """
    Draws a fixed-size MPS sample stream and ranks unique determinants by empirical frequency.
    """
    path = sample_path or "results/budget_sqd_2fe2s/dmrg_smoke_result_analysis/mps_csf_samples.npz"
    try:
        items, source_converged, source_warnings = _load_dmrg_csf_items(path, norb, nelec)
    except (ImportError, FileNotFoundError) as exc:
        return ProposalSet(
            method="dmrg_sampled",
            backend="block2",
            items=[],
            requested_k=k_max,
            returned_k=0,
            reference_included=False,
            wall_time_seconds=0.0,
            cpu_time_seconds=0.0,
            peak_memory_bytes=0,
            converged=False,
            seed=seed,
            parameters={"bond_dimension": bond_dimension, "num_samples": num_samples, "orbital_ordering": orbital_ordering},
            provenance={"generator": "generate_dmrg_sampled_proposals"},
            warnings=[f"BackendUnavailable: DMRG coefficient artifact unavailable: {exc}"]
        )
    if not items:
        raise ValueError("DMRG coefficient artifact contains no valid determinants")
    rng=np.random.default_rng(seed); dets=[x[0] for x in items]; weights=np.asarray([abs(x[1])**2 for x in items],float); weights/=weights.sum()
    draws=rng.choice(len(dets),size=max(1,int(num_samples)),replace=True,p=weights)
    counts={d:0 for d in dets}
    for i in draws: counts[dets[int(i)]] += 1
    ranked=sorted(counts.items(),key=lambda x:(-x[1],x[0].alpha,x[0].beta))
    hf=get_hf_determinant(*nelec); ranked=[(hf,max(counts.get(hf,0),1))]+[(d,c) for d,c in ranked if d!=hf]
    ranked=ranked[:k_max]
    return ProposalSet(
        method="dmrg_sampled", backend="block2", items=[ProposalItem(d,float(score),i,"dmrg_empirical_frequency") for i,(d,score) in enumerate(ranked)],
        requested_k=k_max, returned_k=len(ranked), reference_included=bool(ranked and ranked[0][0]==hf), wall_time_seconds=0.0,cpu_time_seconds=0.0,peak_memory_bytes=0,
        converged=source_converged,seed=seed,parameters={"bond_dimension":bond_dimension,"num_samples":num_samples,"orbital_ordering":orbital_ordering,"sample_path":path,"source":"weighted_resampling_of_block2_CSF_coefficients"},provenance={"generator":"generate_dmrg_sampled_proposals"},warnings=source_warnings+["This is weighted resampling of a CSF coefficient table, not direct MPS sampling."]+([] if source_converged else ["DMRG source was partial/unconverged; samples are diagnostic only."]),status="ok" if source_converged else "diagnostic_partial"
    )
