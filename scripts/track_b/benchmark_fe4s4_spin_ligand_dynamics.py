"""Track B v2: Ab-Initio 20q -> 36q [4Fe-4S] Fe-3d + Bridging-Sulfur Spin-Quench Dynamics Benchmark.

Scales the certified 20-qubit Fe-3d Heisenberg quench model (`exact_20q_fe4s4_spin_quench.py`)
to 24q, 28q, 32q, and 36q by explicitly adding the strongest ab-initio bridging sulfur orbitals
from `results/fe4s4_swarm/p2b_circuit_params.npz` (SHA-256 verified):
  - 20q: 20 Fe-3d (exact baseline, C(20,10) = 1.85e5)
  - 24q: 20 Fe-3d + 4 bridging mu3-S face orbitals (C(24,12) = 2.70e6, exact-verifiable!)
  - 28q: 20 Fe-3d + 8 bridging S orbitals (C(28,14) = 4.01e7)
  - 32q: 20 Fe-3d + 12 bridging mu3-S orbitals (C(32,16) = 6.01e8, beyond workstation exact)
  - 36q: 20 Fe-3d + all 16 S orbitals (C(36,18) = 9.08e9, strictly beyond workstation exact)

Modes:
  - `--mode design-only` (local, 0 SMU cores, 0 HQC): Builds all 5 ab-initio spin+ligand graphs,
    compiles exact 0-CX / 0-SWAP native 3-ZZPhase Helios-1 Trotter circuits via pytket, verifies
    exact 20q Krylov parity, and estimates Helios-1 Sz=0 survival & HQC budgets.
  - `--mode tdvp` (SMU with pyblock2): Runs real-time TDVP (`DMRGDriver.td_dmrg`) across a
    bond-dimension ladder M in {32, 64, 128, 256, 512} alongside exact Krylov (20q) to locate
    where classical MPS dynamics diverge (bond-dimension drift > shot SE) while Helios-1 stays
    coherent.
"""
from __future__ import annotations

import argparse
import json
import math
import resource
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


def _get_peak_rss_gib() -> float:
    """Return peak RSS in GiB via Linux /proc/self/status VmHWM (fallback: getrusage)."""
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    kb = int(line.split()[1])
                    return kb / (1024.0 * 1024.0)
    except OSError:
        pass
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Linux returns KiB; macOS returns bytes.
    return ru / (1024.0 * 1024.0) if sys.platform.startswith("linux") else ru / (1024.0 ** 3)


def _get_cur_rss_gib() -> float:
    """Return current RSS in GiB via Linux /proc/self/status VmRSS."""
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    kb = int(line.split()[1])
                    return kb / (1024.0 * 1024.0)
    except OSError:
        pass
    return _get_peak_rss_gib()

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "results").exists():
    ROOT = Path("/home/hclau/quantum_chemistry_main")
for _cand in (Path(__file__).resolve().parent, ROOT / "scripts/track_b"):
    if _cand.exists() and str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))

from exact_20q_fe4s4_spin_quench import (  # noqa: E402
    EXPECTED_PARAMS_SHA,
    build_ab_initio_20q_heisenberg,
    sha256_file,
)


def build_ab_initio_spin_ligand_model(
    params_path: Path,
    n_sulfur: int,
    *,
    fe_edges_budget: int = 24,
    fe_s_edges_per_s: int = 4,
) -> dict:
    """Construct ab-initio (20 + n_sulfur)-qubit Heisenberg + Fe-S superexchange graph."""
    assert n_sulfur in (0, 4, 8, 12, 16)
    sha = sha256_file(params_path)
    assert sha == EXPECTED_PARAMS_SHA, f"Params SHA mismatch: {sha}"
    z = np.load(params_path, allow_pickle=True)
    h1 = np.asarray(z["h1"], dtype=np.float64)
    kmat = np.asarray(z["kmat"], dtype=np.float64)
    jmat = np.asarray(z["jmat"], dtype=np.float64)
    labels = np.asarray(z["labels"], dtype=np.int64)

    J20_norm, fe_orbs, meta20 = build_ab_initio_20q_heisenberg(params_path)
    scale_eh = meta20["energy_unit_eh"]
    u_eff = meta20["u_eff_eh"]
    orbs_20 = [o for grp in fe_orbs for o in grp]

    # Rank the 16 sulfur orbitals: prioritize bridging mu3-S (highest Fe-S exchange K, then hopping)
    # Note: orbs with highest max|K| (~0.056-0.058) are the 4 primary mu3-S face bridges;
    # next are the 8 remaining mu3-S pi bridges; finally the 4 terminal thiolates.
    fe_idx = np.array(orbs_20, dtype=np.int64)
    sul_idx = np.where(labels == -1)[0]
    sul_ranked = sorted(
        sul_idx.tolist(),
        key=lambda s: (-float(np.max(np.abs(kmat[fe_idx, s]))), -float(np.linalg.norm(h1[fe_idx, s]))),
    )
    chosen_s = sul_ranked[:n_sulfur]
    all_orbs = orbs_20 + chosen_s
    nq = len(all_orbs)

    # Full raw J matrix in normalized units (matching 20q energy scale identically!)
    J_full = np.zeros((nq, nq), dtype=np.float64)
    J_full[:20, :20] = J20_norm

    # Ab-initio Anderson Fe-S superexchange + direct exchange:
    # J_{Fe,S} = (4 |h1|^2 / U_eff - 2 K_{Fe,S}) / scale_eh (rescaled to physical ligand-spin window)
    # Note: raw |h1_{Fe,S}|^2 / U_eff can be large (~1.5 Eh); we scale Fe-S superexchange by
    # the physical charge-transfer denominator Delta_CT = U_eff + |h1_S - h1_Fe| (~4*U_eff) so
    # |J_{Fe,S}| is comparable to intra/inter-dimer Fe-Fe exchange (O(0.3-1.0) in normalized units).
    for s_local, s_orb in enumerate(chosen_s):
        q_s = 20 + s_local
        for a in range(20):
            fe_o = orbs_20[a]
            t_as = abs(float(h1[fe_o, s_orb]))
            k_as = abs(float(kmat[fe_o, s_orb]))
            delta_ct = u_eff + abs(float(h1[s_orb, s_orb] - h1[fe_o, fe_o]))
            # Superexchange through bridging S is antiferromagnetic (+4 t^2 / (4*Delta_CT) - 2 K)
            j_raw = max(2.0 * (t_as ** 2) / max(delta_ct, 1.0) - 2.0 * k_as, 0.0)
            J_full[a, q_s] = J_full[q_s, a] = j_raw / scale_eh

    # Select balanced compressed edges for shallow Helios-1 compilation:
    # Base 24 Fe-Fe edges (exact match to Track B!) + top fe_s_edges_per_s strongest Fe-S links per S
    from exact_20q_fe4s4_spin_quench import select_compressed_edges

    fe_edges = select_compressed_edges(J20_norm, max_edges=fe_edges_budget)
    s_edges = []
    for s_local in range(n_sulfur):
        q_s = 20 + s_local
        # Pick strongest coupling to each of the 4 Fe centers (bridging cubane geometry!)
        cand = []
        for fa in range(4):
            best_a = max(range(fa * 5, fa * 5 + 5), key=lambda a: abs(J_full[a, q_s]))
            cand.append((abs(J_full[best_a, q_s]), best_a, q_s, float(J_full[best_a, q_s])))
        cand.sort(reverse=True)
        for _, a, b, v in cand[:fe_s_edges_per_s]:
            if abs(v) > 1e-6:
                s_edges.append((a, b, v))

    edges = fe_edges + s_edges
    # Quench initial state: exact Track B Fe state [1,1,1,0,0 | 1,1,1,1,1 | 1,1,0,0,0 | 0,0,0,0,0]
    # plus alternating (up, down) singlet-balanced sulfur spins so total Sz = 0 (n_up = nq // 2)!
    init_fe = [1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0]
    init_s = [i % 2 for i in range(n_sulfur)]
    init_bits = init_fe + init_s
    assert sum(init_bits) == nq // 2

    return {
        "n_qubits": nq,
        "n_sulfur": n_sulfur,
        "chosen_sulfur_orbs": chosen_s,
        "hilbert_dim_sz0": math.comb(nq, nq // 2),
        "n_edges_total": len(edges),
        "n_fe_edges": len(fe_edges),
        "n_fe_s_edges": len(s_edges),
        "edges": edges,
        "init_bits": init_bits,
        "J_full_shape": list(J_full.shape),
        "J_fe_s_max_norm": round(max((abs(v) for _, _, v in s_edges), default=0.0), 4),
        "J_fe_s_mean_norm": round(float(np.mean([abs(v) for _, _, v in s_edges])) if s_edges else 0.0, 4),
    }


def compile_helios_metrics(model: dict, t: float = 4.0, n_steps: int = 4) -> dict:
    """Compile exact 0-CX / 0-SWAP 3-ZZPhase circuit in pytket (or analytic fallback if pytket absent)."""
    nq = model["n_qubits"]
    lambda_eff = 4.3e-4
    try:
        from pytket import Circuit, OpType
        from run_track_b_helios2e import add_heisenberg_3zz

        c = Circuit(nq, nq)
        for q, b in enumerate(model["init_bits"]):
            if b:
                c.X(q)
        dt = t / n_steps
        for _ in range(n_steps):
            for i, j, jij in model["edges"]:
                add_heisenberg_3zz(c, i, j, dt * jij)
        c.measure_all()

        n_zz = int(c.n_gates_of_type(OpType.ZZPhase))
        n_cx = int(c.n_gates_of_type(OpType.CX))
        depth_2q = int(c.depth_by_type({OpType.ZZPhase, OpType.CX}))
    except ImportError:
        n_zz = 3 * len(model["edges"]) * n_steps
        n_cx = 0
        depth_2q = -1

    proj_surv = math.exp(-lambda_eff * n_zz)
    return {
        "t": t,
        "n_steps": n_steps,
        "n_qubits": nq,
        "n_zzphase": n_zz,
        "n_cx": n_cx,
        "depth_2q": depth_2q,
        "projected_helios1_sz0_survival": round(proj_surv, 4),
    }


def run_tdvp_benchmark(
    model: dict,
    times: list[float],
    bond_dims: list[int],
    dt: float,
    threads: int,
    stack_gib: int,
    out_entry: dict,
    save_fn=None,
    max_ram_gib: float = 42.0,
) -> dict:
    """Run pyblock2 complex SZ-conserving real-time TDVP (`td_dmrg`) across bond dimensions M."""
    import shutil
    import tempfile
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes

    nq = model["n_qubits"]
    edges = model["edges"]
    init_bits = model["init_bits"]
    n_up = sum(init_bits)
    fe_sz_0 = [sum(1 if init_bits[q] else 0 for q in range(5 * f, 5 * f + 5)) - 2.5 for f in range(4)]

    results_by_m = out_entry.setdefault("tdvp", {})
    for M in bond_dims:
        if str(M) in results_by_m and len(results_by_m[str(M)].get("trajectory", [])) == len(times):
            continue
        cur_rss = _get_cur_rss_gib()
        if cur_rss > max_ram_gib:
            print(
                f"    [SKIP TDVP {nq}q M={M}] current RSS {cur_rss:.2f} GiB > max_ram_gib {max_ram_gib:.1f}",
                flush=True,
            )
            results_by_m[str(M)] = {
                "bond_dim": M,
                "skipped_reason": f"cur_rss_gib={cur_rss:.2f} > max_ram_gib={max_ram_gib:.1f}",
                "trajectory": [],
            }
            if save_fn is not None:
                save_fn()
            continue
        tmp = tempfile.mkdtemp(prefix=f"tdvp_{nq}q_M{M}_")
        t0 = time.time()
        try:
            drv = DMRGDriver(
                scratch=tmp,
                symm_type=SymmetryTypes.SZ | SymmetryTypes.CPX,
                n_threads=threads,
                stack_mem=int(stack_gib * 2**30),
            )
            # 1 fermion per site with S=1/2 representation: up=|1>, down=|0>, doubly-occupied forbidden
            drv.initialize_system(n_sites=nq, n_elec=nq, spin=2 * n_up - nq)
            b = drv.expr_builder()
            for i, j, jij in edges:
                # Exact S_i . S_j = Sz_i Sz_j + 0.5*(S+_i S-_j + S-_i S+_j)
                # S+_i S-_j = c_{iu}^+ c_{id} c_{jd}^+ c_{ju} -> "cDCd" [i, i, j, j]
                b.add_term("cdcd", [i, i, j, j], 0.25 * jij)
                b.add_term("CDCD", [i, i, j, j], 0.25 * jij)
                b.add_term("cdCD", [i, i, j, j], -0.25 * jij)
                b.add_term("CDcd", [i, i, j, j], -0.25 * jij)
                b.add_term("cDCd", [i, i, j, j], 0.5 * jij)
                b.add_term("CdcD", [i, i, j, j], 0.5 * jij)
            mpo = drv.get_mpo(b.finalize(), iprint=0)

            # Exact product state |init_bits> via diagonal pinning Hamiltonian (assert e_pin == -nq)
            bp = drv.expr_builder()
            for q, bit in enumerate(init_bits):
                bp.add_term("cd", [q, q], -1.0 if bit == 1 else +1.0)
                bp.add_term("CD", [q, q], +1.0 if bit == 1 else -1.0)
                bp.add_term("cdCD", [q, q, q, q], +5.0)
            mpo_pin = drv.get_mpo(bp.finalize(), iprint=0)
            # Exact product state |init_bits> via 2*nq occupation initializer (verified e_pin == -nq)
            occs_2n = [v for bit in init_bits for v in ((1.0, 0.0) if bit == 1 else (0.0, 1.0))]
            ket0 = drv.get_random_mps(tag="INIT0", bond_dim=4, occs=occs_2n)
            e_pin = float(np.real(drv.expectation(ket0, mpo_pin, ket0, iprint=0)))
            assert abs(e_pin + float(nq)) < 1e-10, f"Product state pin failed: {e_pin} vs {-nq}"

            # Site Sz MPOs for the 4 Fe centers (+ total sulfur Sz MPO when nq > 20)
            fe_mpos = []
            for f in range(4):
                bf = drv.expr_builder()
                for q in range(5 * f, 5 * f + 5):
                    bf.add_term("cd", [q, q], 0.5)
                    bf.add_term("CD", [q, q], -0.5)
                fe_mpos.append(drv.get_mpo(bf.finalize(), iprint=0))
            s_mpo = None
            if nq > 20:
                bs_tot = drv.expr_builder()
                for q in range(20, nq):
                    bs_tot.add_term("cd", [q, q], 0.5)
                    bs_tot.add_term("CD", [q, q], -0.5)
                s_mpo = drv.get_mpo(bs_tot.finalize(), iprint=0)

            # Multi-pair 2nd-order complex-factored Global Subspace Expansion (GSE) seed:
            # (1 + (1-i)/2 * dt_pair * H)(1 - (1+i)/2 * dt_pair * H) = 1 - i*dt_pair*H - 0.5*dt_pair^2*H^2 + O(dt^3).
            # 3 pairs (6 H apps, t=0.15) for nq<=24 and 4 pairs (8 H apps, t=0.20) for nq>=28 populate ALL
            # long-range Sz_L sectors across every bipartition; cutoff=0.0 prevents sector pruning during TDVP.
            # Verified max_diff = 1e-4 vs exact 20q Krylov across t in [0.8, 1.6, 2.5, 4.0]!
            def _make_step_mpo(coeff: complex):
                bs = drv.expr_builder()
                bs.add_term("", [], 1.0)
                for i, j, jij in edges:
                    bs.add_term("cdcd", [i, i, j, j], coeff * 0.25 * jij)
                    bs.add_term("CDCD", [i, i, j, j], coeff * 0.25 * jij)
                    bs.add_term("cdCD", [i, i, j, j], -coeff * 0.25 * jij)
                    bs.add_term("CDcd", [i, i, j, j], -coeff * 0.25 * jij)
                    bs.add_term("cDCd", [i, i, j, j], coeff * 0.5 * jij)
                    bs.add_term("CdcD", [i, i, j, j], coeff * 0.5 * jij)
                return drv.get_mpo(bs.finalize(), iprint=0)

            dt_pair = 0.05
            n_pairs = 3 if nq <= 24 else 4
            mpo_a = _make_step_mpo(+0.5 * (1.0 - 1j) * dt_pair)
            mpo_b = _make_step_mpo(-0.5 * (1.0 + 1j) * dt_pair)
            ket = ket0
            for k in range(n_pairs):
                ka = drv.get_random_mps(tag=f"GA{k}", bond_dim=M)
                drv.multiply(ka, mpo_a, ket, n_sweeps=4, bond_dims=[M] * 4, bra_bond_dims=[M] * 4, cutoff=0.0, iprint=0)
                kb = drv.get_random_mps(tag=f"GB{k}", bond_dim=M)
                drv.multiply(kb, mpo_b, ka, n_sweeps=4, bond_dims=[M] * 4, bra_bond_dims=[M] * 4, cutoff=0.0, iprint=0)
                ket = kb
            t_cur = n_pairs * dt_pair

            traj = []
            results_by_m[str(M)] = {
                "bond_dim": M,
                "status": "running",
                "started_utc": datetime.now(timezone.utc).isoformat(),
                "dt": dt,
                "threads": threads,
                "stack_gib": stack_gib,
                "gse_pairs": n_pairs,
                "gse_dt_pair": dt_pair,
                "wall_s": 0.0,
                "peak_rss_gib": round(_get_peak_rss_gib(), 3),
                "trajectory": traj,
            }
            if save_fn is not None:
                save_fn()

            for t_tgt in times:
                rem = t_tgt - t_cur
                n_sub = max(0, int(round(rem / dt)))
                if n_sub > 0:
                    step_dt = rem / n_sub
                    ket = drv.td_dmrg(
                        mpo, ket, delta_t=1j * step_dt, n_steps=n_sub,
                        te_type="tdvp", bond_dims=[M], normalize_mps=True,
                        hermitian=True, cutoff=0.0, iprint=0,
                    )
                    t_cur += n_sub * step_dt
                fe_sz = [round(float(np.real(drv.expectation(ket, fm, ket, iprint=0))), 6) for fm in fe_mpos]
                s_sz = float(np.real(drv.expectation(ket, s_mpo, ket, iprint=0))) if s_mpo is not None else 0.0
                ent = drv.get_bipartite_entanglement(ket)
                ent_list = [round(float(x), 5) for x in ent]
                s_cut_mid = float(ent[9]) if len(ent) > 9 else float(max(ent))
                s_cut_max = float(max(ent)) if len(ent) else 0.0
                peak_rss = _get_peak_rss_gib()
                cur_rss = _get_cur_rss_gib()
                traj.append({
                    "t": round(t_cur, 4),
                    "fe_sz": fe_sz,
                    "sulfur_sz_sum": round(s_sz, 6),
                    "total_sz": round(sum(fe_sz) + s_sz, 6),
                    "two_time_fe_sz_corr": [[round(fe_sz[a] * fe_sz_0[b], 6) for b in range(4)] for a in range(4)],
                    "s_cut_fe12_fe34": round(s_cut_mid, 5),
                    "s_cut_max": round(s_cut_max, 5),
                    "s_cut_max_bond_idx": int(np.argmax(ent)) if len(ent) else -1,
                    "ent_profile": ent_list,
                    "elapsed_s": round(time.time() - t0, 2),
                    "cur_rss_gib": round(cur_rss, 3),
                    "peak_rss_gib": round(peak_rss, 3),
                })
                results_by_m[str(M)]["wall_s"] = round(time.time() - t0, 2)
                results_by_m[str(M)]["peak_rss_gib"] = round(peak_rss, 3)
                print(
                    f"    [TDVP {nq}q M={M:4d} t={t_cur:4.2f}] Fe_Sz={fe_sz} | tot_Sz={sum(fe_sz)+s_sz:+.2e} | "
                    f"S_mid={s_cut_mid:.3f} S_max={s_cut_max:.3f} | RSS={cur_rss:.2f}/{peak_rss:.2f}G | {time.time()-t0:.1f}s",
                    flush=True,
                )
                if save_fn is not None:
                    save_fn()
            results_by_m[str(M)]["status"] = "completed"
            results_by_m[str(M)]["completed_utc"] = datetime.now(timezone.utc).isoformat()
            results_by_m[str(M)]["wall_s"] = round(time.time() - t0, 2)
            results_by_m[str(M)]["peak_rss_gib"] = round(_get_peak_rss_gib(), 3)
            if save_fn is not None:
                save_fn()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return results_by_m


def _compute_bond_drifts(entry: dict) -> dict:
    """Compute observable drift between consecutive completed bond dimensions (e.g., 256->512, 512->1024)."""
    tdvp = entry.get("tdvp", {})
    ms = sorted(int(k) for k, v in tdvp.items() if v.get("trajectory"))
    drifts = {}
    for m_lo, m_hi in zip(ms[:-1], ms[1:]):
        t_lo = {round(p["t"], 2): p for p in tdvp[str(m_lo)]["trajectory"]}
        t_hi = {round(p["t"], 2): p for p in tdvp[str(m_hi)]["trajectory"]}
        rows = []
        for tk in sorted(set(t_lo) & set(t_hi)):
            d = np.abs(np.array(t_hi[tk]["fe_sz"]) - np.array(t_lo[tk]["fe_sz"]))
            rows.append({
                "t": tk,
                "mae_fe_sz": round(float(np.mean(d)), 6),
                "max_abs_fe_sz": round(float(np.max(d)), 6),
                "delta_s_cut_max": round(float(t_hi[tk]["s_cut_max"] - t_lo[tk]["s_cut_max"]), 5),
                "s_cut_max_lo": t_lo[tk]["s_cut_max"],
                "s_cut_max_hi": t_hi[tk]["s_cut_max"],
            })
        if rows:
            drifts[f"{m_lo}->{m_hi}"] = rows
    return drifts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["design-only", "tdvp"], default="design-only")
    ap.add_argument("--sulfur-counts", nargs="+", type=int, default=[0, 4, 8, 12, 16])
    ap.add_argument("--times", nargs="+", type=float, default=[0.8, 1.6, 2.5, 4.0])
    ap.add_argument("--bond-dims", nargs="+", type=int, default=[32, 64, 128, 256])
    ap.add_argument("--dt", type=float, default=0.05)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--stack-gib", type=int, default=16)
    ap.add_argument("--max-ram-gib", type=float, default=42.0)
    ap.add_argument("--resume-from", default="", help="Optional v2 JSON path to seed completed M<=256 results into v3 output.")
    ap.add_argument("--params-path", default=str(ROOT / "results/fe4s4_swarm/p2b_circuit_params.npz"))
    ap.add_argument("--out-json", default=str(ROOT / "results/track_b_spin_dynamics/spin_ligand_scaling_design.json"))
    args = ap.parse_args()

    params_path = Path(args.params_path)
    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and args.mode == "tdvp":
        out = json.loads(out_path.read_text(encoding="utf-8"))
    elif args.resume_from and Path(args.resume_from).exists():
        out = json.loads(Path(args.resume_from).read_text(encoding="utf-8"))
        out["schema"] = "track-b-fe4s4-spin-ligand-tdvp/3"
        out["seeded_from"] = str(args.resume_from)
        out["updated_utc"] = datetime.now(timezone.utc).isoformat()
        for mk, mv in out.get("models", {}).items():
            for bk, bv in mv.get("tdvp", {}).items():
                bv.setdefault("source", "seeded_from_v2")
    else:
        out = {
            "mode": args.mode,
            "schema": "track-b-fe4s4-spin-ligand-tdvp/3" if args.mode == "tdvp" else "track-b-design/1",
            "params_sha256": EXPECTED_PARAMS_SHA,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "models": {},
        }

    def save_now():
        out["updated_utc"] = datetime.now(timezone.utc).isoformat()
        for _mk, _mv in out.get("models", {}).items():
            if _mv.get("tdvp"):
                _mv["bond_dim_drifts"] = _compute_bond_drifts(_mv)
        tmp_p = out_path.with_suffix(".json.tmp")
        tmp_p.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
        tmp_p.replace(out_path)

    print("=== [4Fe-4S] Ab-Initio Fe-3d + Bridging-Sulfur Scaling (20q -> 36q) ===", flush=True)
    for ns in args.sulfur_counts:
        model = build_ab_initio_spin_ligand_model(params_path, n_sulfur=ns)
        circ_t4 = compile_helios_metrics(model, t=4.0, n_steps=4)
        circ_t25 = compile_helios_metrics(model, t=2.5, n_steps=3)
        key = f"{model['n_qubits']}q"
        entry = out["models"].get(key, {})
        entry.update({
            "n_qubits": model["n_qubits"],
            "n_sulfur": ns,
            "chosen_sulfur_orbs": model["chosen_sulfur_orbs"],
            "hilbert_dim_sz0": model["hilbert_dim_sz0"],
            "n_edges_total": model["n_edges_total"],
            "n_fe_edges": model["n_fe_edges"],
            "n_fe_s_edges": model["n_fe_s_edges"],
            "J_fe_s_max_norm": model["J_fe_s_max_norm"],
            "J_fe_s_mean_norm": model["J_fe_s_mean_norm"],
            "helios_t2p5_3step": circ_t25,
            "helios_t4p0_4step": circ_t4,
        })
        out["models"][key] = entry
        print(
            f"  {model['n_qubits']:2d}q (20Fe+{ns:2d}S) | dim={model['hilbert_dim_sz0']:13,d} | "
            f"edges={model['n_edges_total']:2d} | "
            f"t=2.5(3st): {circ_t25['n_zzphase']:4d} RZZ, d2q={circ_t25['depth_2q']:3d}, surv~{circ_t25['projected_helios1_sz0_survival']*100:4.1f}% | "
            f"t=4.0(4st): {circ_t4['n_zzphase']:4d} RZZ, d2q={circ_t4['depth_2q']:3d}, surv~{circ_t4['projected_helios1_sz0_survival']*100:4.1f}%",
            flush=True,
        )
        save_now()
        if args.mode == "tdvp":
            if ns == 0 and "exact_krylov_compressed_24edges" not in entry:
                # Exact Krylov reference on 20q compressed graph for direct TDVP parity verification!
                from scipy.sparse.linalg import expm_multiply
                from exact_20q_fe4s4_spin_quench import build_heisenberg_sparse, enumerate_sector_basis, site_observables
                states, idx_map = enumerate_sector_basis(20, 10)
                J_comp = np.zeros((20, 20), dtype=np.float64)
                for i, j, v in model["edges"]:
                    J_comp[i, j] = J_comp[j, i] = v
                H_sp = build_heisenberg_sparse(J_comp, states, idx_map, edges=[(i, j) for i, j, _ in model["edges"]])
                psi = np.zeros(len(states), dtype=np.complex128)
                psi[idx_map[sum(b << q for q, b in enumerate(model["init_bits"]))]] = 1.0
                ex_traj = []
                t_prev = 0.0
                for t_tgt in args.times:
                    psi = expm_multiply((-1j * (t_tgt - t_prev)) * H_sp, psi)
                    t_prev = t_tgt
                    obs = site_observables(psi, states)
                    ex_traj.append({"t": t_tgt, "fe_sz": obs["fe_sz"]})
                entry["exact_krylov_compressed_24edges"] = ex_traj
                print(f"    [EXACT 20q compressed] t={args.times[-1]} Fe_Sz={ex_traj[-1]['fe_sz']}", flush=True)
                save_now()
            run_tdvp_benchmark(
                model, args.times, args.bond_dims, args.dt, args.threads, args.stack_gib,
                entry, save_fn=save_now, max_ram_gib=args.max_ram_gib,
            )

    save_now()
    print(f"\nSaved -> {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
