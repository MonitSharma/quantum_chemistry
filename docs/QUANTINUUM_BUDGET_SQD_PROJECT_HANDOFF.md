# Quantinuum Challenge / Budget-SQD — Canonical Project Handoff

**Status date:** 2026-08-24  
**Repository:** `https://github.com/MonitSharma/quantinuum-challenge`  
**Canonical active branch:** `development`  
**Purpose of this file:** provide a self-contained technical and scientific handoff so a new project session can understand what has already been done, what was falsified, what is still unresolved, and what should happen next without repeating old work.

---

## 0. How future sessions should use this document

This document is intended to be the first project-context file read by any new research session.

Before proposing new experiments:

1. Read this file.
2. Read:
   - `docs/repository/RESEARCH_STATUS.md`
   - `docs/repository/BRANCHING_POLICY.md`
   - `docs/repository/MAIN_PROMOTION_GATE.md`
3. Confirm the live `development` HEAD and current QAT baseline before running a new campaign.
4. Do **not** reopen experiments marked NO-GO below unless a genuinely new scientific mechanism changes the question.
5. Do **not** compare historical B7/B8/B9 energies against current QAT Hamiltonians unless the FCIDUMP hash is identical.
6. Do **not** use QPU, emulator, or HQCs unless a later phase explicitly passes the hardware gate.

The project has already spent substantial effort testing whether clever determinant seeding, G128 sampling, and productivity-aware selected-CI recovery can explain or improve the 2Fe–2S result. Those questions have largely been answered. Future work should focus on **representation compactness and residual quantum utility**, not on repeating seed-selection experiments.

---

# 1. Long-term research objective

The project objective is **Budget-SQD**:

> Use a small, carefully justified quantum measurement budget together with strong classical/HPC computation to obtain competitive **variational** electronic-structure energies on Quantum Advantage Tracker (QAT) benchmark Hamiltonians.

Primary target families:

1. **[2Fe–2S] (30e,20o)** — 40 spin orbitals/qubits.
2. **N₂ cc-pVDZ (14e,28o)** — 56 spin orbitals/qubits across a dissociation curve.
3. **[4Fe–4S] (54e,36o)** — 72 spin orbitals/qubits.

The eventual hybrid philosophy is:

```text
strong compact classical core
        ↓
small quantum residual-information budget
        ↓
physics-aware / learned classical amplification
        ↓
HPC selected-space diagonalization
        ↓
independently certified variational upper bound
```

The QPU should **not** be asked to rediscover determinant support that the classical solver already knows. Its future role should be to supply **incremental residual information** that materially improves a frozen classical core.

---

# 2. Current repository architecture

As of 2026-08-24, GitHub has exactly three long-lived branches:

| Branch | HEAD at consolidation | Role |
|---|---|---|
| `main` | `78758b3dd3f107bab6eac414005fba418924c4a9` | Stable, research-quality branch |
| `development` | `3ed4a7165fe50f14d89acf3a3599f3cfc88249ba` | Canonical integrated research branch |
| `autosqd` | `8a9e10cf35574d45f222ecfbea87e51ca7b630a3` | Separate legacy AutoSQD line |

`development` contains the full B6 → B7 → B8/B9 → weekend research history plus the unique stable-main history.

`main` is intentionally unchanged.  
`autosqd` remains isolated and should not be blindly merged or rebased.

### Branch policy

- New research normally starts from `development`.
- Short-lived branches may use:
  - `feature/<name>`
  - `experiment/<name>`
  - `fix/<name>`
- Merge short-lived work back into `development`, then delete the temporary branch.
- Use **annotated tags** for phase milestones rather than long-lived phase branches.
- Merge `development` to `main` only after the main-promotion gate is satisfied.

### Important archival tags

| Tag | Exact target |
|---|---|
| `b6-server-freeze-final` | `cda09107c3f82066a7ff5c6e7a88c409fa48b934` |
| `b7-matched-controls-final` | `c45405d657adc9aa7e948b2aa77d35158bee62c4` |
| `b7-c4-strong-classical-final` | `4bbd7954bc2707ef45224dbbb3445e6ebf2c50cd` |
| `b7-final-closed-not-supported` | `57cb13b8f36a60fdd93a31c7a4db52c5b297acfa` |
| `b8-b9-final` | `427e51014a2b6a24f70bface042a244977b14116` |
| `weekend-budget-sqd-discovery-final` | `6f53b03e05db97fdabcfc56c68f3b5a4c0325dc3` |
| `autosqd-legacy-v1` | `8a9e10cf35574d45f222ecfbea87e51ca7b630a3` |

The old research branches were deleted only after ancestry and tag verification.

---

# 3. Compute environments

## 3.1 Local Windows repository

Canonical development checkout:

```text
C:\Users\monitsharma\Downloads\quantinuum-challenge
```

Local development is the source-code authority.

## 3.2 HPC server

Host:

```text
LHC-104-070
```

Account:

```text
hclau
```

Historical server repository:

```text
/home/hclau/quantum_chem/quantinuum-challenge
```

SSH alias:

```text
hpc
```

Typical remote invocation:

```bash
ssh hpc "command"
```

The historical server checkout remains preservation-sensitive because it contains many untracked B6/B7/B8/B9/weekend result trees. Do **not** use destructive Git cleanup there.

### Recommended future execution layout

Keep the historical result-bearing worktree untouched and use a fresh clean execution clone such as:

```text
~/quantum_chem/quantinuum-challenge-exec
```

for future exact-SHA execution.

### HPC topology

CPU:

```text
4 × Intel Xeon Gold 6154 @ 3.00 GHz
```

Topology:

- 4 sockets
- 18 physical cores/socket
- 72 physical cores total
- 144 logical CPUs with SMT
- ~503 GiB RAM total
- ~128 GiB per NUMA node

Physical CPU ranges:

```text
NUMA 0: 0-17
NUMA 1: 18-35
NUMA 2: 36-53
NUMA 3: 54-71
```

For the historical SCI kernel, 18 workers on one socket was fastest:

```text
1 worker   ~334 s
4 workers  ~291 s
8 workers  ~285 s
18 workers ~280 s
36 workers ~295 s
72 workers ~303 s
```

Do **not** assume 18 workers is optimal for new C++/OpenMP/TrimCI kernels. Benchmark materially different kernels with a bounded scaling test.

For Python multiprocessing, normally use:

```bash
OMP_NUM_THREADS=1
MKL_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1
```

Avoid nested oversubscription.

## 3.3 Server archives

Verified B8/B9 archive:

```text
~/quantum_chem/qat_b8_b9_20260821.tar.gz
SHA256:
0b20451961d2be8fd14ad19c3ef2bc13dfc5fad855a3901673d94f16d63f4cd5
```

Verified weekend archive:

```text
~/quantum_chem/weekend_budget_sqd/archive/weekend_1bf0b4d_results.tar.gz
SHA256:
8ab0651896a2848c70c4a35ce566d16d53a1f42c90ac0ce99679be250f27f222
```

Both passed `tar -tzf` readback during consolidation.

---

# 4. Current QAT snapshot and exact Hamiltonians

The weekend campaign froze the QAT repository at:

```text
e4a922f447dbcc10a994a2a2ca8c86cf4a5989e1
```

As of 2026-08-24, the QAT `main` branch was still at this same commit.

All future comparisons must check whether QAT has moved since then.

## 4.1 2Fe–2S live QAT Hamiltonian

System:

```text
2fe_2s_30e_20o
NORB = 20
NELEC = 30
MS2 = 0
Nalpha = 15
Nbeta = 15
```

Live QAT FCIDUMP SHA256:

```text
e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414
```

Important historical B7 FCIDUMP SHA256:

```text
bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7
```

These hashes are **different**.  
Therefore old B7/B8/B9 energies remain scientifically useful historical results but are not automatically comparable to the current live QAT Hamiltonian.

Current frozen QAT reference energies from the audited snapshot:

- HI-VQE quantum/hybrid: `-116.6046821 Eh`
- HCI classical variational: `-116.605425 Eh`

Reported resources:

- HI-VQE: 40 qubits, 312 gates, IBM Heron r2, ~10,240 classical cores.
- HCI: ~4,480 classical cores.

## 4.2 4Fe–4S live QAT Hamiltonian

System:

```text
4fe_4s_54e_36o
NORB = 36
NELEC = 54
MS2 = 0
Nalpha = 27
Nbeta = 27
```

Live QAT FCIDUMP SHA256:

```text
6ab501c86d32d01d2194a7dbc74260483985f803f09bd032375633aef258a3af
```

Historical frozen hash:

```text
4ef1d5750ddd9896bb418c5cec7ce89df4fe6da92c8ff772d4c5e19d06cd0e53
```

These are different.

Current frozen QAT references:

- SQD quantum/hybrid: approximately `-326.913 Eh`
- TrimCI classical 1e4 entry: approximately `-326.913 Eh`
- TrimCI classical 6e7 entry: approximately `-327.175 Eh`

The QAT SQD entry reports a 77-qubit implementation and approximately 3,500 two-qubit gates, with extremely large classical resources.

## 4.3 N₂ live QAT Hamiltonians

All are:

```text
NORB = 28
NELEC = 14
MS2 = 0
Nalpha = 7
Nbeta = 7
```

Frozen live QAT hashes:

| Geometry | Hamiltonian ID | SHA256 |
|---:|---|---|
| 0.80 Å | `n2_0-80_14e_28o` | `b746f4343e5ebd670ea05f7346448bde00e0bc88229e8a280c3dcfe61fb75d54` |
| 0.90 Å | `n2_0-90_14e_28o` | `3c45f4fcfad72abc12c9bc450c880f23287dc714030a01f185c7581d302e61a4` |
| 1.00 Å | `n2_1-00_14e_28o` | `1a5dcc82bb07fce1e4bcd2be8f52dfb6f15ae7e202e6a3b5ca0121012d882525` |
| 1.10 Å | `n2_1-10_14e_28o` | `af0a4908868e1f69bcb552a42065282b014ba51cf28a3a404c94cc06bd8280c0` |
| 1.20 Å | `n2_1-20_14e_28o` | `56d5e824208aca5a665b3e2c2a174653b5fe85237a4ba23863d80f508a61023f` |
| 1.50 Å | `n2_1-50_14e_28o` | `1a9e570dc5b4ceefaac10eca089b4112d225d942052c4722a84481676c17d724` |
| 2.00 Å | `n2_2-00_14e_28o` | `f36afb43835798d38da75cd5fe58b873be3f359861c626a2f3fa20a06d273f2a` |
| 2.50 Å | `n2_2-50_14e_28o` | `373ed359a9f5d5fc040a6ae9ea1fe6b163ac7e26f50d9b1e9ff383ea6a69a88e` |
| 3.00 Å | `n2_3-00_14e_28o` | `ec6ce6eff33f73f521004a919fcbd8e2d38601fa0df44892529ce306a3862d0e` |

At 3.00 Å, frozen QAT references include approximately:

- HI-VQE: `-108.9612287 Eh`
- HCI: `-108.9614962 Eh`

The historical 3.00 Å hash used before the live audit was different; use the live hash above for future QAT claims.

---

# 5. Scientific chronology

# 5.1 Early classical baseline context

Historical 2Fe–2S calculations included:

- RHF: `-116.20581611847058 Eh`
- CCSD: `-116.40570933988958 Eh` — unconverged
- historical Dice/SHCI, ~1.57M determinants: `-116.5277641139 Eh`
- DMRG M=500: `-116.60305698924347 Eh`
- DMRG M=1000: `-116.6051498552224 Eh`

These older calculations may use historical Hamiltonian artifacts. Always check hash compatibility before presenting them against the current QAT snapshot.

The important qualitative lesson is that the 2Fe–2S wavefunction has strong high-rank and mixed-spin content. A simple Gaussian/Givens support distribution was not enough to recover the important correlated support efficiently.

---

# 5.2 B6 — G128 recovery

B6 explored a Dice-guided high-rank G128 sampling route.

Candidate:

```text
dice_path_G128_L2_A0.2
```

Historical source archive:

```text
results/qat_phase_b5_2fe2s/local_sampling/dice_guided_training_path_high_angle_screen_v2.npz
SHA256:
dc10eab91f9a320067723b87208565fb5369ad67a8795c59a48ee5164e4d7eb7
```

Historical G128 recovery:

### K5

```text
final energy:
-116.41886630099515 Eh
```

### K10

```text
energy:
-116.44030825255558 Eh

residual:
~1.90e-13

basis size:
10,000

ordered basis hash:
ee7136f51379df1f90d63800ead9e8ee145102a3e9d435584da8fc1a44e48610
```

### K25

```text
energy:
-116.46150972201595 Eh

residual:
~1.875e-13

basis size:
25,000

basis hash:
fe04c0d83ab24ae8468f1d4dd6514327335fa75684dc91478e87d9bef62f01b1
```

G128 strongly outperformed the older G8/D32 recovery at matched selected-space sizes.

At this point the working hypothesis was that the G128 sampled support might contain unusually useful many-body information.

This hypothesis required strong classical controls.

---

# 5.3 B7 — matched classical falsification controls

B7 asked:

> Does G128 seed/support information outperform matched classical alternatives?

Controls:

- C1 — G8/D32
- C2 — rank + mixed-spin matched random, 10 seeds
- C3 — cheap Hamiltonian/perturbative control
- C4 — strong deterministic ASCI/CIPSI-style control
- C5 — pre-sampling Dice-information attribution control

All matched controls used the same downstream selected-space recovery contract wherever applicable.

## C1

K10:

```text
-116.41278547061066 Eh
```

G128 remained ~27.52 mHa better.

## C2

Ten preregistered random seeds.

Mean:

```text
-116.412616868162729 Eh
```

Best:

```text
-116.412677418499882 Eh
```

None came within 10 mHa of G128.

Conclusion:

> Matching only rank/mixed-spin histograms does not reproduce G128. Determinant identity/connectivity matters.

## C3

K10:

```text
-116.41308544710203 Eh
```

Still ~27.22 mHa above G128.

## C4 — strong ASCI/CIPSI-style control

C4 source generation used a deterministic multireference perturbative selection score:

```text
|Σ_i H_ai c_i| / max(|E - H_aa|, ε)
```

with a 500-determinant frozen source.

C4 K500 source:

```text
energy:
-116.36873118051315 Eh

residual:
9.279040536547766e-14

ordered basis hash:
b5bcfc0ba630e264af81dfc1584293288e38d562902b504fe50990392fc5e759
```

Independent dense replay:

```text
-116.36873118051325 Eh
```

Agreement was ~1e-13.

C4 source overlap with G128:

```text
11 / 500
Jaccard ~0.01112
```

C4 source composition:

```text
rank 0 = 1
rank 1 = 31
rank 2 = 302
rank 3 = 113
rank >=4 = 53

rank >=3 = 166 / 500
mixed-spin = 382 / 500
```

G128 source was much more high-rank/mixed-spin.

C4 K10:

```text
-116.41294421006539 Eh
```

residual:

```text
1.6350522398130882e-13
```

basis:

```text
10,000
```

G128 remained ~27.364 mHa better.

Important finding:

> C4 had a dramatically better K500 variational energy than G128, yet much worse K10 recovery. Initial source energy alone does not determine downstream utility.

This was strong evidence that source identity/connectivity mattered.

However, C4 did not yet answer whether the advantage was quantum/sampling-derived, because G128 itself used classical Dice/training information.

---

# 5.4 B7 C5 — decisive attribution falsification

C5 was deliberately constructed from only legitimate **pre-sampling Dice/training information**.

C5 source:

```text
C5_DICE_TRAINING_ATTRIBUTION
```

C5 K500:

```text
-116.32135826304103 Eh
```

C5 K10:

```text
-116.442601571925 Eh
```

Residual:

```text
1.4091153230700649e-13
```

Frozen G128 K10:

```text
-116.44030825255558 Eh
```

Difference:

```text
Delta5 = -2.29331936941435 mHa
```

Because lower energy is better, C5 **beat G128 by ~2.29 mHa**.

C5–G128 source overlap:

```text
57 / 500
Jaccard:
0.060445387062566275
```

Thus C5 did not simply copy G128 sampled support.

The preregistered stopping rule classified this as CASE 1.

Final B7 status:

```text
CLOSED_NOT_SUPPORTED
```

Interpretation:

> The hypothesis that G128 contained determinant information unavailable from the legitimate pre-sampling classical Dice information was not supported.

This is a frozen negative result.

Consequences:

```text
C5 K25: forbidden
C6: forbidden
G128 K50 under old B7 logic: forbidden
B7 reopening: NO-GO
```

No QPU, emulator, or provider resource was used.

---

# 5.5 B8 — mechanism analysis

B8 asked why G128 and C5 outperformed C1–C4.

Key overlap results:

```text
C5/G128 source overlap:
57 / 500

C5/G128 final K10 overlap:
8,390 / 10,000

top-1000 |coefficient| support overlap:
927 / 1000

G128 K25 contains:
9,933 / 10,000 of the C5 K10 determinants
```

This is a major scientific finding.

Interpretation:

> C5 and G128 begin from very different 500-determinant sources but converge toward almost the same productive determinant basin.

B8 also found heavy-tailed source utility.

For C5:

```text
top 10 non-HF parents:
~51.96% of non-HF PT-like utility

top 100:
~84.75%
```

Rank/productivity and mixed-spin relationships existed but were not universal enough to become a simple deterministic selection rule.

C4's failure was interpreted as:

> strong immediate source variational quality but weak access to the productive long-range descendant basin.

---

# 5.6 B9 — productivity-aware protected-parent recovery

B9 attempted to exploit the B8 mechanism directly.

The primary method protected high-utility C5 source parents while using a multireference numerator:

```text
g_a = Σ_i H_ai c_i
```

alongside the standard connected selected-space recovery.

B9 K10:

```text
-116.442601571925 Eh
```

This is **exactly equal** to C5 K10.

Gain:

```text
0.0 mHa
```

The preregistered gate therefore stopped the algorithm.

Final decisions:

```text
B9 primary: STOP
B9 K25: not authorized
B9 K50: forbidden
```

Important lesson:

> B8's productivity structure is explanatory, but protecting those parents did not create a better selected space. Seed/selector engineering inside the same representation appears exhausted.

---

# 5.7 Weekend Budget-SQD discovery campaign

The weekend campaign broadened the search beyond B7–B9.

It audited:

- live QAT inputs and baselines,
- TrimCI,
- Core-Optimized Orbitals (COO),
- ph-AFQMC-SQD literature,
- ML/generative selected-CI literature,
- QSCI/SQD-related architectures,
- RA-BSQD design.

It also ran bounded classical pilots on live-QAT FCIDUMPs.

Official TrimCI repository:

```text
https://github.com/hao-zhang-quantum/TrimCI
```

Pinned upstream commit:

```text
438dafd51c1680a67cdcf85f2dd96497e004540a
```

## Important correction

The weekend runner used:

```python
enable_phase1 = False
enable_phase2 = False
orbopt_cycles = 1
```

Therefore the weekend "COO" results are **not full COO calculations**.

Correct terminology:

```text
bounded TrimCI Phase-0 + orbital-optimization pilot
```

They are not:

```text
full three-phase COO reproduction
```

## TrimCI supplied-reference reproduction

The bounded supplied reference missed by approximately:

```text
404.6 mHa
```

Status:

```text
REPRODUCTION_FAILED /
NOT_VALIDATED_AGAINST_SUPPLIED_REFERENCE
```

Therefore the weekend target-system pilots are exploratory integration results, not validated reproductions of the full published TrimCI/COO methodology.

---

# 6. Weekend exploratory numerical results

## 6.1 2Fe–2S live Hamiltonian

TrimCI Phase-0 K10:

```text
-116.352550 Eh
```

Bounded Phase-0 + OrbOpt K10:

```text
-116.511617153267 Eh
```

Bounded Phase-0 + OrbOpt K50:

```text
-116.52766829291882 Eh
reported determinants:
53,158
```

Frozen QAT quantum/hybrid target:

```text
-116.6046821 Eh
```

Remaining gap of the best exploratory pilot:

```text
~77.0 mHa
```

The orbital-optimization effect between the bounded K10 Phase-0 and OrbOpt run was very large, roughly ~159 mHa.

This is one of the strongest positive findings in the entire project.

## 6.2 N₂

Representative Phase-0 K10 pilots:

```text
1.10 Å:
-108.53495673947693 Eh

1.50 Å:
-108.85648028252382 Eh

3.00 Å:
-108.9187268911662 Eh
```

At 3.00 Å, the QAT HI-VQE reference is approximately:

```text
-108.9612287 Eh
```

Gap:

```text
~42.5 mHa
```

### N₂ K50 correction

An N₂ 3.00 Å K50 attempt was originally stopped after observing an intermediate energy less favorable than the independent K10 result.

That stop was based on an invalid assumption that the K10 and K50 spaces were nested.

They were generated independently.

Therefore:

```text
S_K10 ⊄ S_K50
```

and Rayleigh-Ritz monotonicity between the two independent spaces is not required.

Correct status:

```text
ABORTED_BY_INVALID_NON_NESTED_GATE
```

This is **not** a scientific monotonicity failure.

No cleanup rerun was performed.

## 6.3 4Fe–4S

TrimCI Phase-0 K10:

```text
-325.85931032257514 Eh
```

TrimCI Phase-0 K50:

```text
-326.37548838024105 Eh
```

Bounded Phase-0 + OrbOpt K10:

```text
-326.70390839715253 Eh
```

Bounded Phase-0 + OrbOpt K50:

```text
-326.78602425014503 Eh
reported determinants:
53,158
```

Frozen QAT SQD target:

```text
~ -326.913 Eh
```

Remaining gap:

```text
~127 mHa
```

Official QAT TrimCI around 1e4 determinants already reaches approximately:

```text
-326.913 Eh
```

This discrepancy is itself evidence that the weekend bounded Phase-0 runner is not reproducing the full TrimCI algorithm.

---

# 7. Important artifact limitation from the weekend campaign

The upstream TrimCI `Result.energy` is documented as a variational total energy.

However, the weekend wrapper stored only summary JSON fields and did **not** persist the full determinant/coefficient wavefunction.

As a result:

- current weekend energies are **upstream-reported variational energies**;
- they are **not yet independently replayed project-side Rayleigh energies**;
- the exact selected determinant list and coefficient vector needed for downstream Budget-SQD residual experiments were not preserved in the tracked weekend artifact.

Therefore the next proper TrimCI/COO campaign must persist:

```text
determinant list
coefficients
orbital rotation
final h1
final eri
FCIDUMP/input hash
algorithm config
random seed(s)
checkpoint metadata
variational energy
independent replay energy
residual
basis hash
```

---

# 8. What is now scientifically NO-GO

Future sessions should treat these as closed unless a genuinely new scientific mechanism changes the problem.

| Route / claim | Status | Why |
|---|---|---|
| G128 as evidence of uniquely quantum determinant discovery | **NO-GO** | C5 pre-sampling classical attribution control beat G128 |
| Reopen B7 | **NO-GO** | B7 permanently closed `CLOSED_NOT_SUPPORTED` |
| C6 or more matched seed controls | **NO-GO** | attribution question already answered |
| C5 K25 | **NO-GO** | forbidden by preregistered CASE 1 stopping rule |
| Blind G128 K50 | **NO-GO** | old recovery path not justified |
| More rank/mixed-spin matched random controls | **NO-GO** | C2 already falsified histogram-only explanation |
| More C4-like seed engineering | **NO-GO** | strong ASCI/CIPSI source already tested |
| More B9 protected-parent variants without a new mechanism | **NO-GO** | B9 gave 0.0 mHa improvement |
| More `EN_TOP_B` seed tinkering | **NO-GO** | B8 showed convergence to common basin |
| Blind K scaling because current error is large | **NO-GO** | promotion logic explicitly fixed |
| Calling weekend OrbOpt results "full COO" | **NO-GO claim** | Phase 1/2 disabled |
| Calling weekend energies independently certified | **NO-GO claim** | wavefunction not persisted/replayed |
| AFQMC energy as final QAT answer | **NO-GO** | ph-AFQMC is not guaranteed variational |
| Compare historical B7 Hamiltonian against current live QAT without hash match | **NO-GO** | live FCIDUMPs changed |
| Immediate Helios/QPU campaign | **NO-GO now** | no certified compact core/circuit/cost model/matched residual control |
| Large ML campaign before certified wavefunction dataset exists | **HOLD** | train only after correct compact-state artifacts exist |

---

# 9. Main scientific conclusion so far

The project tested several hypotheses in sequence.

### Hypothesis A

```text
A clever G128 / quantum-like determinant seed is intrinsically better.
```

Result:

```text
Not supported.
```

C5 classical pre-sampling information slightly beat G128.

### Hypothesis B

```text
The key advantage is rank/mixed-spin distribution.
```

Result:

```text
Not sufficient.
```

C2 matched those structural statistics but collapsed to the ordinary C1-like basin.

### Hypothesis C

```text
A stronger classical SCI source should reproduce G128.
```

Result:

```text
Not by source quality alone.
```

C4 had much better K500 energy but much worse K10 recovery.

### Hypothesis D

```text
Protecting high-productivity parents should improve recovery.
```

Result:

```text
No.
```

B9 reproduced exactly the C5 K10 energy and basis behavior.

### Hypothesis E

```text
The one-particle/orbital representation may be the real compactness bottleneck.
```

Current evidence:

```text
Strongly plausible.
```

The first intervention that changed energy by a very large amount after B9 was orbital optimization.

Therefore the present working hypothesis is:

> **Representation/orbital compactness is a much larger lever than further seed-selection engineering.**

---

# 10. Priority next program

The next scientific task should be:

# Full official TrimCI + full three-phase COO reproduction and independent certification

This is Priority 1.

Do not begin with QPU work.

## 10.1 Why

The weekend runner only exercised a bounded Phase-0 path, yet orbital optimization already produced very large gains.

The official TrimCI/COO methodology includes:

```text
Phase 0:
core discovery + orbital optimization

Phase 1:
selected-space expansion + continued orbital refinement

Phase 2:
final frozen-orbital expansion
```

Our current results do not test Phase 1 or Phase 2.

The 4Fe–4S QAT discrepancy is particularly informative:

```text
official TrimCI ~1e4:
~ -326.913 Eh

our bounded Phase-0 + OrbOpt ~5.3e4:
~ -326.786 Eh
```

A correctly reproduced full TrimCI/COO calculation is therefore the strongest unresolved lead.

---

# 11. Recommended next experimental protocol

## Stage A — integration validation

1. Create a short-lived branch from `development`, e.g.:

```text
experiment/full-trimci-coo
```

2. Use a fresh clean HPC execution clone.
3. Pin the exact official TrimCI commit.
4. Reproduce an upstream supplied/reference example first.
5. Do not proceed to QAT claims until reproduction agrees within a predefined tolerance.

Persist:

- exact upstream commit,
- environment lock,
- compiler/toolchain,
- seed,
- all three phase configs,
- timing,
- checkpoint/restart behavior.

## Stage B — wavefunction persistence

For every promoted run save:

```text
determinants
coefficients
orbital rotation U
final h1
final eri
nuclear/core energy
selected-space hash
coefficient hash
input FCIDUMP hash
```

No result should be promoted without these artifacts.

## Stage C — independent Rayleigh replay

Using project-side Slater–Condon code, recompute:

\[
E_{\mathrm{replay}}
=
\frac{c^\dagger H c}{c^\dagger c}.
\]

Require:

```text
correct Nalpha/Nbeta
unique determinants
normalized coefficient vector
small residual
project replay ≈ upstream variational energy
```

Target agreement:

```text
~1e-8 Eh or better
```

where numerically practical.

## Stage D — target order

Recommended order:

1. 4Fe–4S reproduction target, because QAT already contains official TrimCI entries.
2. 2Fe–2S, because it is the most practical 40-qubit Budget-SQD algorithm-development target.
3. N₂ representative geometries.
4. Full N₂ curve only after the method is validated.

## Stage E — bounded determinant ladder

Use a scientific promotion ladder such as:

```text
10k
50k
200k
1M
```

but do not automatically run all four.

At each step ask:

```text
What was the incremental energy gain?
What is the late-stage slope?
What is the wall/memory cost?
Does the next run answer a specific question?
```

A large absolute remaining error is not itself a reason to scale.

---

# 12. AFQMC-SQD — secondary diagnostic lane

After a certified compact COO/TrimCI state exists, ph-AFQMC-SQD becomes scientifically useful.

Purpose:

- diagnose missing correlation,
- measure trial-wavefunction quality,
- inspect 1-RDM/natural occupations,
- assess whether a compact selected state contains the right physics,
- possibly guide better orbital or residual-selection design.

It must remain explicitly:

```text
NONVARIATIONAL / DIAGNOSTIC
```

Do not submit AFQMC energy as the final QAT upper bound.

Relevant literature already includes N₂ and a model [2Fe–2S] (30e,20o) setting, which makes this lane unusually relevant to the project.

Promotion condition:

> first obtain a certified explicit variational trial state.

---

# 13. ML lane

ML should be used only where it solves a clearly identified bottleneck.

Potential useful roles:

- determinant learning-to-rank,
- autoregressive candidate proposal,
- generative amplification of sparse sampled support,
- candidate-generation acceleration,
- geometry transfer across N₂,
- residual-support modeling.

Not allowed:

- ML model as final energy oracle,
- training leakage from evaluation determinants,
- uncontrolled hyperparameter search,
- using QAT target energy as a tuning oracle.

The correct architecture is:

```text
ML proposes/ranks candidates
        ↓
exact physics validates/filters
        ↓
exact projected Hamiltonian diagonalization
        ↓
variational energy
```

### Suggested order

1. Reproduce a small RCI-style ranker on N₂ after certified SCI/COO data exist.
2. Use fixed train/validation geometries.
3. Measure:
   - recall of eventual important determinants,
   - energy at fixed selected-space K,
   - candidate-generation speed,
   - duplicate rate,
   - particle/spin validity.
4. Only then consider 2Fe–2S / 4Fe–4S.
5. PIGen-style generative amplification is a later hybrid candidate.

---

# 14. Residual-Active Budget-SQD (RA-BSQD)

The future quantum architecture should not ask the QPU to rediscover the classical core.

Let the frozen classical state be:

\[
|\Psi_C\rangle
=
\sum_{i\in C} c_i |D_i\rangle.
\]

For an external determinant \(a\), define a multireference coupling:

\[
g_a
=
\sum_{i\in C} H_{ai} c_i.
\]

A PT-like utility may be defined as:

\[
U_a
=
\frac{|g_a|^2}
{\max(|E_C-H_{aa}|,\epsilon)}.
\]

A future classical coverage score \(p_C(a)\) may quantify how well the classical proposer already covers determinant \(a\).

A residual score may take a form such as:

\[
R_a
=
U_a[1-p_C(a)]^\gamma,
\]

but this exact formula is **not yet frozen**.

Conceptual rule:

> quantum resources should target regions that are physically important and poorly covered by the strong classical proposal.

For a QPU sample set \(Q_B\) from \(B\) shots:

\[
Q_B^{\mathrm{novel}}
=
Q_B\setminus C.
\]

Measure:

\[
\mathrm{Novelty}(B)
=
\frac{|Q_B\setminus C|}{|Q_B|},
\]

but novelty alone is not enough.

The important metric is the incremental variational improvement:

\[
\Delta E_Q(B)
=
E(C\cup Q_B)-E(C).
\]

Lower is better.

Budget efficiency:

\[
\eta_{\mathrm{shot}}
=
-\Delta E_Q / B,
\]

and later:

\[
\eta_{\mathrm{HQC}}
=
-\Delta E_Q / \mathrm{HQC}.
\]

Future quantum utility counts only if it beats a matched classical residual proposer at the same budget.

---

# 15. Future hardware success criteria

The eventual project should distinguish three levels of success.

## Level A — energy success

For each system:

\[
E_{\mathrm{hybrid}}
<
E_{\mathrm{QAT,quantum/hybrid}}.
\]

## Level B — genuine quantum incremental utility

Freeze the classical core **before** observing quantum data.

Require:

\[
E(C\cup Q)
<
E(C)
\]

and require the improvement to exceed a matched classical residual-sampling control.

## Level C — Budget-SQD resource advantage

Report:

```text
mHa gained / shot
mHa gained / HQC
mHa gained / CPU-hour
determinants added / shot
useful PT utility / shot
```

The strongest eventual claim is not merely lower energy.

It is:

> A small trapped-ion measurement budget plus modest HPC produced a variational result competitive with or better than a prior workflow that required dramatically larger quantum/classical resources.

---

# 16. System roles going forward

| System | Role | Current state | Recommended next use |
|---|---|---|---|
| **2Fe–2S** | Primary algorithm-development target | best exploratory OrbOpt gap ~77 mHa to QAT hybrid | Full COO; if gap falls to ~20–30 mHa, residual SQD becomes credible |
| **N₂** | Generalization and correlation-regime benchmark | 3.00 Å gap ~42.5 mHa; full curve available | validate on 3 geometries, then all 9 |
| **4Fe–4S** | Scale/stress test and strongest TrimCI reproduction target | our pilot ~127 mHa above QAT SQD; official TrimCI already much better | reproduce official TrimCI first; use for compact-core stress test |

Do not launch three large campaigns simultaneously before the full TrimCI/COO implementation is validated.

---

# 17. Quantum hardware status

Current status:

```text
QPU: HOLD
Helios-1E: HOLD
Helios-1 physical: HOLD
provider calls: 0
emulator HQCs: 0
physical HQCs: 0
```

No current result justifies hardware execution.

A future hardware sequence must be:

```text
certified classical compact core
        ↓
freeze residual-sampling algorithm
        ↓
freeze explicit circuit
        ↓
syntax checker
        ↓
HQC cost estimate
        ↓
final verification
        ↓
Helios-1E
        ↓
emulator analysis
        ↓
final verification
        ↓
small physical sentinel
        ↓
incremental-utility analysis
        ↓
only then staged physical campaign
```

No emulator samples may be mixed into a physical certificate.

Raw provider artifacts must be preserved.

---

# 18. Future quantum circuit design principles

Current conceptual design target:

- number-conserving residual sampler,
- all-to-all connectivity exploited where useful,
- computational-basis samples,
- exact particle-number/spin recovery,
- classical compact core frozen before sampling,
- shot ladder likely beginning around:

```text
100
250
500
1000
```

but this ladder must be costed in HQCs before use.

A quantum circuit is not promoted merely because it fits in the qubit count.

It must have:

- explicit scientific role,
- measured classical residual baseline,
- compiled gate count,
- depth,
- parameter count,
- syntax-check result,
- HQC cost estimate,
- fixed success metric.

---

# 19. Alternative quantum architectures worth monitoring

These are not immediate execution targets.

## QSCI / SQD

Useful as the base selected-subspace framework, but raw sampling overlap is not enough.

## QSCI-CMP / chemically motivated preselection

Conceptually aligned with Budget-SQD:

```text
classically preselect obvious support
use quantum resources on residual support
```

This is highly relevant to RA-BSQD.

## PIGen-SQD

Potential architecture:

```text
quantum sparse samples
→ generative amplification
→ physics-informed screening
→ exact variational solve
```

Promising after a certified core exists.

## SKQD / sample-based Krylov

Potentially accesses support not reachable by a single static sampling distribution.

Concern:

- circuit depth,
- HQC cost,
- time-evolution overhead.

Treat as secondary if static residual sampling fails.

## QSHCI

Interesting quantum-selected-HCI concept, but literature already indicates ordinary quantum-selection may not beat strong classical HCI without additional machinery.

Treat as a secondary architecture rather than immediate primary path.

---

# 20. Main promotion gate

Work should move from `development` to `main` only when all applicable items are satisfied:

1. Exact input hashes frozen.
2. Execution commit frozen.
3. Environment recorded.
4. Important artifacts persisted.
5. Wavefunction data persisted when needed.
6. Independent scientific replay performed.
7. Numerical validation passed.
8. Tests pass in the declared environment.
9. Environment failures separated from scientific failures.
10. Interpretation is scientifically correct.
11. Variational/nonvariational labels are correct.
12. Resource ledger complete.
13. Provenance has no unresolved ambiguity.
14. Documentation complete.
15. Result is scientifically worth stabilizing.

Important negative results may be promoted if they establish a final reproducible conclusion.

Exploratory partial integrations stay on `development`.

---

# 21. Git / provenance execution model

Development authority:

```text
LOCAL WINDOWS
```

Shared canonical history:

```text
GITHUB
```

Execution and large artifact store:

```text
HPC
```

Required future workflow:

```text
LOCAL:
edit
test
commit
push

HPC:
fetch exact SHA
checkout detached or clean execution branch
preflight
run
checkpoint
archive
hash

LOCAL:
copy compact results
verify hashes
analyze
commit
push
```

Do not develop scientific source code independently on HPC.

For a scientific production run use an exact execution SHA.

Prefer the pattern:

```text
execution commit
        ↓
metadata/handoff commit
        ↓
HPC executes exact execution commit
        ↓
result commit
```

Never amend a production execution commit after results exist.

---

# 22. Server safety rules

On the historical HPC worktree, do not use:

```bash
git clean -fd
git reset --hard
rm -rf <unknown scientific directories>
```

because untracked scientific outputs are preservation-sensitive.

Before every long run record:

```text
execution SHA
command
start time
PID
CPU affinity
NUMA policy
thread count
input hashes
output paths
checkpoint path
log path
```

Use `nohup` for long jobs.

Do not restart a job merely because stdout is buffered.

Check:

```text
process state
CPU use
RSS
checkpoint timestamp
result timestamp
logs
```

If a process disappears, inspect outputs before deciding it failed.

Resume only from provenance-valid checkpoints.

---

# 23. Current test state after consolidation

Focused cleanup/weekend tests:

```text
7 passed
```

WSL full suite:

```text
147 passed
2 failed
19 deselected
```

The two failures were classified as environment-dependent mounted-Windows subprocess/path failures rather than scientific validation failures.

The local WSL `.venv-qtm` environment contains:

```text
PySCF 2.14.0
```

Native Windows collection does not have all chemistry dependencies.

Future reports must not call the full suite "green" when dependencies are missing; classify failures as:

```text
PASS
FAIL_SCIENTIFIC
FAIL_ENVIRONMENT
FAIL_PREEXISTING
```

---

# 24. Current technical debt / unresolved items

Priority order:

## P0 — must resolve before serious new science

- Full official TrimCI reproduction.
- Full three-phase COO execution.
- Persist full determinant/coefficient wavefunctions.
- Independent project-side Rayleigh replay.
- Validate orbital rotations and transformed integrals.
- Confirm final variational energies on live QAT FCIDUMPs.

## P1 — after P0

- Correct N₂ K50 experiment under valid semantics.
- Build robust full N₂ curve pipeline.
- Benchmark full TrimCI/COO HPC scaling.
- Create compact-core comparison tables across all three systems.

## P2 — diagnostic/algorithmic

- ph-AFQMC-SQD diagnostic using certified selected-state trials.
- RCI/learning-to-rank proposal pilot.
- autoregressive/generative proposal pilot.
- PIGen-style amplification prototype.

## P3 — quantum design

- freeze RA-BSQD residual objective,
- build explicit circuit,
- syntax-check,
- estimate HQCs,
- create matched classical residual sampler,
- run emulator only after final verification.

---

# 25. Recommended immediate next task

The next new chat should **not** ask:

```text
Can we make G128 better?
Can we try another C5/C6?
Can we increase K?
Can we run Helios now?
```

Instead it should ask:

> Can we correctly reproduce the full official TrimCI/COO three-phase workflow on a known reference, preserve the explicit wavefunction/orbital artifacts, independently replay the variational energy, and then apply the validated method to the live QAT 4Fe–4S and 2Fe–2S Hamiltonians?

Suggested initial branch:

```text
experiment/full-trimci-coo
```

Suggested first deliverables:

```text
docs/full_trimci_coo/REPRODUCTION_PROTOCOL.md
results/full_trimci_coo/UPSTREAM_REPRODUCTION.json
results/full_trimci_coo/UPSTREAM_REPRODUCTION_WAVEFUNCTION.npz
results/full_trimci_coo/INDEPENDENT_REPLAY.json
```

Only after the upstream reproduction passes should target-system runs begin.

---

# 26. Decision tree for the next phase

```text
FULL TRIMCI/COO REPRODUCTION
        |
        |-- reproduction fails
        |       |
        |       └── diagnose implementation / upstream convention
        |           NO QPU
        |
        └── reproduction passes
                |
                v
        LIVE-QAT 4Fe4S + 2Fe2S
                |
                |-- compactness improvement < 5–10 mHa
                |       |
                |       └── deprioritize COO as route to Budget-SQD
                |
                |-- improvement 10–30 mHa
                |       |
                |       └── one justified scale extension
                |
                └── improvement >30 mHa
                        |
                        v
                certify compact core
                        |
                        v
                AFQMC diagnostic + ML proposal analysis
                        |
                        v
                residual quantum design
                        |
                        v
                syntax / HQC gate
                        |
                        v
                emulator
                        |
                        v
                physical sentinel
```

The exact promotion thresholds should be frozen before production results are observed.

---

# 27. Scientific claim discipline

Allowed based on current evidence:

> G128-seeded recovery substantially outperformed several obvious matched classical controls, but a stronger pre-sampling Dice-information attribution control slightly outperformed G128.

Allowed:

> Different G128/C5 source spaces converged strongly to a common productive K10 basin.

Allowed:

> A productivity-aware protected-parent B9 method did not improve over C5.

Allowed:

> Bounded Phase-0 orbital optimization produced large exploratory energy improvements, indicating that orbital representation is an important compactness lever.

Not allowed:

```text
quantum advantage
hardware advantage
QAT record
quantum sampling discovered uniquely inaccessible support
full COO reproduced
weekend energies independently certified
```

until the corresponding evidence exists.

---

# 28. Core takeaways for a future researcher

If only ten points are remembered, remember these:

1. **B7 falsified the strong G128 quantum-support attribution story.**
2. **C5 classical pre-sampling information beat G128 by ~2.29 mHa at K10.**
3. **C5 and G128 converge to essentially the same K10 basin despite different K500 sources.**
4. **B9 productivity-aware recovery gave exactly 0.0 mHa improvement.**
5. **Further seed-selection engineering in the same representation is a NO-GO.**
6. **Orbital optimization was the first intervention to create a very large new energy gain.**
7. **Weekend "COO" was only bounded Phase-0 + one OrbOpt cycle, not full COO.**
8. **Weekend wavefunctions were not persisted, so those energies are not independently replayed yet.**
9. **The immediate task is full official TrimCI/COO reproduction + explicit wavefunction persistence + independent Rayleigh certification.**
10. **The eventual quantum role is residual discovery beyond a strong frozen classical core, not rediscovery of the core.**

---

# 29. Canonical project status

```text
Repository:
CLEANLY CONSOLIDATED

Long-lived branches:
main
development
autosqd

Active research branch:
development

B7:
CLOSED_NOT_SUPPORTED

B8:
COMPLETE

B9:
COMPLETE / PRIMARY STOPPED

Weekend campaign:
COMPLETE / NO HARDWARE CANDIDATE

TrimCI full reproduction:
UNRESOLVED

Full COO:
NOT YET IMPLEMENTED

Independent weekend energy replay:
NOT DONE

AFQMC-SQD:
DIAGNOSTIC / NOT RUN

ML proposal:
HOLD / NOT RUN

RA-BSQD:
DESIGN CONCEPT

QPU:
HOLD

Helios-1E:
HOLD

Physical Helios:
HOLD

Provider calls:
0

Emulator HQC:
0

Physical HQC:
0
```

---

# 30. Recommended source files to read next

A new session should inspect, in roughly this order:

```text
docs/repository/RESEARCH_STATUS.md
docs/repository/BRANCHING_POLICY.md
docs/repository/MAIN_PROMOTION_GATE.md
docs/repository/HPC_STATE.md

docs/qat_phase_b7/B7_FINAL_CLOSEOUT.md
docs/qat_phase_b9/B8_B9_FINAL_REPORT.md

docs/weekend_budget_sqd/WEEKEND_FINAL_REPORT.md
docs/weekend_budget_sqd/TRIMCI_COO_AUDIT.md
docs/weekend_budget_sqd/LITERATURE_REVIEW.md
docs/weekend_budget_sqd/RA_BSQD_DESIGN.md

results/weekend_budget_sqd/HAMILTONIAN_MANIFEST.json
results/weekend_budget_sqd/QAT_BASELINES.json
results/weekend_budget_sqd/WEEKEND_FINAL_DECISION.json
```

For historical exact states, use the annotated tags rather than resurrecting old research branches.

---

# 31. Final strategic statement

The project should no longer be framed as:

> "Can a clever quantum-like seed beat classical selected CI?"

That question was tested and the strongest attribution version was not supported.

The stronger project is now:

> **Can we construct a highly compact, independently certified classical representation of strongly correlated QAT chemistry and use a very small trapped-ion measurement budget only for residual many-body information that remains expensive to generate classically?**

That formulation is:

- more falsifiable,
- more resource-aware,
- more compatible with real near-term hardware,
- more defensible against strong classical controls,
- and much closer to the original Budget-SQD goal.

The next scientific milestone is therefore not a hardware run.

It is:

```text
FULL THREE-PHASE TRIMCI/COO
+
WAVEFUNCTION PERSISTENCE
+
INDEPENDENT RAYLEIGH CERTIFICATION
+
LIVE-QAT VALIDATION
```

Everything quantum should remain HOLD until that foundation exists.

---

**End of canonical handoff.**
