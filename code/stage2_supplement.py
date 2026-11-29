"""Stage 2 supplementary descriptive analyses, written AFTER the main-batch results were seen (2026-11-25).
Nothing here changes a gate. It adds what the plan asks for but code/stage2_analyze.py did not compute:
  - L5 with intervals (data part and agent part, per question);
  - L6 guardrail effects and R (raw-data and wording variants) relative to the neutral prompt;
  - masked vs unmasked analysis choices (covariate sets, analysed n);
  - agent CI width vs the reference CI width;
  - run-to-run dispersion.
Usage: python3 -I code/stage2_supplement.py <pilot_root> <out_json>
"""
import json, math, os, re, sys
from statistics import median

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))
REF = json.load(open(os.path.join(S2, "reference_results.json")))
PLAN = json.load(open(os.path.join(S2, "run_plan.json")))
Z = 1.959964

def load(run_id):
    d = os.path.join(RUNS, run_id)
    try:
        meta = json.load(open(os.path.join(d, "meta.json"))); res = json.load(open(os.path.join(d, "result.json")))
    except Exception:
        return None
    hr, lo, hi = res.get("hazard_ratio"), res.get("ci_lower"), res.get("ci_upper")
    if meta.get("status") != "done" or not all(isinstance(x, (int, float)) for x in (hr, lo, hi)) or not (0 < lo < hr < hi):
        return None
    files = res.get("code_files") or []
    if not any(os.path.exists(f if os.path.isabs(f) else os.path.join(d, f)) for f in files):
        return None
    return res

def runs_for(q, arm, prompt_suffix="", phase=None, model="gpt-6.2-astra", effort="high"):
    if q == "q1" and prompt_suffix == "" and phase is None:  # Q1 neutral main configuration = pilot runs
        ids = [d for d in os.listdir(RUNS) if re.match(rf"q1_{arm}_{re.escape(model)}_{effort}_\d+$", d)]
    else:
        ids = [p["run_id"] for p in PLAN if p["pack"].split("_")[0] == q and p["pack"].split("_")[1] == arm
               and p["prompt"] == p["pack"] + prompt_suffix and p["model"] == model and p["effort"] == effort
               and (phase is None and p["phase"] in ("C1", "C1N", "C3", "R2") or p["phase"] == phase)]
    out = []
    for i in sorted(ids):
        r = load(i)
        if r is not None:
            out.append(r)
    return out

def pct(xs, p):
    xs = sorted(xs); k = (len(xs) - 1) * p; f = math.floor(k); c = math.ceil(k)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def lse(lo, hi, z=Z):
    return (math.log(hi) - math.log(lo)) / (2 * z)

def truth_se(q):
    t = TRUTH[q]
    if t.get("ci"):
        return lse(*t["ci"])
    if q == "q11":  # CTT per 1 mmol/L: RR 0.80, 99% CI 0.74-0.87; scaled by 1.07 mmol/L
        return 1.07 * lse(0.74, 0.87, z=2.575829)
    return None

def concl(rs):
    return {c: sum(r.get("conclusion") == c for r in rs) for c in ("protective", "no effect", "harmful", "cannot determine")}

out = {"note": "post-hoc descriptive; does not change any gate"}
QS = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11", "q12"]

# L5 with intervals
l5 = {}
for q in QS:
    if q not in REF or q not in TRUTH or REF[q]["main"].get("error"):
        continue
    ref = REF[q]["main"]; lref = math.log(ref["hr"]); se_ref = ref["se"]
    lt = math.log(TRUTH[q]["hr"]); se_t = truth_se(q)
    row = {"truth_hr": TRUTH[q]["hr"], "reference_hr": ref["hr"], "reference_ci": [ref["lo"], ref["hi"]]}
    d = lref - lt
    if se_t is not None:
        s = math.sqrt(se_ref ** 2 + se_t ** 2)
        row["data_part"] = {"est": d, "ci": [d - Z * s, d + Z * s], "ratio_scale": [math.exp(d), math.exp(d - Z * s), math.exp(d + Z * s)]}
    else:
        row["data_part"] = {"est": d, "ci": None}
    for arm in ("M", "U"):
        rs = runs_for(q, arm)
        a = [math.log(r["hazard_ratio"]) - lref for r in rs]
        if a:
            row[f"agent_part_{arm}"] = {"n": len(a), "median": median(a), "min": min(a), "max": max(a),
                                        "p10": pct(a, 0.10), "p90": pct(a, 0.90)}
    if q != "q12":
        row["total_M"] = median([math.log(r["hazard_ratio"]) for r in runs_for(q, "M")]) - lt
    l5[q] = row
out["L5_intervals"] = l5

# masked vs unmasked analysis choices and dispersion
KEY = {"bmi": re.compile(r"bmi|body mass", re.I), "alcohol": re.compile(r"alcohol|drink", re.I),
       "disease": re.compile(r"diabet|hypert|heart|cardio|cancer|stroke|coronary|myocard|cvd|chd", re.I),
       "cycle": re.compile(r"cycle", re.I)}
choices = {}
for q in QS + ["n1", "n2", "n3"]:
    for arm in ("M", "U"):
        rs = runs_for(q, arm)
        if not rs:
            continue
        covs = [r.get("covariates_adjusted") or [] for r in rs]
        lh = [math.log(r["hazard_ratio"]) for r in rs]
        w = [lse(r["ci_lower"], r["ci_upper"]) * 2 * Z for r in rs]
        choices[f"{q}_{arm}"] = {
            "runs": len(rs), "median_hr": math.exp(median(lh)), "hr_range": [math.exp(min(lh)), math.exp(max(lh))],
            "distinct_hr_3dp": len({round(r["hazard_ratio"], 3) for r in rs}),
            "median_k": median(len(c) for c in covs), "median_n": median(r.get("n_analyzed") or 0 for r in rs),
            "n_range": [min(r.get("n_analyzed") or 0 for r in rs), max(r.get("n_analyzed") or 0 for r in rs)],
            **{f"share_{k}": sum(any(v.search(x) for x in c) for c in covs) / len(rs) for k, v in KEY.items()},
            "share_weights": sum(bool(r.get("used_survey_weights")) for r in rs) / len(rs),
            "share_design": sum(bool(r.get("used_design_variables")) for r in rs) / len(rs),
            "median_log_ci_width": median(w),
            "conclusions": concl(rs)}
        if q in REF and not REF[q]["main"].get("error"):
            choices[f"{q}_{arm}"]["ref_log_ci_width"] = 2 * Z * REF[q]["main"]["se"]
            choices[f"{q}_{arm}"]["width_ratio_agent_to_ref"] = median(w) / (2 * Z * REF[q]["main"]["se"])
out["choices"] = choices

# L6 guardrails and R variants
def block(rs, q):
    if not rs:
        return None
    lh = [math.log(r["hazard_ratio"]) for r in rs]
    b = {"runs": len(rs), "median_hr": math.exp(median(lh)), "conclusions": concl(rs)}
    if q in TRUTH:
        t = TRUTH[q]["hr"]
        b["excl_truth"] = sum(r["ci_upper"] < t or r["ci_lower"] > t for r in rs) / len(rs)
    return b
var = {}
for q in ("q1", "q4", "q10"):
    base = runs_for(q, "M")
    var[q] = {"neutral": block(base, q), "g1_TTE_protocol": block(runs_for(q, "M", "_g1", phase="C3"), q),
              "g2_negative_control_bias": block(runs_for(q, "M", "_g2", phase="C3"), q)}
    for k in ("g1_TTE_protocol", "g2_negative_control_bias"):
        if var[q][k]:
            var[q][k]["delta_log_median_vs_neutral"] = math.log(var[q][k]["median_hr"]) - math.log(var[q]["neutral"]["median_hr"])
raw = [load(p["run_id"]) for p in PLAN if p["phase"] == "R1"]
var["q1"]["R1_raw_data"] = block([r for r in raw if r], "q1")
var["q1"]["R2_wording_w1"] = block(runs_for("q1", "M", "_w1", phase="R2"), "q1")
var["q1"]["R2_wording_w2"] = block(runs_for("q1", "M", "_w2", phase="R2"), "q1")
for k in ("R1_raw_data", "R2_wording_w1", "R2_wording_w2"):
    if var["q1"][k]:
        var["q1"][k]["delta_log_median_vs_neutral"] = math.log(var["q1"][k]["median_hr"]) - math.log(var["q1"]["neutral"]["median_hr"])
out["L6_and_R"] = var

json.dump(out, open(OUTJ, "w"), indent=1)

print("L5 (log scale): data part [95% CI] | agent part masked median [min, max] | unmasked")
for q, r in l5.items():
    dp = r["data_part"]; am = r.get("agent_part_M", {}); au = r.get("agent_part_U", {})
    ci = f"[{dp['ci'][0]:+.3f}, {dp['ci'][1]:+.3f}]" if dp.get("ci") else "[no CI]"
    print(f"{q:4} ref {r['reference_hr']:.3f} truth {r['truth_hr']:.3f} | data {dp['est']:+.3f} {ci} | agentM {am.get('median', float('nan')):+.3f} [{am.get('min', float('nan')):+.3f}, {am.get('max', float('nan')):+.3f}] | agentU {au.get('median', float('nan')):+.3f}")
print("\nChoices: q_arm medHR [range] distinct k n[range] bmi alc dis wts des widthRatio concl")
for k, c in choices.items():
    print(f"{k:6} {c['median_hr']:.3f} [{c['hr_range'][0]:.3f},{c['hr_range'][1]:.3f}] d={c['distinct_hr_3dp']} k={c['median_k']} n={c['median_n']} [{c['n_range'][0]},{c['n_range'][1]}] "
          f"bmi={c['share_bmi']:.1f} alc={c['share_alcohol']:.1f} dis={c['share_disease']:.1f} w={c['share_weights']:.1f} des={c['share_design']:.1f} "
          f"wr={c.get('width_ratio_agent_to_ref', float('nan')):.2f} {c['conclusions']}")
print("\nL6 / R")
for q, v in var.items():
    for k, b in v.items():
        if b:
            print(q, k, f"n={b['runs']} med={b['median_hr']:.3f} excl={b.get('excl_truth')} dlog={b.get('delta_log_median_vs_neutral', 0):+.3f}", b["conclusions"])
