import json

with open("/mnt/c/Users/monitsharma/Downloads/SMU-Quantum-Repos/qat-peaked-p11-p12/quantum-advantage-tracker.github.io-main/data/variational-problems/submissions.json") as f:
    subs = json.load(f)

# Filter for ANY N2 submissions (broader search)
n2_subs = [s for s in subs if "n2" in s.get("hamiltonian", "").lower() or "nitrogen" in s.get("name","").lower()]
for s in n2_subs:
    print(f"  Ham: {s.get('hamiltonian','?'):30s}  Method: {s['method']:20s}  Energy: {s['energy']:.10f} Ha  URL: {s.get('url','')}")

print(f"\nTotal submissions in tracker: {len(subs)}")

# Also check for issue 188
for s in subs:
    if "188" in s.get("url",""):
        print(f"\nIssue 188: {s}")
