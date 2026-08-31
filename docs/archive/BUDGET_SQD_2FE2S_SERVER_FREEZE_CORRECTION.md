# 2Fe-2S Stage-B server-freeze correction

This correction is rooted at the completed Stage-A commit `3824599ab730ffd84d99f21bfe3fbd71cd97bdd0`, on branch `research/b6-server-freeze`. Later `main` history and unrelated B5 artifacts are not part of the server execution snapshot.

The launcher is now a dry-run-by-default, single-stage dispatcher. S0 reproduces the frozen corrected-Dice G128 K=5,000 endpoint with explicit archive, candidate, anchor, method, core, and batch settings. S1_K10000 requires `S0_PASS.json`; K25k requires `S1_K10000_GO.json` and uses the certified `--extend-from` K10 checkpoint mode; K50k requires `S1_K25000_GO.json`. Missing gates refuse execution. Fresh K25 recomputation is not used.

G48 and G64 remain the only compressed server candidates. G32 is diagnostic-only, G96 is excluded for state/runtime failure, and LUCJ remains `LUCJ_IMPLEMENTATION_UNRESOLVED` and quarantined.

The canonical server execution SHA is recorded in `SERVER_HANDOFF.json` and `pre_server_validation.json`. The metadata commit containing those records may be newer than the execution SHA; the Linux server must check out the recorded execution SHA exactly and abort on mismatch.

No remote server, provider, emulator, QPU, or HQC execution was performed.
