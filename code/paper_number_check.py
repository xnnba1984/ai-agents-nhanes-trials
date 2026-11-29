"""Number check for the preliminary paper (2026-11-28): prints every number that the manuscript states, recomputed from locked outputs,
so that the text can be compared line by line. Read-only.
Usage: python3 -I code/paper_number_check.py <project_root>
"""
import json, math, os, statistics as st, sys
ROOT = sys.argv[1]; S2 = os.path.join(ROOT, "pilot_t2", "stage2")
J = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
main = J(S2, "analysis_main_20261125.json"); ref = J(S2, "reference_results.json"); truth = J(S2, "truth_locked.json")
rm = J(S2, "paper_analyses_20261128", "revision_metrics.json"); a1 = J(S2, "paper_analyses_20261128", "a1_mi_reference.json")
a25 = J(S2, "paper_analyses_20261128", "a2_a5_tables.json"); cq = J(S2, "cq_summary_20261127.json")["packs"]
c2b = J(S2, "c2b_describe_20261126_final.json")["qwen_C2B"]; pcs = J(S2, "postcutoff_summary_staree_20261127.json")["packs"]
pref = J(S2, "postcutoff_reference_20261127.json")
Q = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
G = lambda q, a, suf="": main["groups"][f"{q}|{a}|neutral|gpt-6.2-astra|high|{suf}"]
print("== validity: main configuration groups")
tot = 0
for k, g in main["groups"].items():
    if "|neutral|gpt-6.2-astra|high|" in k and k.split("|")[-1] in ("", "R1"):
        tot += g["valid"]; print(" ", k, g["valid"], "of", g.get("planned", g.get("n", "?")))
print("  total valid", tot)
print("== agent part (masked median minus reference, log)")
ap = {q: rm["per_question"][q]["agent_minus_reference_log"] for q in Q}
print("  ", {q: round(v, 4) for q, v in ap.items()}, "range", round(min(ap.values()), 4), round(max(ap.values()), 4))
apn = {q: math.log(G(q, "U")["hr_median"]) - math.log(ref[q]["main"]["hr"]) for q in Q}
print("== named median minus reference:", {q: round(v, 3) for q, v in apn.items()})
print("== MI max abs diff:", round(max(abs((a1[q][0] if isinstance(a1[q], list) else a1[q])["log_hr"] - math.log(ref[q]["main"]["hr"])) for q in Q), 4))
print("== masked medians and trial values on missed questions")
for q in Q:
    g = G(q, "M"); t = truth[q]
    rc = ref[q]["main"]; cov = rc["lo"] <= t["hr"] <= rc["hi"]
    print(f"  {q} masked med {g['hr_median']:.4f} excl {g['excl_truth']:.2f} valid {g['valid']} | trial {t['hr']} {t.get('ci')} | ref {rc['hr']:.3f} ({rc['lo']:.3f}-{rc['hi']:.3f}) covers {cov} | named med {G(q,'U')['hr_median']:.3f} | conc M {g['conclusions']}")
rt = [rm["per_question"][q]["reference_minus_trial_log"] for q in Q]
m = st.mean(rt); sd = st.stdev(rt); from scipy import stats
tq = stats.t.ppf(0.975, 9)
print(f"== reference-trial part mean {m:.4f} (95% CI {m - tq*sd/math.sqrt(10):.4f} to {m + tq*sd/math.sqrt(10):.4f}), exp {math.exp(m):.3f}; by class: hormone/vitamin {st.mean(rt[:6]):.4f} drugs {st.mean(rt[6:]):.4f}; per q", [round(x, 3) for x in rt])
print("== between-run SD (log) per question, masked:", {q: round(math.sqrt(G(q, 'M').get('between_run_var', float('nan'))), 4) if 'between_run_var' in G(q, 'M') else None for q in Q})
print("  keys of a group:", sorted(G('q1', 'M').keys()))
print("== trap and semisynthetic")
for k in ["q12|M", "q12|U", "n1|M", "n2|M", "n3|M"]:
    g = main["groups"][f"{k}|neutral|gpt-6.2-astra|high|"]; print(" ", k, g["valid"], round(g["hr_median"], 3), g["conclusions"])
print("== other developers")
for q in ["q1", "q10"]:
    cl = cq[f"{q}_M"]["claude-opus-5-5"]; qw = c2b[f"{q}_M"]
    print(f"  {q} claude med {cl['hr_median']:.3f} cover {cl['ci_covers_truth']}/{cl['valid']} | qwen med {qw['median_hr']:.3f} excl {qw['excl_truth']} valid {qw['valid']}")
cl4 = cq["q4f_M"]["claude-opus-5-5"]; qw4 = c2b["q4_M"]
print(f"  q4 claude(corrected) med {cl4['hr_median']:.3f} cover {cl4['ci_covers_truth']}/{cl4['valid']} | qwen med {qw4['median_hr']:.3f} excl {qw4['excl_truth']} valid {qw4['valid']}")
print("== post-cutoff")
for pid in ["p1", "p2"]:
    for arm in ("M", "U"):
        g = pcs[f"{pid}_{arm}"]; print(f"  {pid}_{arm} gpt med {g['hr_median']:.3f} cover {g['ci_covers_truth']}/{g['valid']}")
    for mk in ("claude-opus-5-5", "qwen3.8:27b"):
        g = cq[f"{pid}_M"][mk]; print(f"  {pid}_M {mk} med {g['hr_median']:.3f} cover {g['ci_covers_truth']}/{g['valid']}")
print("  post-cutoff reference:", {k: (round(v["hr"], 3), round(v["lo"], 3), round(v["hi"], 3)) for k, v in pref.items() if isinstance(v, dict) and "hr" in v})
print("  STAREE calibrated (pooled / drug):", {k: v for k, v in pcs["p1_M"].items() if "calib" in k})
print("== registered predictions: agent median vs reference")
P = {"PREVENTABLE": J(ROOT, "osf_registration_20261127", "PREVENTABLE_prediction_20261127.json")}
for name, f in [("NorEx", "NorEx_prediction_20261128.json"), ("SPIRRIT-HFpEF", "SPIRRIT_HFpEF_prediction_20261128.json"), ("Add-Aspirin", "Add_Aspirin_prediction_20261128.json")]:
    P[name] = J(ROOT, "osf_registration_20261128", f)
for name, js in P.items():
    med = js["arms"]["masked"]["agent_median_hr"] if "arms" in js else js["uncalibrated_agent_median_hr_masked"]
    rf = js["reference_analysis"]; pp = js["primary_prediction"] if "primary_prediction" in js else None
    print(f"  {name} agent {med:.4f} ref {rf['hr']:.4f} diff {math.log(med) - math.log(rf['hr']):.4f} | primary {pp}")
print("== calibration recomputed:", rm["calibration"])
print("== A5 exact:", {k: (v["k"], v["n"], round(100 * v["lo"], 1), round(100 * v["hi"], 1)) for k, v in a25["A5_exact_ci"].items()})

# ---- added after the second internal review (2026-11-28): numbers behind the revised text ----
print("== leave-one-question-out calibration (gates L3)")
L3 = main["gates"]["L3"]
print("  covered", L3["n_covered"], "of", L3["n_questions"], "| between-only", L3["between_only_n_covered"], "| q11", L3["per_question"]["q11"]["calibrated_hr"], L3["per_question"]["q11"]["calibrated_ci"])
cov_runs = sum(round(G(q, "M")["valid"] * (1 - G(q, "M")["excl_truth"])) for q in Q); tot_runs = sum(G(q, "M")["valid"] for q in Q)
print("  masked agent intervals covering:", cov_runs, "of", tot_runs)
print("== reference HR by follow-up period")
for q in ["q1", "q3", "q4", "q5", "q6", "q11"]:
    print("  ", q, {k: (round(ref[q][k]["hr"], 3), round(ref[q][k]["lo"], 3), round(ref[q][k]["hi"], 3)) for k in ("first_5y", "excl_2y", "excl_5y")})
ds = J(S2, "design_summary_20261127.json")["summary"]
print("== design test classes:", {k: v["class_counts"] for k, v in ds.items()})
r1 = G("q1", "M", "R1"); print("== raw-file arm: median", round(r1["hr_median"], 3), "excl", r1["excl_truth"], "valid", r1["valid"])
ratio_ex = [q for q in Q if rm["per_question"][q]["ratio_hi"] < 1 or rm["per_question"][q]["ratio_lo"] > 1]
print("== ratio intervals excluding 1:", ratio_ex)
devs = []
for q, refhr in [("q1", ref["q1"]["main"]["hr"]), ("q10", ref["q10"]["main"]["hr"])]:
    devs.append(("claude", q, math.log(cq[f"{q}_M"]["claude-opus-5-5"]["hr_median"]) - math.log(refhr)))
    devs.append(("qwen", q, math.log(c2b[f"{q}_M"]["median_hr"]) - math.log(refhr)))
devs.append(("claude", "q4f", math.log(cq["q4f_M"]["claude-opus-5-5"]["hr_median"]) - math.log(ref["q4f"]["main"]["hr"])))
devs.append(("qwen", "q4", math.log(c2b["q4_M"]["median_hr"]) - math.log(ref["q4"]["main"]["hr"])))
for pid, key in (("p1", "P1_STAREE"), ("p2", "P2_ATTACK")):
    for mk, lab in (("claude-opus-5-5", "claude"), ("qwen3.8:27b", "qwen")):
        devs.append((lab, pid, math.log(cq[f"{pid}_M"][mk]["hr_median"]) - math.log(pref[key]["hr"])))
print("== Claude/Qwen agent parts:", [(a, q, round(d, 3)) for a, q, d in devs], "| max abs", round(max(abs(d) for *_, d in devs), 3))
print("== named vitamin D: GPT excl", G("q4", "U")["excl_truth"], "| Qwen excl", c2b["q4_U"]["excl_truth"], "valid", c2b["q4_U"]["valid"])
ar = sum((math.log(G(q, "U")["hr_median"]) - math.log(ref[q]["main"]["hr"])) ** 2 for q in Q); at = sum((math.log(G(q, "U")["hr_median"]) - math.log(truth[q]["hr"])) ** 2 for q in Q)
print("== named-arm squared share:", round(ar, 4), "of", round(at, 4), "=", round(100 * ar / at, 1), "%")
print("== ATTACK calibration:", {k: v for k, v in pcs["p2_M"].items() if "calib" in k})
