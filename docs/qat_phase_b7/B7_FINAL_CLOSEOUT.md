# B7 final closeout

Status: **CLOSED_NOT_SUPPORTED**.

C5 was preregistered as `C5_DICE_TRAINING_ATTRIBUTION`, using only the
pre-sampling Dice determinant identities/order/coefficients, the Dice export
manifest, and canonical Hamiltonian/integral data. Its frozen source is HF
plus the first 499 non-HF rows of the ordered Dice export. The source energy
was `-116.32135826304103 Eh`, residual `1.50796e-13`, and ordered anchor hash
`4008e53b6cf4f7d755994a803d18ea7afff53c987f63e1f5c2fe121635c28a91`.

The one matched HPC recovery used K=10,000, anchor size 500, batch 1,000,
coefficient core 1,000, EN_TOP_B, 18 workers, and independent mode. It
returned `-116.442601571925 Eh`, residual `1.40912e-13`, and basis size 10,000.
Relative to frozen G128 K10 (`-116.44030825255558 Eh`),

```text
Delta5_mHa = -2.29331936941435
```

This is stopping-rule CASE 1. C5 matches or beats G128, so the claim that the
useful support is specifically unreproduced by the pre-sampling classical
Dice/training information is not supported. C5 and G128 share 57/500 anchors
(Jaccard `0.0604453871`), confirming that the result is not a copied sampled
support.

The B7 resource ledger remains zero: provider calls 0, emulator HQCs 0,
physical HQCs 0. There is no C6, no C5 K25, no K50, and no QPU campaign.
C5 K25 is forbidden by the CASE 1 rule. C4 K25 and QPU remain HOLD.

The next phase should be B8/B9 performance work: determinant-lineage and
connectivity analysis, useful-parent descendant generation, spin-adapted or
multi-reference recovery, orbital compaction/natural-orbital transformations,
and PT2/CIPSI/ASCI-guided expansion aimed at the remaining approximately
143 mHa gap to the accepted QAT energy. No B8/B9 implementation is started by
this closeout.
