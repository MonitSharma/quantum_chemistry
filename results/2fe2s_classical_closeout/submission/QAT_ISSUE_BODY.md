# [2Fe-2S] (30e, 20o) classical variational FCI

## Energy (Eh)

`-116.60560899122787`

## Method

PySCF `direct_spin0` full-space Davidson Ritz calculation in the complete
`(Nalpha,Nbeta)=(15,15)` determinant space (240,374,016 determinants). The
solver stopped at the configured 500-cycle limit with its convergence flag
false. The submitted value is instead a fresh Rayleigh quotient reconstructed
from the saved normalized CI vector, so the defensible statement is the
one-sided variational bound `E0(MS=0) <= rho`.

## Audit evidence

- FCIDUMP SHA-256: `e95634a81468b14253fb4810f0cab616edda9921e59cde93b90a931749ce3414`
- Vector SHA-256: `e748ecf8f9d94c317ed4d5430801fc4653c7bf9e6a6cf221de472f19b57876d7`
- Vector: `15504 x 15504`, float64, 1,922,992,128 bytes
- Norm squared: `1.0000000000011522`
- Fresh residual norm: `9.5242210617e-5 Eh`
- `<S^2>`: `0.000174746454864`
- 1-RDM trace: `29.99999999745627`
- Execution SHA: `a451077d8e5ce9af442d3cd7746259098ba90f78`

The value is approximately `0.184 mEh` below the accepted QAT HCI reference
of `-116.605425 Eh`. Issue #239 reports a different FCIDUMP hash, so no direct
record comparison is claimed here.

## Reproduction and resources

The source, certificates, manifests, and reproduction instructions are in the
closeout branch of `MonitSharma/quantinuum-challenge`. The vector is stored at
the durable HPC path recorded in `FCI_VECTOR_MANIFEST.json` and is not committed
to Git. Runtime was 28,627.55 s on 18 physical threads bound to NUMA node 3;
peak RSS was 71.9 GB. Provider/HQC calls: zero.

This draft is prepared for final verification and has not been posted automatically.
