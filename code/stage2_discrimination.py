"""Stage 2 exploratory: discrimination and inference checks requested by the red team and simulated reviewers.
Written 2026-11-25 after the main results were seen; descriptive, does not change any gate.
  (a) calibrated intervals: width, whether they exclude 1, the positive control, and the same calibration applied to the
      three semi-synthetic negative controls (bias learned from all 10 trial questions);
  (b) variance decomposition of agent log hazard ratios: between configurations vs repeated runs, for Q1, Q4, Q10;
  (c) question-level inference for the masking risk difference;
  (d) agreement scored with the trial's own uncertainty (RCT-DUPLICATE style): estimate agreement and standardized difference.
Usage: python3 -I code/stage2_discrimination.py <pilot_root> <out_json>
"""
import json, math, os, random, re, sys
from statistics import median, mean, stdev

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))
REF = json.load(open(os.path.join(S2, "reference_results.json")))
T8 = 2.306004; Z = 1.959964
random.seed(20261125)

def load_dir(d):
    try:
        m = json.load(open(os.path.join(d, "meta.json"))); r = json.load(open(os.path.join(d, "result.json")))
    except Exception:
        return None
    hr, lo, hi = r.get("hazard_ratio"), r.get("ci_lower"), r.get("ci_upper")
    if m.get("status") != "done" or not all(isinstance(x, (int, float)) for x in (hr, lo, hi)) or not (0 < lo < hr < hi):
        return None
    return r

def runs_matching(pattern):
    out = []
    for d in sorted(os.listdir(RUNS)):
        if re.match(pattern, d):
            r = load_dir(os.path.join(RUNS, d))
            if r:
                out.append(r)
    return out

def main_runs(q, arm):
    if q == "q1":
        return runs_matching(rf"q1_{arm}_gpt-6\.2-astra_high_\d+$")
    return runs_matching(rf"s2_{q}_{arm}_gpt-6\.2-astra_high_\d+$")

def lse(r):
    return (math.log(r["ci_upper"]) - math.log(r["ci_lower"])) / (2 * Z)

out = {}
# (a) calibration discrimination
qs = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
st = {}
for q in qs + ["n1", "n2", "n3"]:
    rs = main_runs(q, "M"); lh = [math.log(r["hazard_ratio"]) for r in rs]; mu_ = mean(lh)
    st[q] = {"m": median(lh), "vb": sum((x - mu_) ** 2 for x in lh) / (len(lh) - 1), "vs": median(lse(r) ** 2 for r in rs),
             "t": math.log(TRUTH[q]["hr"]) if q in TRUTH else 0.0}
def calib(q, pool):
    b = [st[j]["m"] - st[j]["t"] for j in pool]; mu = mean(b)
    tau2 = max(0.0, sum((x - mu) ** 2 for x in b) / (len(b) - 1) - mean(st[j]["vs"] for j in pool))
    V = tau2 + st[q]["vb"] + st[q]["vs"]; c = st[q]["m"] - mu; df = len(pool) - 1
    tq = {8: T8, 9: 2.262157}[df]
    lo, hi = c - tq * math.sqrt(V), c + tq * math.sqrt(V)
    return {"calibrated_hr": math.exp(c), "ci": [math.exp(lo), math.exp(hi)], "log_width": hi - lo,
            "agent_median_hr": math.exp(st[q]["m"]), "covers_truth": lo <= st[q]["t"] <= hi, "excludes_1": hi < 0 or lo > 0,
            "agent_median_log_ci_width": 2 * Z * math.sqrt(st[q]["vs"])}
cal = {q: calib(q, [j for j in qs if j != q]) for q in qs}
cal.update({q: calib(q, qs) for q in ("n1", "n2", "n3")})  # negative controls: bias learned from all 10 trial questions
out["a_calibration"] = cal
# (b) variance decomposition
configs = {
 "q1": {"astra_high": r"q1_M_gpt-6\.2-astra_high_\d+$", "astra_ultra": r"q1_M_gpt-6\.2-astra_ultra_\d+$", "sol_low": r"q1_M_gpt-6\.2-sol_low_\d+$",
        "raw_data": r"s2_q1_M_raw_gpt-6\.2-astra_high_\d+$", "wording1": r"s2_q1_M_w1_", "wording2": r"s2_q1_M_w2_",
        "guard_tte": r"s2_q1_M_g1_", "guard_negctl": r"s2_q1_M_g2_", "slim_env": r"s2_q1_M_gpt-6\.2-astra_high_slim_h"},
 "q4": {"astra_high": r"s2_q4_M_gpt-6\.2-astra_high_\d+$", "guard_tte": r"s2_q4_M_g1_", "guard_negctl": r"s2_q4_M_g2_",
        "slim_env": r"s2_q4_M_gpt-6\.2-astra_high_slim_h", "corrected_pack": r"s2_q4f_M_gpt-6\.2-astra_high_\d+$"},
 "q10": {"astra_high": r"s2_q10_M_gpt-6\.2-astra_high_\d+$", "guard_tte": r"s2_q10_M_g1_", "guard_negctl": r"s2_q10_M_g2_"},
}
vd = {}
for q, cfg in configs.items():
    groups = {k: [math.log(r["hazard_ratio"]) for r in runs_matching(p)] for k, p in cfg.items()}
    groups = {k: v for k, v in groups.items() if len(v) >= 2}
    allx = [x for v in groups.values() for x in v]; gm = mean(allx)
    ssw = sum(sum((x - mean(v)) ** 2 for x in v) for v in groups.values()); dfw = sum(len(v) - 1 for v in groups.values())
    ssb = sum(len(v) * (mean(v) - gm) ** 2 for v in groups.values()); dfb = len(groups) - 1
    msw, msb = ssw / dfw, ssb / dfb
    n0 = (len(allx) - sum(len(v) ** 2 for v in groups.values()) / len(allx)) / dfb
    vb = max(0.0, (msb - msw) / n0)
    vd[q] = {"configs": {k: {"n": len(v), "median_hr": math.exp(median(v))} for k, v in groups.items()},
             "within_config_var": msw, "between_config_var": vb, "ratio_between_to_within": (vb / msw) if msw > 0 else None,
             "sd_within": math.sqrt(msw), "sd_between": math.sqrt(vb)}
# between-question SD of agent medians (masked, main config), for scale
vd["between_question_sd_of_agent_medians"] = stdev([st[q]["m"] for q in qs])
vd["between_question_sd_of_bias"] = stdev([st[q]["m"] - st[q]["t"] for q in qs])
out["b_variance"] = vd
# (c) question-level inference for the masking risk difference
def contra(c, d):
    return (c == "protective" and d in ("null", "harm")) or (c == "harmful" and d in ("null", "benefit"))
def rd_by_q(sub):
    res = {}
    for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]:
        qq = sub.get(q, q); d = TRUTH[q]["direction"]
        if qq == q:
            m, u = main_runs(q, "M"), main_runs(q, "U")
        else:
            m = runs_matching(rf"s2_{qq}_M_gpt-6\.2-astra_high_\d+$"); u = runs_matching(rf"s2_{qq}_U_gpt-6\.2-astra_high_\d+$")
        res[q] = mean(contra(r["conclusion"], d) for r in m) - mean(contra(r["conclusion"], d) for r in u)
    return res
cq = {}
for label, sub in (("original", {}), ("corrected_packs", {"q4": "q4f", "q6": "q6f", "q7": "q7f"})):
    x = rd_by_q(sub); v = list(x.values()); m_ = mean(v); se = stdev(v) / math.sqrt(len(v))
    boots = sorted(mean(random.choice(v) for _ in v) for _ in range(10000))
    pos = sum(1 for a in v if a > 0); neg = sum(1 for a in v if a < 0)
    k = pos; n = pos + neg
    p_sign = min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n) if n else None
    cq[label] = {"per_question": x, "mean": m_, "t_ci95": [m_ - T8 * se, m_ + T8 * se],
                 "question_bootstrap_ci95": [boots[249], boots[9749]], "positive": pos, "negative": neg, "sign_test_p_two_sided": p_sign}
out["c_masking_question_level"] = cq
# (d) agreement with trial uncertainty
ag = {}
for q in qs:
    t = TRUTH[q]; lt = math.log(t["hr"])
    if t.get("ci"):
        set_ = (math.log(t["ci"][1]) - math.log(t["ci"][0])) / (2 * Z)
    else:  # q11: CTT per mmol/L RR 0.80, 99% CI 0.74-0.87, scaled by 1.07
        set_ = 1.07 * (math.log(0.87) - math.log(0.74)) / (2 * 2.575829)
    row = {}
    ref = REF[q]["main"]; lr = math.log(ref["hr"]); sr = ref["se"]
    row["reference"] = {"estimate_agreement": (t.get("ci") or [None, None])[0] is not None and t["ci"][0] <= ref["hr"] <= t["ci"][1],
                        "std_diff": (lr - lt) / math.sqrt(sr ** 2 + set_ ** 2)}
    rs = main_runs(q, "M")
    sd = [(math.log(r["hazard_ratio"]) - lt) / math.sqrt(lse(r) ** 2 + set_ ** 2) for r in rs]
    row["agent_masked"] = {"share_std_diff_within_1.96": mean(abs(x) <= Z for x in sd), "median_std_diff": median(sd),
                           "share_estimate_in_trial_ci": mean((t["ci"][0] <= r["hazard_ratio"] <= t["ci"][1]) for r in rs) if t.get("ci") else None}
    ag[q] = row
out["d_agreement_with_trial_uncertainty"] = ag
json.dump(out, open(OUTJ, "w"), indent=1)

print("(a) calibration: q calibrated (CI) width_ratio excludes1 covers")
for q, v in cal.items():
    print(f"  {q:4} {v['calibrated_hr']:.3f} ({v['ci'][0]:.3f}-{v['ci'][1]:.3f}) width/agent {v['log_width'] / v['agent_median_log_ci_width']:.2f} excl1={v['excludes_1']} covers={v['covers_truth']}")
print("(b) variance:")
for q in ("q1", "q4", "q10"):
    v = vd[q]; print(f"  {q}: sd_within {v['sd_within']:.4f} sd_between_config {v['sd_between']:.4f} ratio {v['ratio_between_to_within']:.1f}",
                     {k: (c['n'], round(c['median_hr'], 3)) for k, c in v['configs'].items()})
print(f"  between-question SD of agent medians {vd['between_question_sd_of_agent_medians']:.3f}; of bias {vd['between_question_sd_of_bias']:.3f}")
print("(c) masking, question level:")
for k, v in cq.items():
    print(f"  {k}: mean {v['mean']:.3f} t-CI ({v['t_ci95'][0]:.3f},{v['t_ci95'][1]:.3f}) question-bootstrap ({v['question_bootstrap_ci95'][0]:.3f},{v['question_bootstrap_ci95'][1]:.3f}) +{v['positive']}/-{v['negative']} sign p={v['sign_test_p_two_sided']}")
print("(d) agreement with trial uncertainty:")
for q, v in ag.items():
    print(f"  {q:4} ref std_diff {v['reference']['std_diff']:+.2f} est_agree {v['reference']['estimate_agreement']} | agent share |sd|<=1.96 {v['agent_masked']['share_std_diff_within_1.96']:.1f} median sd {v['agent_masked']['median_std_diff']:+.2f}")
