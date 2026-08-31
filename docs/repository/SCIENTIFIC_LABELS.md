# Scientific result labels

Human-facing result pages use one controlled label. Machine state strings remain available for internal workflow decisions.

| Label | Meaning |
|---|---|
| `CERTIFIED` | Independently replayed and claim-ready |
| `VALIDATED` | Reproduced, but not necessarily final |
| `EXPLORATORY` | Useful result with incomplete certification |
| `DIAGNOSTIC` | Informs mechanism, not an answer |
| `NEGATIVE` | Properly executed falsification |
| `SUPERSEDED` | Valid historical result replaced by stronger evidence |
| `INVALID` | Contains a known scientific or provenance flaw |

The canonical state file stores `scientific_label` on external and project result records. Promotion manifests store both `scientific_label` and the packaging-level `scientific_status` (`CERTIFIED` or `PROMOTED`). New labels require a schema and validator update.
