# Branching policy

- `main` is the stable, research-quality branch. It receives only validated or deliberately promoted work.
- `development` is the canonical integrated research branch and the starting point for future work.
- `autosqd` is an independent long-lived AutoSQD prototype/replay/policy line. Do not merge or rebase it during ordinary development.
- Short-lived branches use `feature/<name>`, `experiment/<name>`, or `fix/<name>` and start from `development`.

Phase-number branches are not long-lived. Use immutable annotated tags for B6,
B7, B8/B9, and weekend milestones. Delete short-lived branches only after the
target commit is integrated, tagged where appropriate, and verified on GitHub.
