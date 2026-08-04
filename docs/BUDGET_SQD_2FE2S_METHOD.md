# BUDGET-SQD for the 40-qubit [2Fe–2S] active space

## Scope and hypothesis

The target is determinant discovery under a fixed budget, not reconstruction of a
ground-state probability distribution. For a method (m), the primary observable is

\[
E_m(K)=\lambda_{min}(H|_{span(S_m(K))}),
\]

where (S_m(K)) is exactly K unique *joint* alpha/beta determinants. A Cartesian
product of unique alpha and beta strings is a separate diagnostic and is never the
primary comparison.

The augmentation test uses a common anchor (A_{K-r}), removes duplicates in stable
candidate order, adds exactly r novel determinants, and compares the marginal gain

\[
G(X_r)=E(A_{K-r})-E(A_{K-r}\cup X_r).
\]

## Frozen system

The canonical instance is 30 electrons, 20 spatial orbitals, 40 qubits, and sector
((N_\alpha,N_\beta)=(15,15)). The repository NPZ is
`results/fe2s2_classical/fe2s2_40q_rhf_basis.npz`; its bytes and independent integral
hashes are recorded in `results/budget_sqd_2fe2s/system_manifest.json`.
The external HCI value is an external selected-CI comparison, not exact FCI. The
legacy local FCI-like value is retained as a provenance-limited diagnostic.

## Baselines and solver

Uniform, HF singles/doubles, diagonal connected, denominator proxy, and ASCI are
evaluated with the same exact-joint dense/sparse projected Hamiltonian. CCSD is
diagnostic unless converged; Dice/SHCI returns structured unavailable status, while
block2 is available in the separate WSL `.venv-block2` environment and has a measured
partial smoke result. Every proposal has a stable ordered list,
score definition, seed, convergence status, and determinant-set hash.

### Optional-backend recovery commands

Dice/SHCI is recorded as unavailable and is never silently replaced. In a
separate Linux environment, install the PySCF interface and build Dice using
the upstream instructions:

```bash
python -m venv .venv-dice
source .venv-dice/bin/activate
python -m pip install --upgrade pip pyscf
python -m pip install pyscf[all]
wget https://sanshar.github.io/Dice/_downloads/dice_1_0.tar.gz
tar -xzf dice_1_0.tar.gz
cd dice_1_0
# Set EIGEN, BOOST, USE_MPI, and USE_INTEL in Makefile, then:
make Dice -j
export DICE_HOME="$PWD"
cd ../quantinuum-challenge
export PYSCF_SHCISCF_DICE="$DICE_HOME/Dice"
```

Configure the PySCF `shciscf/settings.py` executable path as required by the
installed interface, then inspect the structured baseline status:

```bash
PYTHONPATH=. python - <<'PY'
from chemistry.budget_sqd.system import CanonicalSystem
from chemistry.budget_sqd.matched_proposal_baselines import generate_shci_proposals
s = CanonicalSystem.load("results/fe2s2_classical/fe2s2_40q_rhf_basis.npz")
r = generate_shci_proposals(s.norb, s.nelec, s.h1e, s.eri, s.ecore, 100, 1e-4)
print(r.status, r.returned_k, r.warnings)
PY
```

The bounded block2 command is:

```bash
PYTHONPATH=. /home/monitsharma/.venv-block2/bin/python scripts/validation/run_dmrg_smoke.py --bond-dimensions 16,32 --maximum-sweeps 4
```

It produces a measured CSF coefficient table, not direct MPS sampling or a
converged production DMRG reference. See the [Dice installation guide](https://sanshar.github.io/Dice/installation.html),
[PySCF SHCI interface](https://pyscf.org/interface/shciscf.html), and
[block2 installation guide](https://block2.readthedocs.io/en/latest/user/installation.html)
for upstream dependency setup.

## Quantum pool, sampling, and recovery

Eight deterministic shallow, number-preserving candidate graphs are emitted in
`circuit_pool_manifest.json`. Mutual-information candidates are explicitly labelled
substitutes when no validated mutual-information source is available. Each manifest
also records the connected 20-spatial-orbital projection of the paired alpha/beta
qubit edges; the two spin blocks remain separate so both particle sectors are
preserved. Helios metrics
are a non-submitting preflight only. Raw samples, postselected samples, and one
frozen S-CORE iteration are separate analysis stages; recovery cannot be selected by
the lowest validation energy.

## Resource accounting and hardware boundary

The campaign plan freezes 10 discovery shots per circuit, at most two finalists, 100
validation shots per finalist, and 100 replication shots for the selected finalist.
Preflight estimates HQC and native entangling gates before any submission. A physical
submission requires an explicit human-created approval artifact and is outside this
task. Historical Helios-1E emulator records are preserved separately; the current
repository scripts have execution disabled and submit no new paid emulator or
physical job.

## Reproduction

From WSL, use the repository's scientific environment:

```bash
source .venv-qtm/bin/activate
python -m pytest -q
python -m pytest -q -m integration tests/test_oracle_pyscf.py tests/test_fcidump_roundtrip.py
python -m chemistry.budget_sqd.build_circuit_pool
python -m chemistry.budget_sqd.compile_helios_metrics
python scripts/validation/run_budget_sqd_2fe2s.py --system results/fe2s2_classical/fe2s2_40q_rhf_basis.npz
python scripts/validation/check_wsl_cuda.py
python scripts/validation/check_wsl_cudaq.py
python scripts/validation/run_cudaq_local_sampling.py --shots 10
PYTHONPATH=. /home/monitsharma/.venv-block2/bin/python scripts/validation/run_dmrg_smoke.py --bond-dimensions 16,32 --maximum-sweeps 4
python scripts/validation/validate_result_package.py
```

CUDA availability is detected and recorded by the campaign; the exact-joint solver
currently uses SciPy CPU diagonalization because the projected matrices are small
relative to the 40-qubit Hilbert space. GPU tensor-network/DMRG results are only
reported when a validated block2/CUDA pipeline is actually present.
