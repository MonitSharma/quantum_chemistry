# B9 algorithm selection

## Frozen decision

The single primary B9 strategy was frozen before the production K10 run as **C5 productivity-aware protected-parent MR-CIPSI**. The preregistration is in `results/qat_phase_b9_2fe2s/B9_PRE_REGISTRATION.json`, committed in execution commit `47adf687ec9657e0e8124701010541d48d9c9567` before the K10 result existed.

At each iteration, the method uses the union of the 1,000 largest current absolute coefficients and 100 fixed C5 source parents. The protected set is selected only from the frozen B8 C5 source analysis, excluding HF, by descending

\[
U_i = \sum_{a\notin S} \frac{|H_{ai}c_i|^2}{\max(|E_{\rm source}-H_{aa}|,10^{-12})}.
\]

External candidates are generated through the project’s exact connected singles/doubles implementation and selected with deterministic `EN_TOP_B`, batch size 1,000, one worker, and target K10. The final energy is obtained by variational sparse diagonalization; the utility score is never reported as the energy.

## Why this strategy

B8 showed that C5 productivity is heavy-tailed: its top 10 non-HF parents contain 51.9557% of non-HF utility and its top 100 contain 84.7483%. C5 also has 483/500 mixed-spin source parents, with higher mean non-HF utility for mixed-spin parents. C5 and G128 reach nearly the same K10 basin despite only 57/500 source overlap, so the useful mechanism is productive descendant access rather than literal G128 support copying.

The protected-parent construction directly tests whether retaining a small, B8-identified productive family repairs the fixed coefficient-core bottleneck. It was chosen over orbital transformation, spin adaptation, and an unconstrained larger core because those alternatives would introduce more degrees of freedom, lacked a stronger B8-specific preregistered signal, or would make attribution to the observed mechanism less direct. No secondary fallback was run after the primary gate failed.

## Frozen gates

The baseline is C5 K10 at −116.442601571925 Eh. Improvement is `1000*(E_B9 − E_C5)` in mHa, with lower energy better. Improvement below 10 mHa stops the primary; 10–30 mHa permits one K25 experiment; above 30 mHa authorizes K25. K50 is never automatic. The physical QPU and emulator remain on HOLD.
