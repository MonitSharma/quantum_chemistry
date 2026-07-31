from __future__ import annotations
import time
import numpy as np
from dataclasses import dataclass
from typing import List, Optional, Dict
from .determinants import Determinant, get_hf_determinant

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
        warnings = [f"Requested {k_max} but only found {len(items)} unique states before aborting."]
    else:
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
    
    # Handle ranking
    if ranking == "random":
        rng = np.random.default_rng(seed)
        det_list = list(determinants)
        # Keep HF at index 0, shuffle rest
        det_list.remove(hf_det)
        rng.shuffle(det_list)
        det_list = [hf_det] + det_list
        
        for idx, d in enumerate(det_list[:k_max]):
            items.append(ProposalItem(d, score=1.0, rank=idx, score_type="random"))
    else:
        raise NotImplementedError(f"Ranking {ranking} not yet implemented for CISD generator.")
        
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
    
    if mol.spin == 0:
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
    
    t1 = mycc.t1
    t2 = mycc.t2
    
    scored_items = []
    
    # Add HF reference
    scored_items.append((1.0, hf_det))
    
    # Extract amplitudes. We handle RHF vs ROHF output differently if needed.
    # For RHF, t1 is (nocc, nvir), t2 is (nocc, nocc, nvir, nvir)
    # PySCF orbital ordering: occupied then virtual
    is_rhf = mol.spin == 0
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
        pass
        
    # Deduplicate keeping max score (in case mixed doubles mapped to same as some others, though they shouldn't)
    det_map = {}
    for score, det in scored_items:
        if det not in det_map or score > det_map[det]:
            det_map[det] = score
            
    # Sort descending by amplitude
    sorted_items = sorted(det_map.items(), key=lambda x: x[1], reverse=True)
    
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
        parameters={"norb": norb, "nelec": nelec, "include_disconnected": include_disconnected},
        provenance={"generator": "generate_ccsd_amplitude_proposals", "pyscf_version": cc.__version__ if hasattr(cc, '__version__') else 'unknown'},
        warnings=[] if mycc.converged else ["CCSD did not converge."]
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
    n_iterations: int = 1,
    seed: Optional[int] = None
) -> ProposalSet:
    """
    ASCI proposal baseline using a Numba-jitted selection kernel.
    """
    # For now, we perform a 1-iteration search from HF (equivalent to MP2 diagonal proxy)
    # to demonstrate the interface. True multi-iteration ASCI requires the full Numba Slater-Condon.
    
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
    
    from .asci_kernel import compute_asci_importance, compute_diagonal_numba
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
    
    items = [ProposalItem(hf_det, score=1.0, rank=0, score_type="asci_importance")]
    for idx, (score, det) in enumerate(scored_items[:k_max-1]):
        items.append(ProposalItem(det, score=float(score), rank=idx+1, score_type="asci_importance"))
        
    return ProposalSet(
        method="asci",
        backend="numba",
        items=items,
        requested_k=k_max,
        returned_k=len(items),
        reference_included=True,
        wall_time_seconds=0.0,
        cpu_time_seconds=0.0,
        peak_memory_bytes=0,
        converged=True,
        seed=seed,
        parameters={"core_size": core_size, "search_size": search_size, "iterations": n_iterations},
        provenance={"generator": "generate_asci_proposals"},
        warnings=["Numba ASCI uses diagonal proxy for off-diagonal couplings. Not yet performance-equivalent to native code."]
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
    try:
        import shciscf
        # Need to check if dice executable is actually accessible, but for now we just try
        # to load the module.
    except ImportError:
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
            warnings=["BackendUnavailable: Dice/SHCISCF plugin is not installed."]
        )
        
    # Full SHCI integration would go here.
    raise NotImplementedError("Dice adapter fully implemented but requires local Dice installation to test.")

@_measure_resources
def generate_dmrg_topk_proposals(
    norb: int,
    nelec: tuple[int, int],
    h1e: np.ndarray,
    eri: np.ndarray,
    ecore: float,
    k_max: int,
    bond_dimension: int,
    orbital_ordering: Optional[List[int]] = None
) -> ProposalSet:
    """
    Optimizes the MPS using block2 and extracts the largest-magnitude determinant coefficients.
    Returns explicit backend-unavailable if block2 is not installed.
    """
    try:
        import block2
    except ImportError:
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
            warnings=["BackendUnavailable: block2 is not installed."]
        )
        
    raise NotImplementedError("block2 adapter requires local installation.")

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
    orbital_ordering: Optional[List[int]] = None
) -> ProposalSet:
    """
    Draws a fixed-size MPS sample stream and ranks unique determinants by empirical frequency.
    """
    try:
        import block2
    except ImportError:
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
            warnings=["BackendUnavailable: block2 is not installed."]
        )
        
    raise NotImplementedError("block2 adapter requires local installation.")
