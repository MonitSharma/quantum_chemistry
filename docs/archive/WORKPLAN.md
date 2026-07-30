# Workplan — Aug → Nov 2026

> **Execution overlay (2026-07-27):** N₂ calibration now precedes the old
> 2Fe-2S-first milestone ordering. Local scaling and the first corrected
> ideal/noisy emulator pair are complete; the remaining N₂ gates are noisy
> replication/shot scaling, 24q/28q MPS smokes and matched classical
> comparisons. Then transfer the frozen methodology—not N₂ numerical
> parameters—to 2Fe-2S, and use that 40q result to select an affordable 4Fe-4S
> sampler. See `GRAND_PROJECT_ROADMAP.md`.

**Fixed dates:** registration closes **20 Aug**; finale **19 Nov** (Singapore).
**Strategy:** validate everything classically first (no HPC needed — laptop-scale),
harden the SQD pipeline on the **Helios-1E emulator**, and spend scarce **Helios
hardware** time only on validated circuits.

## Milestones

| # | Milestone | Target | Definition of done |
|---|-----------|--------|--------------------|
| M0 | Register + team of 3 + Nexus access | by 20 Aug | ✅ team formed, ✅ Nexus connected |
| M1 | Classical anchors | +1–2 wk | DMRG (block2) + FCI for 2Fe-2S; DMRG for 4Fe-4S & Anderson; N₂ curve |
| M2 | SQD pipeline on emulator (2Fe-2S) | +2–3 wk | SQD on Helios-1E within **chemical accuracy** (1.6 mHa) of FCI/DMRG, reproducible |
| M3 | Connectivity study | +3–4 wk | 2q-gate / SWAP count: Helios all-to-all vs heavy-hex mapping, quantified |
| M4 | Scale to 4Fe-4S on emulator | +4–6 wk | SQD on Helios-1E, energy vs DMRG/TrimCI with error bars |
| M5 | Real Helios hardware run | finalist phase | ≥1 iron-sulfur SQD run on hardware, honest resource/fidelity report |
| M6 | Submission + talk | by 19 Nov | repo + slides: impact-led, every number anchored, path stated |

## Phase breakdown

### Phase A — Classical validation (weeks 1–2, laptop only)
- [ ] 2Fe-2S: DMRG (done, E_var −116.60548) + **pyscf FCI** cross-check (borderline
      in 36 GB — attempt with symmetry; else HCI/DMRG anchor stands).
- [ ] 4Fe-4S: DMRG to the highest feasible bond dimension (checkpointed); compare to
      TrimCI −327.175 and the SQD −326.913 entry.
- [ ] Anderson: DMRG (chain/star ordering) — provide the missing classical reference.
- [ ] N₂: 9-point DMRG dissociation curve (+ FCI where cheap).
- [ ] **MettleQ** independent tensor-network cross-check on 2Fe-2S.
- *Deliverable:* `chemistry/validate/` results + error bars = the accuracy axis.

### Phase B — SQD pipeline on the emulator (weeks 2–4)
- [x] `chemistry/sqd/`: integrals → CCSD-seeded LUCJ → Guppy/HUGR → Nexus path.
- [x] SQD post-processing and open-shell S-CORE configuration recovery.
- [ ] Find a truncated/ensemble sampler whose reduced-model accuracy survives scaling and whose
      live Helios-1SC cost supports enough shots.
- [ ] Converge SQD(2Fe-2S) vs FCI/DMRG in shots and subspace size → chemical accuracy.
- [ ] Noise study on the emulator (shot budget vs accuracy).
- *Deliverable:* reproducible, tutorialized pipeline = code-quality axis.

### Phase C — Hardware-utilization study (weeks 3–4)
- [ ] Compile the *same* ansatz for (a) Helios all-to-all and (b) a heavy-hex coupling
      map; report two-qubit-gate count, depth, SWAP overhead.
- [ ] Emulator fidelity/accuracy at equal ansatz depth for each mapping.
- *Deliverable:* the quantified all-to-all advantage = hardware-utilization axis.

### Phase D — Scale + hardware (weeks 4–8 / finalist phase)
- [ ] 4Fe-4S SQD on Helios-1E; then a hardware run of 2Fe-2S (cheap) and, budget
      permitting, 4Fe-4S.
- [ ] Anderson SQD on emulator as the differentiated materials result.

### Phase E — Package (final weeks)
- [ ] Repo cleanup, one-command reproduction, figures.
- [ ] Talk: impact → method → validated numbers → connectivity result → path.

## Risk register

| Risk | Likelihood | Mitigation |
|------|-----------|------------|
| 4Fe-4S (72q) too deep for clean hardware samples | med–high | Lead hardware runs with 2Fe-2S; 4Fe-4S on emulator + at-scale projection |
| FCI for 2Fe-2S doesn't fit in 36 GB | med | DMRG (already have) + HCI are sufficient anchors |
| Helios hardware queue / credit limits | med | Emulator-first; request finalist hardware time early; keep circuits shallow |
| InQuanto access gated | low impact | Open pytket + pyscf stack already does the full pipeline |
| SQD subspace doesn't converge at feasible shots | med | Configuration-recovery + better ansatz seeding; report convergence honestly |
| Solo → team gap | (resolved M0) | Recruit chemistry-domain + software teammates |

## Division of labor (team of 3+)
- **Methods/HPC/validation (you):** DMRG/FCI anchors, SQD post-processing, MettleQ.
- **Chemistry domain:** active-space justification, impact narrative, results interpretation.
- **Software/pytket:** ansatz compilation, Nexus/Helios execution, reproducibility.

## Immediate next actions (this week)
1. Add a fail-closed replication identifier and reproduce the 16q noisy
   500-shot result; then obtain matched 100/500/2,000-shot response data.
2. Run the prepared 24q 10-shot MPS smoke; approve 28q only after 24q passes.
3. Build a same-Hamiltonian, same-solver-space quantum/classical proposal
   comparison.
4. Materialize the 2Fe-2S molecule-specific tournament and open-shell recovery
   inputs; do not reuse N₂ angles.
5. Use the 2Fe-2S cost/accuracy curve to decide whether a shallow circuit
   ensemble can make 4Fe-4S viable.
