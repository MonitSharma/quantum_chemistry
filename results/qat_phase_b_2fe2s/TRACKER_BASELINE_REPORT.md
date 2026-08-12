# Live QAT baseline snapshot

Retrieved 2026-08-12 from the public Tracker repository at commit
`29bf4d07fa3a16c8d280e717780633299da84c27`. The raw source hash is recorded in
`tracker_snapshot.json`.

The live `2fe_2s_30e_20o` snapshot contains two submissions:

| Submission | Method | Energy (Eh) | Role |
|---|---|---:|---|
| issue-114 | HI-VQE | -116.6046821 | current quantum/hybrid target |
| issue-187 | HCI | -116.605425 | current overall Tracker variational entry |

The stronger full-space Davidson/Ritz value mentioned in the Phase B brief was
not present as a verifiable repository artifact or live Tracker submission and
is therefore not promoted as a target. Any later comparison must use the live
snapshot plus a separately hashed high-accuracy reference.

Tracker comparisons are currently **blocked** by the Hamiltonian-equivalence
audit in `hamiltonian/HAMILTONIAN_EQUIVALENCE_REPORT.md`.
