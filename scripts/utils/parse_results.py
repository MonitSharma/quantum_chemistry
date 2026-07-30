import json

path = '/home/monitsharma/n2-weekend/gaopt_m1000_s24_20260724T093411Z/R3p0000/gaopt_seed1234/retained_mps_analysis/tournament_results_16q_24q_28q_v2/TOURNAMENT_RESULTS.json'
with open(path) as f:
    d = json.load(f)

print("==========================================================================================")
print("                    N2 MULTI-SEED TOURNAMENT COMPLETE RESULTS TABLE")
print("==========================================================================================")
w = d['winner']
print(f"OVERALL WINNER: {w['variant']} on {w['size']} ({w['shots']} shots)")
print(f"Mean Error vs FCI : {w['mean_err_mHa']:.3f} mHa (Std: {w['std_err_mHa']:.3f} mHa | Worst: {w['worst_err_mHa']:.3f} mHa)")
print(f"2-Qubit Gate Count: {w['mean_two_qubit_gates']:.0f} gates")
print("------------------------------------------------------------------------------------------")

print(f"{'Rank':<5} {'Size':<6} {'Ansatz Variant':<18} {'Shots':<6} {'Mean Err (mHa)':<16} {'Std (mHa)':<12} {'Worst (mHa)':<12} {'2-Qubit Gates':<12}")
print("-" * 92)

for i, r in enumerate(d.get('ranking', []), 1):
    size = r.get('size', '')
    var = r.get('variant', '')
    shots = r.get('shots', 0)
    mean_e = r.get('mean_err_mHa', 0.0)
    std_e = r.get('std_err_mHa', 0.0)
    worst_e = r.get('worst_err_mHa', 0.0)
    gates = r.get('mean_two_qubit_gates', 0.0)
    print(f"{i:<5} {size:<6} {var:<18} {shots:<6} {mean_e:<16.3f} {std_e:<12.3f} {worst_e:<12.3f} {gates:<12.0f}")

print("==========================================================================================")
