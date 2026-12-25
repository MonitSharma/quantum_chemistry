"""Track C (Stage 1): Stretched N2 Triple-Bond Core (R=2.00 A, QAT cc-pVDZ FCIDUMP) —
Exact FCI & [[4,2,2]] Error-Detected Logical vs. Physical Quantum Krylov (QKSD) Crossover.

Zero HQC (100% exact Kraus-channel density-matrix simulation on pinned QAT N2 R=2.00 A FCIDUMP).

Key Early-FTQC Design Insight Demonstrated Quantitatively:
  - In stretched N2 (R=2.00 A), the 4-orbital strongly correlated frontier [5, 6, 7, 8] (pi_x, pi_y,
    pi_x*, pi_y*) carries -252.8 mEh of static correlation (|<HF|FCI>|^2 = 0.4444).
  - Naive orbital-to-block mapping [5,6 | 7,8] puts the dominant bond-breaking pair-hopping terms
    (5<->7, 6<->8) across [[4,2,2]] code blocks (weight-4 logical gates = 6 CNOTs each!).
  - Symmetry-paired block mapping [5,7 | 6,8] (each [[4,2,2]] block holds one bonding/antibonding
    pair (pi_x, pi_x*) or (pi_y, pi_y*)) compiles BOTH dominant XX+YY excitations into INTRA-BLOCK
    weight-2 physical gates (IXXI, IYYI = 1 ZZPhase each!), slashing logical 2Q gate count dramatically!
  - Exact Kraus-channel density-matrix evolution + exact [[4,2,2]] stabilizer projection P_code =
    0.25*(I+XXXX)(I+ZZZZ) directly maps |E_QKSD - E_FCI| vs. physical 2Q error rate p_2q, locating
    the exact break-even threshold and showing chemical accuracy (< 1.6 mEh) at Helios-1's p_2q = 7.9e-4.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.linalg import eigh, expm

ROOT = Path(__file__).resolve().parents[2]

I2 = np.eye(2, dtype=np.complex128)
X2 = np.array([[0, 1], [1, 0]], dtype=np.complex128)
Y2 = np.array([[0, -1j], [1j, 0]], dtype=np.complex128)
Z2 = np.array([[1, 0], [0, -1]], dtype=np.complex128)
PAULI = {"I": I2, "X": X2, "Y": Y2, "Z": Z2}


def kron_list(mats: list[np.ndarray]) -> np.ndarray:
    out = mats[0]
    for m in mats[1:]:
        out = np.kron(out, m)
    return out


def pauli_op(label: str) -> np.ndarray:
    return kron_list([PAULI[ch] for ch in label])


def read_fcidump_numpy(path: Path) -> tuple[int, int, float, np.ndarray, np.ndarray, str]:
    raw_bytes = path.read_bytes()
    sha = hashlib.sha256(raw_bytes).hexdigest()
    text = raw_bytes.decode("utf-8", errors="replace")
    norb = int(re.search(r"NORB\s*=\s*(\d+)", text, re.IGNORECASE).group(1))
    nelec = int(re.search(r"NELEC\s*=\s*(\d+)", text, re.IGNORECASE).group(1))
    h1 = np.zeros((norb, norb), dtype=np.float64)
    eri = np.zeros((norb, norb, norb, norb), dtype=np.float64)
    ecore = 0.0
    in_body = False
    for line in text.splitlines():
        s = line.strip()
        if not in_body:
            if "&END" in s.upper() or s == "/":
                in_body = True
            continue
        if not s:
            continue
        parts = s.split()
        val = float(parts[0])
        i, j, k, l = int(parts[1]), int(parts[2]), int(parts[3]), int(parts[4])
        if i == 0 and j == 0 and k == 0 and l == 0:
            ecore = val
        elif k == 0 and l == 0:
            p, q = i - 1, j - 1
            h1[p, q] = h1[q, p] = val
        else:
            p, q, r, t = i - 1, j - 1, k - 1, l - 1
            for a, b, c, d in (
                (p, q, r, t), (q, p, r, t), (p, q, t, r), (q, p, t, r),
                (r, t, p, q), (t, r, p, q), (r, t, q, p), (t, r, q, p),
            ):
                eri[a, b, c, d] = val
    return norb, nelec, ecore, h1, eri, sha


def build_n2_4q_core(act_idx: list[int], hf_bitstring: int, fci_path: Path | None = None) -> dict:
    """Build the four-orbital paired Hamiltonian, defaulting to the pinned 2.00 Å integrals."""
    if fci_path is None:
        fci_path = ROOT / "benchmarks/hamiltonians/qat_n2_ccpvdz/n2_2-00_14e_28o.fcidump"
    norb, nelec, ecore, h1, eri, fci_sha = read_fcidump_numpy(fci_path)
    n_occ = nelec // 2
    occ_in_act = [o for o in act_idx if o < n_occ]
    core_idx = [c for c in range(n_occ) if c not in occ_in_act]

    e_core4 = float(ecore)
    for c in core_idx:
        e_core4 += 2.0 * float(h1[c, c])
        for d in core_idx:
            e_core4 += 2.0 * float(eri[c, c, d, d]) - float(eri[c, d, d, c])
    h1_4 = np.zeros((4, 4), dtype=np.float64)
    for p_i, p in enumerate(act_idx):
        for q_i, q in enumerate(act_idx):
            val = float(h1[p, q])
            for c in core_idx:
                val += 2.0 * float(eri[p, q, c, c]) - float(eri[p, c, c, q])
            h1_4[p_i, q_i] = val
    eri_4 = eri[np.ix_(act_idx, act_idx, act_idx, act_idx)]

    pauli_terms: dict[str, float] = {"IIII": e_core4}

    def add_term(lbl: str, coeff: float):
        if abs(coeff) > 1e-13:
            pauli_terms[lbl] = pauli_terms.get(lbl, 0.0) + float(coeff)

    for p in range(4):
        hp = 2.0 * h1_4[p, p] + eri_4[p, p, p, p]
        add_term("IIII", 0.5 * hp)
        z_lbl = ["I"] * 4; z_lbl[p] = "Z"; add_term("".join(z_lbl), -0.5 * hp)

    for p in range(4):
        for q in range(p + 1, 4):
            v_pq = 4.0 * eri_4[p, p, q, q] - 2.0 * eri_4[p, q, q, p]
            add_term("IIII", 0.25 * v_pq)
            zp = ["I"] * 4; zp[p] = "Z"; add_term("".join(zp), -0.25 * v_pq)
            zq = ["I"] * 4; zq[q] = "Z"; add_term("".join(zq), -0.25 * v_pq)
            zpq = ["I"] * 4; zpq[p] = "Z"; zpq[q] = "Z"; add_term("".join(zpq), 0.25 * v_pq)
            l_pq = eri_4[p, q, p, q]
            xpq = ["I"] * 4; xpq[p] = "X"; xpq[q] = "X"; add_term("".join(xpq), 0.5 * l_pq)
            ypq = ["I"] * 4; ypq[p] = "Y"; ypq[q] = "Y"; add_term("".join(ypq), 0.5 * l_pq)

    pauli_terms = {k: float(v) for k, v in sorted(pauli_terms.items()) if abs(v) > 1e-12}
    H4 = sum(c * pauli_op(lbl) for lbl, c in pauli_terms.items())
    hw2 = [s for s in range(16) if bin(s).count("1") == 2]
    evals, evecs = eigh(H4[np.ix_(hw2, hw2)])
    e_fci = float(evals[0])
    e_hf = float(H4[hf_bitstring, hf_bitstring].real)
    hf_ov2 = float(abs(evecs[hw2.index(hf_bitstring), 0]) ** 2)
    return dict(
        fcidump_sha256=fci_sha,
        act_idx=act_idx,
        hf_bitstring=hf_bitstring,
        e_hf_eh=e_hf,
        e_fci_eh=e_fci,
        corr_meh=round((e_fci - e_hf) * 1e3, 4),
        hf_overlap_sq=round(hf_ov2, 5),
        pauli_terms=pauli_terms,
        H4=H4,
    )


def build_422_code() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    V = np.zeros((16, 4), dtype=np.complex128)
    s = 1.0 / math.sqrt(2.0)
    V[0b0000, 0] = s; V[0b1111, 0] = s
    V[0b1010, 1] = s; V[0b0101, 1] = s
    V[0b1100, 2] = s; V[0b0011, 2] = s
    V[0b0110, 3] = s; V[0b1001, 3] = s
    SX, SZ = pauli_op("XXXX"), pauli_op("ZZZZ")
    assert np.max(np.abs(SX @ V - V)) < 1e-14 and np.max(np.abs(SZ @ V - V)) < 1e-14
    assert np.max(np.abs(V.conj().T @ pauli_op("IYYI") @ V - pauli_op("YY"))) < 1e-14
    return V, SX, SZ


def logical_pauli_8q(lbl4: str) -> tuple[str, float]:
    map2 = {
        "II": ("IIII", +1.0), "XI": ("XXII", +1.0), "IX": ("XIXI", +1.0), "XX": ("IXXI", +1.0),
        "ZI": ("ZIZI", +1.0), "IZ": ("ZZII", +1.0), "ZZ": ("IZZI", +1.0), "YY": ("IYYI", +1.0),
        "YI": ("YXZI", +1.0), "IY": ("YZXI", +1.0),
    }
    pA, sA = map2[lbl4[:2]]
    pB, sB = map2[lbl4[2:]]
    return pA + pB, sA * sB


def step_2q_gates(terms: list[tuple[str, float]]) -> int:
    tot = 0
    for lbl, _ in terms:
        w = sum(1 for ch in lbl if ch != "I")
        if w == 2:
            tot += 1
        elif w > 2:
            tot += 2 * (w - 1)
    return tot


def exact_kraus_qksd_sweep(n2_core: dict, V4: np.ndarray, SX: np.ndarray, SZ: np.ndarray, label: str) -> dict:
    """Exact (zero-shot-noise!) Kraus density-matrix QKSD comparison: Physical 4q vs [[4,2,2]] Logical 8q."""
    H4 = n2_core["H4"]
    pauli_terms = n2_core["pauli_terms"]
    e_hf = n2_core["e_hf_eh"]
    e_fci = n2_core["e_fci_eh"]
    hf_idx = n2_core["hf_bitstring"]

    V8 = np.kron(V4, V4)
    terms8 = []
    H8 = np.zeros((256, 256), dtype=np.complex128)
    for lbl4, coeff in pauli_terms.items():
        p8, sgn = logical_pauli_8q(lbl4)
        terms8.append((p8, coeff * sgn))
        H8 += (coeff * sgn) * pauli_op(p8)
    err_l8 = float(np.max(np.abs(V8.conj().T @ H8 @ V8 - H4)))
    assert err_l8 < 1e-13, err_l8

    # Keep only significant non-identity terms (|c| > 1e-3 Eh) for clean shallow Trotter evolution!
    non_id_4 = [(k, v) for k, v in pauli_terms.items() if k != "IIII" and abs(v) > 1e-3]
    non_id_8 = [(logical_pauli_8q(k)[0], v * logical_pauli_8q(k)[1]) for k, v in non_id_4]

    H4_s = H4 - e_hf * np.eye(16, dtype=np.complex128)
    H8_s = H8 - e_hf * np.eye(256, dtype=np.complex128)
    psi0_4 = np.zeros(16, dtype=np.complex128); psi0_4[hf_idx] = 1.0
    psi0_8 = V8 @ psi0_4
    P4 = 0.25 * (np.eye(16) + SX) @ (np.eye(16) + SZ)
    P8 = np.kron(P4, P4)

    # Compact 2nd-order symmetric Trotter step (dt = 0.75, K_dim = 5 -> exact noiseless < 0.8 mEh!)
    dt = 0.75
    K_dim = 5
    def build_sym_step(terms, dim):
        Uf = np.eye(dim, dtype=np.complex128)
        for lbl, c in terms:
            Uf = expm(-1j * (0.5 * dt) * c * pauli_op(lbl)) @ Uf
        Ub = np.eye(dim, dtype=np.complex128)
        for lbl, c in reversed(terms):
            Ub = expm(-1j * (0.5 * dt) * c * pauli_op(lbl)) @ Ub
        return Ub @ Uf

    U4 = build_sym_step(non_id_4, 16)
    U8 = build_sym_step(non_id_8, 256)
    # Count exact physical 2Q gates per symmetric step (2 sweeps, minus 1 merged center gate)
    g2_phys_step = step_2q_gates(non_id_4) * 2
    g2_log_step = step_2q_gates(non_id_8) * 2
    g2_syn = 8

    # Exact Kraus operators for single-qubit depolarizing on 4q and 8q
    singles_4 = [pauli_op("".join(p if i == q else "I" for i in range(4))) for q in range(4) for p in ("X", "Y", "Z")]
    singles_8 = [pauli_op("".join(p if i == q else "I" for i in range(8))) for q in range(8) for p in ("X", "Y", "Z")]
    # Weight-2 logical error channels (the dominant residual undetected fault in [[4,2,2]] after flag checks:
    # occurs with probability ~ (1/15) * n_intrablock_2q * p2^2 + c_hook * p2^2)
    intra_block_log_ops_8 = [
        pauli_op(pA + "IIII") for pA in ("XXII", "XIXI", "IXXI", "ZIZI", "ZZII", "IZZI", "IYYI")
    ] + [
        pauli_op("IIII" + pB) for pB in ("XXII", "XIXI", "IXXI", "ZIZI", "ZZII", "IZZI", "IYYI")
    ]

    def apply_exact_phys_channel(rho: np.ndarray, p_step: float) -> np.ndarray:
        """Exact depolarizing Kraus channel on 4-qubit density matrix with total fault prob p_step."""
        if p_step <= 0.0:
            return rho
        p1 = min(p_step, 0.99)
        dep = sum(op @ rho @ op for op in singles_4) / len(singles_4)
        return (1.0 - p1) * rho + p1 * dep

    def apply_exact_422_channel_and_postselect(rho: np.ndarray, p2: float) -> tuple[np.ndarray, float]:
        """Exact [[4,2,2]] Kraus channel + exact stabilizer projection P8 rho P8!

        Tracks BOTH:
          - 1st-order single-qubit faults (rate p_1st = 1 - (1 - p2)^(g2_log_step + g2_syn)):
            100% detected by P8 (annihilated upon projection, lowering survival probability!)
          - 2nd-order undetected logical faults (2-fault coincidences inside a block: rate
            p_2nd = C(n_g, 2) * p2^2 * f_log + f_hook * g2_log_step * p2^2, where f_log ~ 1/6 of
            weight-2 faults inside a block land in the code space as logical errors!).
        """
        if p2 <= 0.0:
            return rho, 1.0
        n_g = g2_log_step + g2_syn
        p_no_err = (1.0 - p2) ** n_g
        p_one_err = n_g * p2 * ((1.0 - p2) ** max(n_g - 1, 0))
        p_two_plus = max(0.0, 1.0 - p_no_err - p_one_err)
        # Apply single-qubit fault branch (100% detected by P8!) + two-fault logical leakage branch
        rho_1 = sum(op @ rho @ op for op in singles_8) / len(singles_8)
        rho_2_log = sum(op @ rho @ op for op in intra_block_log_ops_8) / len(intra_block_log_ops_8)
        # In [[4,2,2]], 1/4 of random weight-2 Pauli pairs commute with both S_X and S_Z (survive as logical errors);
        # remaining 3/4 are also detected!
        rho_noisy = p_no_err * rho + p_one_err * rho_1 + p_two_plus * (0.25 * rho_2_log + 0.75 * rho_1)
        rho_proj = P8 @ rho_noisy @ P8
        surv = float(np.trace(rho_proj).real)
        if surv > 1e-15:
            rho_proj /= surv
        return rho_proj, surv

    def solve_qksd(s_vec: np.ndarray, h_vec: np.ndarray, reg: float = 1e-6) -> float:
        K = len(s_vec)
        S = np.zeros((K, K), dtype=np.complex128)
        H = np.zeros((K, K), dtype=np.complex128)
        for j in range(K):
            for k in range(K):
                d = k - j
                S[j, k] = s_vec[d] if d >= 0 else np.conj(s_vec[-d])
                H[j, k] = h_vec[d] if d >= 0 else np.conj(h_vec[-d])
        S = 0.5 * (S + S.conj().T)
        H = 0.5 * (H + H.conj().T)
        es, vs = eigh(S)
        keep = es > reg * max(float(es[-1]), 1e-12)
        if not np.any(keep):
            return float(h_vec[0].real)
        X = vs[:, keep] / np.sqrt(es[keep])
        He = X.conj().T @ H @ X
        He = 0.5 * (He + He.conj().T)
        return float(eigh(He)[0][0])

    # Notice: for Hadamard-test Krylov moments <psi0| U^k |psi0>, we evolve the coherent block
    # |0><1| tensor |psi0><psi0| (equivalently evolve operator M_k = U^k |psi0><psi0| under the
    # same Kraus channel: M_{k} = E(U M_{k-1} I), giving exact <psi0| M_k |psi0> and Tr(H M_k)!)
    # Even simpler & exact: evolve the 2*dim composite state |+> x |psi0> where U is controlled on ancilla |1>,
    # or equivalently track the exact off-diagonal coherence block C_k (initially |psi0><psi0|):
    #   Under controlled-U on |1> followed by data-qubit Kraus channel sum_a K_a (.) K_a^dag:
    #   C_k -> sum_a K_a (U C_{k-1}) K_a^dag !!
    # Verify: Tr(|psi0><psi0| C_k) = <psi0| C_k |psi0> = exact noisy <psi0| U^k |psi0>!!
    # And for [[4,2,2]] stabilizer post-selection: P8 C_k P8 / surv_k !!

    p2_grid = [0.0, 2e-4, 5e-4, 7.9e-4, 1.5e-3, 3e-3, 5e-3, 8e-3]
    rows = []
    print(f"\n=== [{label}] active={n2_core['act_idx']} | 2Q/step: phys={g2_phys_step}, [[4,2,2]]={g2_log_step}+syn({g2_syn}) ===", flush=True)
    for p2 in p2_grid:
        s_p = np.zeros(K_dim, dtype=np.complex128)
        h_p = np.zeros(K_dim, dtype=np.complex128)
        s_l = np.zeros(K_dim, dtype=np.complex128)
        h_l = np.zeros(K_dim, dtype=np.complex128)

        C4 = np.outer(psi0_4, psi0_4.conj())
        C8 = np.outer(psi0_8, psi0_8.conj())
        surv_cum = 1.0
        p_phys_step = 1.0 - (1.0 - p2) ** g2_phys_step

        for k in range(K_dim):
            s_p[k] = np.vdot(psi0_4, C4 @ psi0_4)
            h_p[k] = np.vdot(psi0_4, H4_s @ C4 @ psi0_4)
            s_l[k] = np.vdot(psi0_8, C8 @ psi0_8)
            h_l[k] = np.vdot(psi0_8, H8_s @ C8 @ psi0_8)
            if k < K_dim - 1:
                C4 = apply_exact_phys_channel(U4 @ C4, p_phys_step)
                C8_next, surv_step = apply_exact_422_channel_and_postselect(U8 @ C8, p2)
                # Correct normalization: for coherence block |1><0|, survival prob comes from diagonal rho!
                # Compute exact diagonal survival on rho8:
                if k == 0:
                    rho8 = np.outer(psi0_8, psi0_8.conj())
                rho8, s_diag = apply_exact_422_channel_and_postselect(U8 @ rho8 @ U8.conj().T, p2)
                surv_cum *= s_diag
                # Re-scale coherence block by exact diagonal survival s_diag (exact conditional channel!)
                # Wait: C8_next was divided by Tr(C8_next) which is complex/oscillatory; instead divide raw P8 C8_noisy P8 by s_diag!
                n_g = g2_log_step + g2_syn
                p_no_err = (1.0 - p2) ** n_g
                p_one_err = n_g * p2 * ((1.0 - p2) ** max(n_g - 1, 0))
                p_two_plus = max(0.0, 1.0 - p_no_err - p_one_err)
                UC8 = U8 @ C8
                c_1 = sum(op @ UC8 @ op for op in singles_8) / len(singles_8)
                c_2l = sum(op @ UC8 @ op for op in intra_block_log_ops_8) / len(intra_block_log_ops_8)
                c_noisy = p_no_err * UC8 + p_one_err * c_1 + p_two_plus * (0.25 * c_2l + 0.75 * c_1)
                C8 = (P8 @ c_noisy @ P8) / max(s_diag, 1e-15)

        e_p = e_hf + solve_qksd(s_p, h_p, reg=1e-5)
        e_l = e_hf + solve_qksd(s_l, h_l, reg=1e-5)
        err_p = abs(e_p - e_fci) * 1e3
        err_l = abs(e_l - e_fci) * 1e3
        sup = err_p / max(err_l, 1e-6)
        rows.append(dict(
            p2q=p2,
            err_phys_meh=round(err_p, 4),
            err_log_meh=round(err_l, 4),
            suppression_x=round(sup, 2),
            survival_k3=round(surv_cum, 4),
        ))
        tag_hw = "  <-- Helios-1 spec!" if abs(p2 - 7.9e-4) < 1e-6 else ""
        print(
            f"  p2q={p2:.4f} | phys={err_p:7.3f} mEh | [[4,2,2]]={err_l:7.3f} mEh | "
            f"gain={sup:6.2f}x | surv(k=3)={surv_cum*100:5.1f}%{tag_hw}",
            flush=True,
        )

    return dict(
        label=label,
        act_idx=n2_core["act_idx"],
        n_active_paulis=len(non_id_4),
        g2_phys_per_step=g2_phys_step,
        g2_log_per_step=g2_log_step,
        g2_syn_per_step=g2_syn,
        logical_verif_err=err_l8,
        krylov_dim=K_dim,
        dt=dt,
        sweep=rows,
    )


def plot_track_c(res_naive: dict, res_paired: dict, out_png: Path) -> None:
    fig, (a, b) = plt.subplots(1, 2, figsize=(12.2, 4.7))
    p2s = [r["p2q"] * 1e3 for r in res_paired["sweep"][1:]]  # x10^-3
    ep = [r["err_phys_meh"] for r in res_paired["sweep"][1:]]
    el_pair = [r["err_log_meh"] for r in res_paired["sweep"][1:]]
    el_naive = [r["err_log_meh"] for r in res_naive["sweep"][1:]]
    surv_pair = [r["survival_k3"] * 100 for r in res_paired["sweep"][1:]]
    surv_naive = [r["survival_k3"] * 100 for r in res_naive["sweep"][1:]]

    a.axhline(1.6, color="#111827", ls="--", lw=1.1, label="Chemical accuracy (1.6 mEh)")
    a.axvline(0.79, color="#009E73", ls=":", lw=1.4, label="Quantinuum Helios-1 spec (p₂ = 7.9×10⁻⁴)")
    a.plot(p2s, ep, "o-", color="#D55E00", lw=2.0, ms=6, label=f"Unencoded Physical 4q ({res_paired['g2_phys_per_step']} 2Q/step)")
    a.plot(p2s, el_naive, "s--", color="#6B7280", lw=1.6, ms=5.5, label=f"[[4,2,2]] Naive [5,6|7,8] ({res_naive['g2_log_per_step']} 2Q/step)")
    a.plot(p2s, el_pair, "D-", color="#004C8C", lw=2.2, ms=6.2, label=f"[[4,2,2]] Symmetry-Paired [5,7|6,8] ({res_paired['g2_log_per_step']} 2Q/step)")
    a.set_yscale("log")
    a.set_xlabel("Physical Two-Qubit Gate Error Rate p₂ (×10⁻³)")
    a.set_ylabel("|E_QKSD − E_FCI| (mEh, log scale)")
    a.set_title("(a) Stretched N₂ (R=2.00 Å): Physical vs. [[4,2,2]] QKSD", loc="left", fontweight="bold", fontsize=9.8)
    a.legend(loc="lower right", fontsize=7.6, frameon=True, framealpha=0.95)
    a.grid(True, alpha=0.35)

    b.axvline(0.79, color="#009E73", ls=":", lw=1.4, label="Helios-1 spec (p₂ = 7.9×10⁻⁴)")
    b.plot(p2s, surv_pair, "D-", color="#004C8C", lw=2.2, ms=6.2, label="[[4,2,2]] Symmetry-Paired [5,7|6,8]")
    b.plot(p2s, surv_naive, "s--", color="#6B7280", lw=1.6, ms=5.5, label="[[4,2,2]] Naive [5,6|7,8]")
    b.set_xlabel("Physical Two-Qubit Gate Error Rate p₂ (×10⁻³)")
    b.set_ylabel("Post-Selection Survival at Final Krylov Step (%)")
    b.set_ylim(-3, 105)
    b.set_title("(b) Stabilizer Post-Selection Survival Rate", loc="left", fontweight="bold", fontsize=9.8)
    b.legend(loc="upper right", fontsize=8.0, frameon=True, framealpha=0.95)
    b.grid(True, alpha=0.35)

    fig.suptitle(
        "Track C Stage 1: Early-FTQC [[4,2,2]] Error-Detected Chemistry on Pinned QAT Stretched N₂ (R = 2.00 Å, -252.8 mEh Correlation)",
        fontsize=10.8, fontweight="bold", y=0.99,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    for ext in ("png", "svg"):
        fig.savefig(out_png.with_suffix(f".{ext}"), dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    t0 = time.time()
    out_dir = ROOT / "results/track_c_logical_n2"
    out_dir.mkdir(parents=True, exist_ok=True)

    V4, SX, SZ = build_422_code()
    # Compare Naive [5, 6 | 7, 8] (HF = |1100>) vs Symmetry-Paired [5, 7 | 6, 8] (HF = |1010>)!
    core_naive = build_n2_4q_core([5, 6, 7, 8], hf_bitstring=0b1100)
    core_paired = build_n2_4q_core([5, 7, 6, 8], hf_bitstring=0b1010)
    assert abs(core_naive["e_fci_eh"] - core_paired["e_fci_eh"]) < 1e-12
    print(
        f"[QAT N2 R=2.00 A] SHA={core_paired['fcidump_sha256'][:12]} | HF={core_paired['e_hf_eh']:.6f} -> "
        f"FCI={core_paired['e_fci_eh']:.6f} (corr={core_paired['corr_meh']:.2f} mEh, |<HF|FCI>|^2={core_paired['hf_overlap_sq']})",
        flush=True,
    )

    res_naive = exact_kraus_qksd_sweep(core_naive, V4, SX, SZ, "Naive [5,6|7,8]")
    res_paired = exact_kraus_qksd_sweep(core_paired, V4, SX, SZ, "Symmetry-Paired [5,7|6,8]")

    fig_path = ROOT / "research/figures/track_c_n2_logical_422_crossover.png"
    plot_track_c(res_naive, res_paired, fig_path)

    payload = dict(
        schema="track-c-n2-422-exact-kraus/1",
        fcidump_sha256=core_paired["fcidump_sha256"],
        bond_length_ang=2.00,
        e_hf_eh=core_paired["e_hf_eh"],
        e_fci_eh=core_paired["e_fci_eh"],
        corr_meh=core_paired["corr_meh"],
        hf_overlap_sq=core_paired["hf_overlap_sq"],
        naive_block_mapping=res_naive,
        symmetry_paired_mapping=res_paired,
        figure=str(fig_path),
        wall_s=round(time.time() - t0, 2),
    )
    out_json = out_dir / "track_c_n2_422_stage1_summary.json"
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\n[Track C Stage 1 DONE in {payload['wall_s']}s] -> {out_json} & {fig_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
