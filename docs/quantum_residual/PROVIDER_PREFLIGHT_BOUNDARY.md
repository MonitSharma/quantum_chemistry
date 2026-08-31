# Provider boundary

The current program stops before provider interaction. The offline package
contains architecture definitions, frozen classical controls, shot budgets,
and design resource ranges only. Exact syntax validation, native compilation,
cost lookup, emulator execution, and physical Helios execution all require a
separate human-approved provider preflight.

Required future preflight outputs are: exact circuit source and mapping,
native gate counts/depth, parameter manifest, shot interpretation, and the
matched classical `DeltaE(B)` control. Current ledger: provider calls 0,
emulator HQCs 0, physical HQCs 0.
