# H2-1 measurement-map audit

The frozen HF source measures `q00` through `q39` into labels `q00` through `q39` in logical order. The captured Nexus result metadata enumerates provider payload bits as `c39` through `c0`, while the frozen downloaded `get_shots()` array is recorded as canonical increasing columns `c0` through `c39`. The source, protocol mapping, sample shape, and HF state jointly verify the canonical map used by the analysis. The symmetric HF state alone cannot distinguish an alpha/beta half swap; the source labels and frozen active-space mapping resolve that ambiguity.

No implicit result permutation is claimed beyond the explicitly recorded provider-payload reversal.
