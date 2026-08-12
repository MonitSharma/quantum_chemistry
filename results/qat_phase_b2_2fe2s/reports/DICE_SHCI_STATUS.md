# Dice/SHCI Availability

Status: `DICE_SHCI_UNAVAILABLE`

The repository's structured backend check reports that the Dice/SHCISCF
plugin and executable are unavailable in the current environment. No install
or external build was performed during B2 because the explicit-joint local
solver was already available and the campaign is blocked by its classical
accuracy gate. Dice/SHCI was not silently substituted for the primary solver.

The exact-joint fallback is certified for small projected spaces and uses a
matrix-free path above 500 determinants. It is not promoted to a successful
production SCI solver because the pure-classical curve remains 273.408 mHa
above live HCI at its best observed B2 point.
