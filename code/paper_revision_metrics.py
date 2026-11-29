"""Revision metrics requested by the first-round mock reviews (2026-11-28); descriptive and post hoc, computed from locked outputs.
1. Sum-of-squares split of the agent-trial difference (masked GPT medians, log scale) into agent-reference and reference-trial parts.
2. No-bias benchmark: expected number of the 10 questions on which an unbiased agent interval would exclude the trial value by chance,
   using the median agent standard error and the trial standard error.
3. Number of discordant questions under other run thresholds (50%, 70%, 90%, 100% of masked runs excluding the trial value).
4. Ratio of hazard ratios, agent median over trial, with 95% CI from the trial standard error and the median agent sampling variance.
5. Prediction intervals that add the uncertainty of the mean agent error (variance of the mean across 10 questions).
Usage: python3 -I code/paper_revision_metrics.py <project_root>
"""
import json, math, os, statistics as st, sys
from scipy import stats

ROOT = sys.argv[1]; S2 = os.path.join(ROOT, "pilot_t2", "stage2")
main = json.load(open(os.path.join(S2, "analysis_main_20261125.json"))); ref = json.load(open(os.path.join(S2, "reference_results.json")))
truth = json.load(open(os.path.join(S2, "truth_locked.json")))
Q = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
rows = {}; ss_ar = ss_at = ss_rt = 0.0; exp_miss = 0.0
for q in Q:
    g = main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]; m = g["log_hr_median"]; r = math.log(ref[q]["main"]["hr"]); t = math.log(truth[q]["hr"])
    ci = truth[q].get("ci"); se_t = (math.log(ci[1]) - math.log(ci[0])) / 3.92 if ci else 0.0
    se_a = math.sqrt(g["sampling_var"])
    ss_ar += (m - r) ** 2; ss_at += (m - t) ** 2; ss_rt += (r - t) ** 2
    p_miss = 2 * (1 - stats.norm.cdf(1.96 * se_a / math.sqrt(se_a ** 2 + se_t ** 2)))
    exp_miss += p_miss
    se_ratio = math.sqrt(se_t ** 2 + g["sampling_var"])
    rows[q] = {"agent_minus_trial_log": m - t, "agent_minus_reference_log": m - r, "reference_minus_trial_log": r - t,
               "ratio_hr": math.exp(m - t), "ratio_lo": math.exp(m - t - 1.96 * se_ratio), "ratio_hi": math.exp(m - t + 1.96 * se_ratio),
               "p_miss_if_unbiased": p_miss, "excl_share": g["excl_truth"]}
thr = {f"{int(100 * c)}%": sum(1 for q in Q if rows[q]["excl_share"] >= c - 1e-9) for c in (0.5, 0.7, 0.9, 1.0)}
# widened prediction intervals
biases = [main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]["log_hr_median"] - math.log(truth[q]["hr"]) for q in Q]
mu = sum(biases) / 10; var_b = st.variance(biases); vs_mean = sum(main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]["sampling_var"] for q in Q) / 10
tau2 = max(0.0, var_b - vs_mean); var_mu = var_b / 10
wide = {}
preds = {"PREVENTABLE": os.path.join(ROOT, "osf_registration_20261127", "PREVENTABLE_prediction_20261127.json")}
for name, f in [("NorEx", "NorEx_prediction_20261128.json"), ("SPIRRIT-HFpEF", "SPIRRIT_HFpEF_prediction_20261128.json"), ("Add-Aspirin", "Add_Aspirin_prediction_20261128.json")]:
    preds[name] = os.path.join(ROOT, "osf_registration_20261128", f)
fs = json.load(open(os.path.join(S2, "forecast_summary_20261128.json")))["packs"]
pcs = json.load(open(os.path.join(S2, "postcutoff_summary_20261127.json")))["packs"]
src = {"PREVENTABLE": pcs["p3_M"], "NorEx": fs["r1_M_gpt"], "SPIRRIT-HFpEF": fs["r2_M_gpt"], "Add-Aspirin": fs["r3_M_gpt"]}
tq = stats.t.ppf(0.975, 9)
for name, s in src.items():
    m = math.log(s["hr_median"])
    if "between_run_var" in s:
        vb, vs = s["between_run_var"], s["median_sampling_var"]
    else:
        lo, hi = s["calibrated_pooled"]["lo"], s["calibrated_pooled"]["hi"]
        tot = ((math.log(hi) - math.log(lo)) / (2 * tq)) ** 2; vb, vs = 0.0, tot - tau2
    c = m - mu
    h0 = tq * math.sqrt(tau2 + vb + vs); h1 = tq * math.sqrt(tau2 + vb + vs + var_mu)
    wide[name] = {"registered": [math.exp(c), math.exp(c - h0), math.exp(c + h0)], "with_mean_error_uncertainty": [math.exp(c), math.exp(c - h1), math.exp(c + h1)]}
out = {"sum_of_squares": {"agent_reference": ss_ar, "agent_trial": ss_at, "reference_trial": ss_rt, "agent_share_of_agent_trial": ss_ar / ss_at},
       "expected_questions_missed_if_unbiased": exp_miss, "discordant_questions_by_threshold": thr, "per_question": rows,
       "calibration": {"mu": mu, "var_bias": var_b, "mean_sampling_var": vs_mean, "tau2": tau2, "var_mu": var_mu}, "prediction_intervals": wide}
os.makedirs(os.path.join(S2, "paper_analyses_20261128"), exist_ok=True)
json.dump(out, open(os.path.join(S2, "paper_analyses_20261128", "revision_metrics.json"), "w"), indent=1)
print("agent share of SS:", round(ss_ar / ss_at, 4), "| expected misses if unbiased:", round(exp_miss, 2), "| thresholds:", thr)
for q in Q:
    r_ = rows[q]; print(q, "ratio %.2f (%.2f-%.2f)" % (r_["ratio_hr"], r_["ratio_lo"], r_["ratio_hi"]), "p_miss %.2f" % r_["p_miss_if_unbiased"])
for k, v in wide.items():
    print(k, "registered %.2f (%.2f-%.2f)" % tuple(v["registered"]), "| widened %.2f (%.2f-%.2f)" % tuple(v["with_mean_error_uncertainty"]))
