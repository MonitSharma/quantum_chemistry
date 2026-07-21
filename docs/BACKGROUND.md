# Background — the science and why industry cares

## 1. The problem class: strongly-correlated electronic structure

Most molecules are well-described by a single electronic configuration (one
Slater determinant), and cheap classical methods (DFT, coupled cluster) nail them.
A minority — **open-shell transition-metal complexes** — are not: many
configurations contribute with comparable weight ("**strong static
correlation**"), the mean-field picture collapses, and the cost of an accurate
classical treatment grows combinatorially with the **active space** (the set of
partially-occupied orbitals that must be treated exactly).

These are precisely the systems where a fault-tolerant quantum computer is
expected to help, because the ground state lives in a superposition that a quantum
register represents naturally. Iron-sulfur clusters are the textbook example.

## 2. Iron-sulfur clusters → nitrogenase → fertilizer

- **[2Fe-2S]** and **[4Fe-4S]** cubane clusters are the electron-transfer and
  catalytic cofactors of countless metalloproteins. Their low-energy spectra come
  from antiferromagnetically coupled high-spin Fe centers — a dense ladder of
  near-degenerate spin states that is a nightmare for classical methods.
- They are the stepping stones to **FeMoco**, the active site of **nitrogenase**,
  the enzyme that fixes atmospheric N₂ into ammonia at ambient conditions.
- **The industrial stakes:** the **Haber–Bosch** process makes the world's fertilizer
  and consumes **~1–2% of global energy** and a comparable slice of natural gas.
  Understanding how nitrogenase does the same reaction at room temperature is a
  first-rank target for catalysis and energy. Simulating its electronic structure
  accurately is the canonical "quantum advantage for chemistry" argument (Reiher et
  al., PNAS 2017, put FeMoco at the center of the quantum-chemistry case).

The tracker active spaces here — [2Fe-2S] (30e, 20o) and [4Fe-4S] (54e, 36o) — are
the standard benchmark truncations from Li & Chan (JCTC 2017) and the Sharma/Chan
*Nature Chemistry* 2014 study, built from localized Fe[3d]/S[3p] orbitals with a
BP86/TZP-DKH, sf-X2C treatment.

## 3. Anderson impurity model → correlated materials & batteries

The Anderson impurity model (a few interacting "impurity" orbitals hybridized with
a non-interacting bath) is the fundamental building block of **dynamical mean-field
theory (DMFT)** — the workhorse for **strongly-correlated quantum materials**:

- transition-metal-oxide **battery cathodes** (where Coulomb correlation controls
  voltage and stability),
- **high-Tc superconductors**, Mott insulators, heavy-fermion magnets.

Solving impurity models fast and accurately is the bottleneck inside every DMFT
loop, so a quantum impurity solver has a clear "why industry cares" line — and the
tracker instance (4i, 28b, 32e) has **no classical reference at all**, so we can
provide both the missing anchor and a fresh, materials-flavored narrative.

## 4. The methods

### DMRG (our classical anchor)
The density-matrix renormalization group represents the wavefunction as a
matrix-product state and is the **reference method for iron-sulfur clusters**. It
gives a **strict variational upper bound** with a systematically improvable bond
dimension and a discarded-weight error bar. We compute DMRG with `block2` (SU(2)
spin symmetry, Fiedler orbital reordering). This is what lets us report the quantum
results *with real error bars* instead of hand-waving.

### FCI (exact, where it fits)
Full configuration interaction is exact within the active space. Feasible for the
smaller spaces (N₂ points; borderline for 2Fe-2S at 20 orbitals in 36 GB). Where
available it is the gold-standard anchor.

### SQD (our quantum method)
**Sample-based quantum diagonalization** turns the quantum computer into a smart
*configuration generator*:

1. Prepare an approximate correlated ansatz (LUCJ / cluster-Jastrow, seeded from
   CCSD) on the device.
2. **Measure in the computational basis** → a set of electron configurations
   (bitstrings). Because we use *samples*, not fragile expectation values, the
   method is **robust to hardware noise**.
3. Keep the unique, symmetry-allowed configurations and **classically diagonalize**
   the Hamiltonian in that (small) subspace → an upper-bound energy that improves
   as the sampled subspace grows.

SQD is a natural fit for **Quantinuum Helios**: high two-qubit fidelity means the
samples concentrate on the physically important configurations, and **all-to-all
connectivity** means the correlating entangling gates don't pay a SWAP-routing tax.

### Why all-to-all connectivity is the differentiator
A LUCJ / cluster ansatz needs entangling gates between orbital pairs that are *not*
neighbors on a fixed 2-D chip. On heavy-hex hardware (IBM Heron — where the only
published [4Fe-4S] SQD ran) each such gate is realized by a chain of SWAPs,
inflating the two-qubit-gate count and eroding fidelity. On Helios's trapped-ion
all-to-all fabric the same logical circuit compiles to **dramatically fewer
two-qubit gates**, so the sampled distribution is cleaner at equal ansatz depth.
Quantifying that reduction *is* our hardware-utilization result.

## 5. The honest position (what we claim and what we don't)

- **We do not claim quantum advantage today.** At these active-space sizes,
  DMRG/FCI are still king classically — which is exactly why they make good
  anchors.
- **We claim:** a rigorous, reproducible, **hardware-appropriate** quantum-chemistry
  workflow on scientifically and industrially important strongly-correlated systems,
  with every quantum number validated against an exact/DMRG reference, run on the
  connectivity that suits it, and a **credible, quantified path** to the regime where
  the quantum method wins as Helios scales toward FeMoco-sized active spaces.

Judges reward a defensible, well-anchored result over an overclaim they can
puncture — and the impact story (nitrogen fixation, correlated materials) is the
part most teams cannot make credible.

## References
- Reiher, Wiebe, Svore, Wecker, Troyer, *Elucidating reaction mechanisms on quantum
  computers*, PNAS 114, 7555 (2017) — the FeMoco quantum-advantage case.
- Sharma, Sivalingam, Neese, Chan, *Low-energy spectrum of iron–sulfur clusters…*,
  Nat. Chem. 6, 927 (2014).
- Li, Chan, *Spin-Projected Matrix Product States*, J. Chem. Theory Comput. 13, 2027 (2017).
- Robledo-Moreno et al., *Chemistry beyond exact solutions on a quantum computer*
  (SQD), 2024 — sample-based quantum diagonalization.
- Georges, Kotliar, Krauth, Rozenberg, *Dynamical mean-field theory*, Rev. Mod.
  Phys. 68, 13 (1996) — Anderson impurity / DMFT for materials.
