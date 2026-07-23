# Workplan — Aug → Nov 2026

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
1. Run multi-seed shot scaling on the 16/24/28q reduced models.
2. Implement chemistry-guided Givens truncation and complementary shallow-circuit ensembles.
3. Cost finalists on Helios-1SC; only then spend Helios-1E HQC on realistic-noise validation.
4. Resume the converged 4Fe-4S classical anchor and prepare the 2Fe-2S hardware de-risk.
