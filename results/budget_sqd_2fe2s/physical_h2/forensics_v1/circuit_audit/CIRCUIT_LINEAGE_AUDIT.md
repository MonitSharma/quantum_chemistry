# H2-1 circuit lineage audit

The frozen candidate and HF control each have independently verified source and HUGR hashes. H2-1 uses a pytket CircuitRef serialization, so its SHA is not expected to equal the scientific HUGR SHA. The candidate and HF control are separate programs; the HF control validates the shared 40-bit measurement convention, not scientific equivalence to the candidate.

- `generation_2_hybrid_angle_3`: source/HUGR hashes match manifests = `True`, CircuitRef = `b45f0836-38c4-4a27-9292-91e31d84e588`
- `phase4_control_hf_measurement`: source/HUGR hashes match manifests = `True`, CircuitRef = `7febdef8-d828-43ce-a950-9a915cedf47f`
