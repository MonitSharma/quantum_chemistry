from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROGRAMMES = ("2fe2s", "n2", "4fe4s")
DOCUMENTS = ("README.md", "STATUS.md", "RESULTS.md", "METHODS.md", "HISTORY.md", "PLAN.md", "REPRODUCE.md")
LANES = ("classical", "quantum", "hybrid", "certificates")
FIGURES = ("overview.png", "energy_comparison.png", "convergence.png", "resource_scaling.png")
README_SECTIONS = (
    "## A. What is the problem?",
    "## B. Benchmark definition",
    "## C. Current answer",
    "## D. What methods did we try?",
    "## E. What did we learn?",
    "## F. Evidence",
)


def test_each_research_programme_has_the_canonical_template():
    for programme in PROGRAMMES:
        base = ROOT / "research" / programme
        for document in DOCUMENTS:
            assert (base / document).is_file(), f"missing {programme}/{document}"
        for lane in LANES:
            assert (base / lane / "README.md").is_file(), f"missing {programme}/{lane}/README.md"
        for figure in FIGURES:
            assert (base / "figures" / figure).is_file(), f"missing {programme}/figures/{figure}"
        readme = (base / "README.md").read_text(encoding="utf-8")
        for section in README_SECTIONS:
            assert section in readme, f"missing human-readable README section in {programme}: {section}"
