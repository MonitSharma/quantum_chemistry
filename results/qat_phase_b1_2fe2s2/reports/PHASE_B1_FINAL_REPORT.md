# Phase B.1 final report

## Final Hamiltonian decision

`B1_UNITARILY_EQUIVALENT`

The historical Phase-B stop remains immutable at commit `99f5d3a`. Phase B.1
does not rewrite it; it resolves why the strict byte/equality gate failed.
The public Tracker FCIDUMP and historical RHF FCIDUMP are different tensor
representations connected by a complete, archived orbital rotation.

Direct answers: the canonical source is the public Tracker FCIDUMP with SHA-256
`bd6ef31773f7b082171f73faa6c98924948e2c250b6fbec74504d64361c8c6c7`; the RHF
NPZ was produced by the Newton-RHF transform in
`chemistry/fe2s2/prepare_fe2s2_campaign.py`; the full 20-orbital active space
was retained; forward and inverse one-/two-electron replay passed at the
reported tolerances; chemist ERI conventions were cross-checked independently;
and the complete 400-state many-body invariant passed.

New HQC and hardware jobs in B1: `0`.

Phase B-R is opened in a separate namespace. No hardware is authorized by this
report.
