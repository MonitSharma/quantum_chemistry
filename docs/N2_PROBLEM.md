# The N₂ problem — reference

What the tracker's N₂ benchmark actually is, why it is hard, and what the numbers mean.
This is the stable reference document; the moving parts live in `N2_CAMPAIGN.md`.

---

## 1. Why N₂ is the right training problem

N₂ contains the essential difficulty of quantum chemistry — electron correlation — without
the extra complications of transition-metal spin coupling that make the iron-sulfur clusters
hard to debug. One parameter, the bond length R, tunes the system continuously from
weakly correlated (near equilibrium) to strongly correlated (dissociated). That makes it a
controlled test bed: if a method fails, R tells you *where* on the correlation axis it failed.

The Anderson impurity model is parked for later. It is the third problem in our sequence,
and the relevant circuit work (dynamic, symmetry-preserving, hardware-adaptable circuits for
states and correlators of the Anderson model) was published in *Physical Review Research*,
May 2025 — see `PhysRevResearch.7.023186`.

---

## 2. The physical system

An N atom has 7 electrons, so N₂ has 14. The two atoms form a triple bond, N≡N.

The tracker does not ask for nuclear dynamics. It fixes the internuclear distance R and asks
for the lowest electronic energy at that R. Repeating over R gives the potential-energy curve
R ↦ E₀(R).

Nine geometries are supplied:

    R = 0.8, 0.9, 1.0, 1.1, 1.2, 1.5, 2.0, 2.5, 3.0  Angstrom

Each is formally a separate benchmark instance.

| Bond length | Physical regime |
|---|---|
| 0.8 Å | compressed past equilibrium; repulsion dominates |
| 0.9–1.2 Å | near equilibrium |
| 1.5 Å | bond stretching significantly |
| 2.0 Å | strong bond breaking |
| 2.5–3.0 Å | nearly separated atoms |

The curve minimum gives the preferred bond length. The difference between the minimum and
the large-R plateau relates to the bond strength.

---

## 3. What (14e, 28o) means

14 active electrons in 28 active spatial orbitals. Each spatial orbital holds two spin
states, so 28 spatial orbitals → 56 spin-orbitals → **56 qubits** under a direct
fermion-to-qubit mapping. That is why the tracker's N₂ hardware entry reports 56 qubits.

An orbital is not a path an electron follows. It is a spatial function describing where an
electron may be found. The 28 orbitals differ in shape, energy, symmetry, bonding character,
and location; some are bonding, some antibonding, the rest higher virtuals.

---

## 4. Determinants, and why the space is enormous

A Slater determinant is one allowed arrangement of electrons among orbitals. For the singlet
we take N_alpha = N_beta = 7. A determinant looks like an occupation pattern:

    Orbital:  1  2  3  4  5  6  7  8 ...
    Alpha:    1  1  1  1  1  1  1  0 ...
    Beta:     1  1  1  1  1  1  1  0 ...

The number of alpha strings is C(28,7) = 1,184,040, and likewise for beta. The full Ms = 0
space is therefore

    C(28,7)^2 = 1,401,950,721,600  ~ 1.4 x 10^12 determinants

matching the tracker metadata.

**Why not 2^56?** An unrestricted 56-qubit state has 2^56 basis states, but almost all have
the wrong electron number. Restricting to N_alpha = N_beta = 7 cuts 2^56 down to ~1.4x10^12 —
far smaller, still far too large to store densely. One real-valued vector of 1.4x10^12
amplitudes needs about **11.2 TB**, before any Hamiltonian workspace.

> **Consequence for our campaign:** exact FCI is impossible for N₂ on any machine we have.
> This is the structural difference from [2Fe-2S], where FCI is 240,374,016 determinants
> (~1.9 GB per vector) and therefore genuinely feasible. For N₂ the reference energy must
> come from extrapolated DMRG or selected CI, never from exact diagonalisation.

---

## 5. The wavefunction and the source of difficulty

The exact active-space state is

    |Psi> = sum_I c_I |D_I>

If one determinant dominates, the problem is easy. If thousands or millions carry weight,
it is strongly correlated. The ground-state energy is E₀ = <Psi₀|H|Psi₀>.

### Dynamic correlation
Electrons avoid each other instantaneously through Coulomb repulsion. Hartree–Fock replaces
this with an average field and so misses it. MP2, coupled cluster, and CISD capture it
reasonably near equilibrium.

### Static (strong) correlation
Several determinants become comparably important. This dominates during bond breaking, and
it is where single-reference methods break down, because their founding assumption — one
dominant determinant — is false. FCI, selected CI, DMRG, multireference CC, and quantum
subspace methods are the responses.

### The two-configuration picture
For a single bonding/antibonding pair (sigma, sigma*):

    near equilibrium:   |Psi> ~ |sigma^2>
    large separation:   |Psi> ~ c1 |sigma^2> + c2 |sigma*^2>

Hartree–Fock keeps only the first, so it cannot dissociate correctly. N₂ is worse than this
illustration because the triple bond involves several bonding/antibonding pairs at once.

---

## 6. What is in the FCIDUMP

For each R the tracker supplies one- and two-electron integrals defining

    H = E_core + sum_pq h_pq a_p^dag a_q
              + (1/2) sum_pqrs h_pqrs a_p^dag a_q^dag a_s a_r

The one-electron terms carry kinetic energy, electron–nucleus attraction, and hopping between
orbitals. The two-electron terms carry electron–electron repulsion. Because everyone starts
from the same FCIDUMP, no one needs to regenerate the molecule, basis, or orbitals — the
benchmark is a well-posed mathematical problem shared by all entrants.

Files live at `<HAMILTONIAN_ROOT>/n2_ccpvdz/n2_<R>_14e_28o.fcidump`, nine of them.

---

## 7. What "solving N₂" means

**Individual instance** — the lowest variational energy at one R. This is how the current
tracker submissions are structured.

**Full curve** — all nine energies. Scientifically stronger, because it tests whether a
method behaves consistently across compressed, equilibrium, moderately correlated, strongly
correlated, and dissociated regimes. A method can look excellent at one geometry and fail
elsewhere.

---

## 8. Tracker state and our position (updated 2026-07-24)

The tracker holds nine N₂ Hamiltonians. The tracked quantum submission is for the stretched
R = 3.0 Å instance; HCI is retained here as the stronger classical comparison reference:

| Method | Energy (Ha) | Status |
|---|---:|---|
| HI-VQE on IBM Heron r2 (56 qubits, 440 gates) | −108.9612287 | tracked submission |
| HCI, classical | −108.9614962 | comparison reference |
| Our gaopt DMRG, M=1000, saved 24-sweep state | **−108.961272389335** | variational; strict gate not passed |

HCI is lower than HI-VQE by 0.2675 mHa. Our DMRG is 0.043689 mHa below HI-VQE and
0.223811 mHa above HCI. All three energies are variational bounds, so lower is better.

The 24-sweep result did not meet the repository's three-consecutive-ΔE≤1e−08 Ha criterion,
but its natural orbitals are stable against the earlier 12-sweep run. It is therefore the
classical energy/orbital anchor for sampler development, not a reason to keep increasing M
on the 26 GiB WSL machine. See `N2_CAMPAIGN.md` §0.1 and §8b.

---

## 9. Why R = 3.0 Å matters, and why not to start there

At 3.0 Å the atoms are nearly dissociated. Hartree–Fock is unreliable, many determinants
matter, DMRG needs large bond dimension, selected CI needs many determinants, and quantum
ansätze need real expressibility. It is the sharpest test of genuine multireference physics —
which is exactly why it is a terrible place to begin debugging. A failure there is
consistent with insufficient bond dimension, poor orbital ordering, a bad initial state,
insufficient circuit depth, too few shots, or a weak determinant-recovery step, and the
symptoms do not distinguish them.

**Study order: 1.1 Å first, then 1.5 Å, then 3.0 Å.** Establish that the machinery is correct
where the answer is easy, then walk out along R until it breaks.

---

## 10. Methods in play

| Method | Role | Where it fails |
|---|---|---|
| Hartree–Fock | baseline, initial orbitals, initial state | stretched geometries |
| FCI | exact | impossible here (1.4x10^12 dets, 11 TB) |
| Selected CI (HCI/SHCI) | picks important determinants | needs many dets when strongly correlated |
| DMRG | MPS compression, control parameter M | needs large M and good ordering at large R |
| Coupled cluster | dynamic correlation near equilibrium | dissociation, absent multireference extensions |

For DMRG we studied convergence through E(M) up to M=1000 and diagnostic discarded-weight
fits. M≥1500 does not fit the current WSL memory cap, and the two-point fit is too sensitive
to serve as a reported result. The retained MPS is now used for orbital diagnostics and a
classical determinant-sampling baseline.

---

## 11. The quantum approaches

**Direct VQE** — prepare |Psi(theta)>, minimise E(theta) = <Psi(theta)|H|Psi(theta)>. Hard
because of the measurement cost of many Hamiltonian terms and the optimisation of a
sufficiently expressive circuit.

**SQD** — prepare a state, measure bitstrings, use them to define a determinant subspace
S = {D_1, ..., D_K}, then diagonalise H classically inside S: H_S c = E c. The scientific
question is whether the device finds important determinants more efficiently than classical
sampling or selected-CI heuristics. N₂ lets us ask that as a function of R, as the
determinant distribution broadens.

---

## 12. Questions the finished study should answer

1. **How does classical difficulty scale with R?** Required bond dimension, selected-CI
   determinant count, runtime, memory, discarded weight.
2. **Where does the wavefunction turn multireference?** Natural-orbital occupations, largest
   determinant weight, participation ratio, orbital entanglement.
3. **Can a quantum sampler find useful determinants?** Compare ideal samples, noisy emulator,
   hardware, DMRG samples, HCI-selected determinants, and random valid determinants.
4. **How does energy converge with subspace size?** Plot E(K) − E_ref against K.
5. **Does the quantum method degrade gracefully on dissociation?** Compare R = 1.1, 1.5, 3.0.

---

## 13. Immediate learning sequence

Three concrete objects, before any more large calculations:

1. The molecular-orbital picture of the N₂ triple bond.
2. How one N₂ determinant is represented, both as orbital occupations and as a 56-qubit
   bitstring.
3. Why the Hartree–Fock determinant is adequate near 1.1 Å and fails near 3.0 Å.

That chain connects the chemical picture directly to the FCIDUMP, to DMRG, to HCI, and
eventually to the quantum circuits.
