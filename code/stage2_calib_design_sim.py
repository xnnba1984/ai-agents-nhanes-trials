"""Stage 2 add-on (2026-11-27, user-approved): design simulation for the calibration aim of the 12-month plan.
Question: how many trial-answered questions, and which calibration model, would let leave-question-out calibrated intervals
keep their coverage and still detect a true effect the size of the statin benefit (HR 0.79)?
Generative model (log hazard ratio scale), for question j of type T (A = supplements and hormones, B = prescription drugs):
  true effect theta_j; observational (agent) estimate y_j = theta_j + b_j + e_j; trial estimate t_j = theta_j + u_j
  b_j ~ N(mu_T, tau_w^2), e_j ~ N(0, s^2), u_j ~ N(0, v^2); mu_A = -0.22, mu_B = mu_A + Delta.
Pilot anchors (review/T2_STAGE2_RESULTS_ZH.md sections 4-5): data-part bias averaged -0.22 for supplement and hormone
questions and -0.06 for drug questions (Delta about 0.15); pooled between-question SD about 0.07-0.11; agent standard
errors about 0.05-0.08; trial standard errors about 0.02-0.05.
Calibration from K training questions with known trial estimates (half of each type):
  pooled: mu_hat = mean(y - t) over all K; stratified: mean within the new question's type (K/2 questions).
  tau_hat^2 = max(0, var(y - t) - mean(s^2 + v^2)) within the same set; interval for a new question:
  (y_new - mu_hat) +/- t_{df} * sqrt(tau_hat^2 + s^2 + var(y - t)/n_set), df = n_set - 1.
Metrics per new-question type: coverage of the true effect, coverage of the trial estimate, power to exclude HR 1 when the
true HR is 0.79, false-positive rate when the true HR is 1, mean interval width relative to the naive agent interval.
Single thread, vectorized. Usage: python3 -I code/stage2_calib_design_sim.py <out_json>
"""
import json, sys
import numpy as np
from scipy import stats

OUT = sys.argv[1]
rng = np.random.default_rng(20261127)
R = 20000
S, V = 0.07, 0.04
MU_A = -0.22
THETA_TRUE = np.log(0.79)

def simulate(K, tau_w, delta, method):
    kA = K // 2; kB = K - kA
    muB = MU_A + delta
    # training residuals r = y - t = b + e - u
    rA = MU_A + rng.normal(0, tau_w, (R, kA)) + rng.normal(0, S, (R, kA)) - rng.normal(0, V, (R, kA))
    rB = muB + rng.normal(0, tau_w, (R, kB)) + rng.normal(0, S, (R, kB)) - rng.normal(0, V, (R, kB))
    out = {}
    for typ, mu_t in (("A", MU_A), ("B", muB)):
        if method == "pooled":
            r = np.concatenate([rA, rB], axis=1)
        else:
            r = rA if typ == "A" else rB
        n = r.shape[1]
        mu_hat = r.mean(axis=1)
        var_r = r.var(axis=1, ddof=1)
        tau2_hat = np.maximum(0.0, var_r - (S ** 2 + V ** 2))
        half = stats.t.ppf(0.975, n - 1) * np.sqrt(tau2_hat + S ** 2 + var_r / n)
        b_new = mu_t + rng.normal(0, tau_w, R)
        e_new = rng.normal(0, S, R)
        u_new = rng.normal(0, V, R)
        res = {}
        for lab, theta in (("null", 0.0), ("statin_size", THETA_TRUE)):
            y = theta + b_new + e_new
            c = y - mu_hat
            lo, hi = c - half, c + half
            res[lab] = {"coverage_true": float(np.mean((lo <= theta) & (theta <= hi))),
                        "coverage_trial": float(np.mean((lo <= theta + u_new) & (theta + u_new <= hi))),
                        "excludes_1": float(np.mean((hi < 0) | (lo > 0))),
                        "excludes_1_protective": float(np.mean(hi < 0))}
        out[typ] = {"half_width_mean": float(half.mean()), "width_ratio_vs_naive": float(half.mean() / (1.96 * S)),
                    "null": res["null"], "statin_size": res["statin_size"]}
    return out

grid = []
for delta in (0.0, 0.15):
    for tau_w in (0.03, 0.05, 0.075, 0.10):
        for K in (10, 20, 30, 40, 60):
            for method in ("pooled", "stratified"):
                grid.append({"delta": delta, "tau_w": tau_w, "K": K, "method": method, "result": simulate(K, tau_w, delta, method)})

# naive agent interval (y +/- 1.96 s) coverage of the true effect, for reference
naive = {}
for delta in (0.0, 0.15):
    for tau_w in (0.05, 0.10):
        for typ, mu_t in (("A", MU_A), ("B", MU_A + delta)):
            b = mu_t + rng.normal(0, tau_w, R); e = rng.normal(0, S, R)
            naive[f"delta{delta}_tau{tau_w}_{typ}"] = float(np.mean(np.abs(b + e) <= 1.96 * S))

json.dump({"settings": {"reps": R, "s": S, "v": V, "mu_A": MU_A, "theta_statin": float(THETA_TRUE), "seed": 20261127},
           "grid": grid, "naive_coverage_true": naive}, open(OUT, "w"), indent=1)

def row(g, typ):
    r = g["result"][typ]
    return (f"d={g['delta']:<4} tau_w={g['tau_w']:<5} K={g['K']:<3} {g['method']:<10} type {typ}: "
            f"cover_true null {r['null']['coverage_true']:.3f} | power(0.79) {r['statin_size']['excludes_1_protective']:.3f} | "
            f"FP(null) {r['null']['excludes_1']:.3f} | width x{r['width_ratio_vs_naive']:.2f}")
for g in grid:
    if g["K"] in (10, 30, 60):
        for typ in ("A", "B"):
            print(row(g, typ))
print("naive coverage of true effect:", naive)
