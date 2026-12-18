# Learning when to stop

**Can an early DMRG checkpoint meet a specified energy tolerance at lower total cost?** We study this question with classical SU(2) DMRG on N₂, cc-pVDZ, CAS(14e,28o). The first release covers archive discovery, prior work, extraction a retrospective experiment and early-sweep prediction tests. All nine distances are development data.

**The most important counterexample is 1.50 Å.** A 0.067 µEh final polishing change coexists with a 151.585 µEh gap to the later replay. At 2.00 Å the gap is 14.599 µEh even though two independent checks agree on the final energy. A checkpoint can be reproducible and still improve substantially.

At 5 µEh the best hindsight choice among eligible October checkpoints would omit 9.95 of 34.30 summed job hours. No controller has demonstrated that saving. The immediate experiment is to replay earlier checkpoints and test whether a second orbital representation detects misleading plateaus.

[Results and limitations](RESULTS.md) · [Early forecasts](EARLY_FORECASTS.md) · [Data inventory](DATA_INVENTORY.md) · [Literature comparison](LITERATURE_REVIEW.md) · [Novelty assessment](NOVELTY_ASSESSMENT.md) · [Experiment protocol](EXPERIMENT_PROTOCOL.md) · [Roadmap](RESEARCH_PLAN.md) · [Research log](RESEARCH_LOG.md)

![October checkpoint deviations and the 2.00 Å trajectory](figures/convergence.png)

## Reproduce offline

From the repository root, use Python 3.11 or newer with NumPy and Pillow. The build was tested with NumPy 2.3.5 and Pillow 13.0.0. Charts use Arial, DejaVu Sans or Liberation Sans. Keep assertions enabled. No block2 installation, SSH or QPU access is needed.

```sh
python scripts/adaptive_dmrg/build.py
python scripts/adaptive_dmrg/analyze.py
python scripts/adaptive_dmrg/forecast.py
python scripts/adaptive_dmrg/controller.py
python scripts/adaptive_dmrg/figures.py
python -m unittest discover -s tests/adaptive_dmrg -v
```

The [tables](../../results/adaptive_dmrg/) include [sweeps](../../results/adaptive_dmrg/sweeps.csv), [independent evaluation records](../../results/adaptive_dmrg/replays.csv), [checkpoint comparisons](../../results/adaptive_dmrg/endpoints.csv) and [paired policy outcomes](../../results/adaptive_dmrg/paired.csv). See the inventory before joining them. Avoid using run summaries as early-sweep predictors.

The original programmes and canonical ledger remain authoritative for benchmark claims. These analyses add no new variational energies.
