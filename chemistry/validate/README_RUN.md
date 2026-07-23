# Improved classical benchmark suite

## Environment

A clean conda environment is recommended:

```bash
conda create -n qat-classical python=3.11 -y
conda activate qat-classical
python -m pip install -r requirements.txt
```

On Apple Silicon, install a block2 build compatible with your Python and macOS
version. Confirm imports before starting a long calculation:

```bash
python -c "import pyscf, pyblock2, numpy, scipy; print('imports OK')"
```

Set thread counts explicitly:

```bash
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
```

## [2Fe-2S] exact FCI

```bash
python run_2fe2s_fci.py \
  --fcidump /absolute/path/2fe_2s_30e_20o.fcidump \
  --output results/2fe2s_fci_results_v2.json \
  --threads 8 \
  --max-memory-mb 30000 \
  --conv-tol 1e-10 \
  --max-cycle 200
```

Add `--wavefunction-statistics` only when you are willing to scan the full CI
vector. Add `--save-ci-vector` only when you have several GB of free disk.

## Anderson and [4Fe-4S] DMRG

Laptop production profile:

```bash
python run_dmrg_benchmarks.py \
  --hamiltonian-root /absolute/path/to/hamiltonians \
  --results-dir results/classical_v2 \
  --profile laptop \
  --threads 8 \
  --compute-observables \
  --sample-csfs 100000
```

Only [4Fe-4S]:

```bash
python run_dmrg_benchmarks.py \
  --hamiltonian-root /absolute/path/to/hamiltonians \
  --only 4fe4s \
  --profile laptop \
  --threads 8
```

Ordering and seed sensitivity:

```bash
python run_dmrg_benchmarks.py \
  --hamiltonian-root /absolute/path/to/hamiltonians \
  --only 4fe4s \
  --profile laptop \
  --orderings none,fiedler,gaopt \
  --seeds 1234,2345,3456 \
  --threads 8
```

## N2 dissociation curve

```bash
python run_n2_curve.py \
  --fcidump-dir /absolute/path/to/n2_ccpvdz \
  --results-dir results/n2_curve_v2 \
  --profile laptop \
  --threads 8
```

Selected difficult geometries:

```bash
python run_n2_curve.py \
  --fcidump-dir /absolute/path/to/n2_ccpvdz \
  --profile high_accuracy \
  --bonds 1.0,1.1,1.5,2.0,3.0 \
  --threads 8 \
  --compute-observables
```

## Operational rules

* Do not delete a scratch directory until its result is complete and copied.
* A run with status `partial` is not a final benchmark.
* Report `final_variational_energy` as the strict DMRG upper bound.
* Report reverse-schedule extrapolation separately as a non-variational estimate.
* Use `--force` only when intentionally discarding the matching checkpoint and MPS.
