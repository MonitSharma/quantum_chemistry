# BUDGET-SQD H2-1 Physical Results — historical v1 checkpoint

> **Historical document.** This file describes the pre-v2 21.58-HQC checkpoint and is superseded by [`BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md`](BUDGET_SQD_H2_PROTOCOL_V2_DISCOVERY_CLOSEOUT.md), which records the completed 25-shot and 50-shot discovery jobs.

The H2-1 campaign is not a physical fixed-budget scientific replication. The 10-shot smoke test established successful physical engineering transfer, with 10 returned 40-bit shots, 7/10 particle-sector-valid shots, 2 unique valid determinants, 6 exact Hartree–Fock outcomes, and 1 anchor-novel non-HF determinant. It cost 7.98 HQC.

The smoke result is support-limited for the frozen secondary `K=100,r=5` endpoint and cannot support either the primary `K=100,r=10` endpoint or a chemistry-gain claim. H2-1 remains a separate physical-transfer stratum from Helios emulator evidence and future Helios physical runs.

The authorized 100-shot H2-1 Hartree–Fock control completed as job `5a3607ce-662d-4513-a087-f8659e0411e1`. Its fresh H2-1SC estimate was 13.6 HQC with a 15-HQC cap, and its actual cost was 13.6 HQC. It returned 100 40-bit shots: 90/100 were particle-sector-valid and 90/100 exactly recovered HF. The Wilson 95% interval is [0.826, 0.945], so the result is intermediate under the frozen gate rather than a strong baseline.

The ten invalid shots were each one Hamming bit from the HF occupation and each had a one-particle sector deviation. This pattern is a diagnostic signal, not evidence of chemistry-specific determinant discovery. The campaign therefore stops at 21.58 HQC total. No 25-shot discovery, 50-shot support rescue, or primary replication is authorized. A future continuation requires a zero-HQC investigation of mapping, compilation, measurement metadata, and decoding, followed by an explicit protocol amendment and fresh cost gate.
