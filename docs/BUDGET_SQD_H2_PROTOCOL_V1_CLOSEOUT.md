# BUDGET-SQD H2-1 protocol v1 closeout

Protocol v1 is permanently closed conservatively at commit `dc45445e44d6e6ba06b2cb9329a27508b5e0d805`. Its protocol artifact is preserved unchanged; the SHA-256 recorded in the closeout is `13b1cd5c1b8d06af231635a34664ab8ad7e0c6dc4ca20912c7f0c142d153ad54`.

The frozen experiment retained candidate `generation_2_hybrid_angle_3`, active space 30e/20o, 40 qubits, primary endpoint `K=100,r=10`, secondary endpoint `K=100,r=5`, fixed quantum ranking, no fallback/padding, and separate H2-1 versus Helios strata.

Two H2-1 jobs were already present at the closeout checkpoint: a 10-shot engineering smoke costing 7.98 HQC and one 100-shot HF control costing 13.6 HQC. Total frozen spend was 21.58 HQC.

The v1 HF gate required a point estimate of at least 0.90 and a Wilson lower bound of at least 0.85 for a strong baseline. The observed control produced 90/100 exact-HF outcomes and a Wilson 95% interval of [0.825634, 0.944771]. Because the lower bound was below 0.85, v1 correctly entered `HF_CONTROL_INVESTIGATE` and authorized no discovery job.

The stop is not a chemistry-negative result. The zero-HQC forensic audit found no global decoder or mapping defect, but provider/job-time calibration remains material; the next decision is `WAIT_FOR_QUANTINUUM_RESPONSE`. No v2 hardware job is authorized by this closeout.
