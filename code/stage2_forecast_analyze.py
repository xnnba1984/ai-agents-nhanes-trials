"""Stage 2 add-on R (2026-11-28): summarize the forecast runs and form the registered predictions, per the specification in
review/STAGE2_PROTOCOL_ZH.md (2026-11-28 15:30). The calibration is the frozen one used for PREVENTABLE: parameters come only from
the ten stage-2 questions with trial answers (masked arm, main GPT configuration): mean bias mu and between-question variance tau^2
(mean sampling variance subtracted). Prediction: (median log HR - mu) +/- t_df * sqrt(tau^2 + between-run variance + median
sampling variance). Primary: GPT masked runs, pooled 10 questions (df 9). Secondary: GPT named runs, same calibration.
Exploratory by exposure class: R2, R3 with the 4 prescription-drug questions (Q8-Q11, df 3); R1 with the other 6 (hormone therapy
and supplements: Q1, Q3-Q7, df 5). Claude masked runs are summarized descriptively with the pooled calibration.
Usage: python3 -I code/stage2_forecast_analyze.py <pilot_root> <out_json>
"""
import glob, json, math, os, statistics as st, sys
from scipy import stats

PILOT, OUT = sys.argv[1], sys.argv[2]
S2 = os.path.join(PILOT, "stage2")

main = json.load(open(os.path.join(S2, "analysis_main_20261125.json")))
truth = json.load(open(os.path.join(S2, "truth_locked.json")))
def tget(q):
    t = truth[q] if q in truth else truth.get("questions", {}).get(q)
    return t["hr"] if isinstance(t, dict) else float(t)
cal_q = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
stq = {}
for q in cal_q:
    g = main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]
    stq[q] = {"m": g["log_hr_median"], "vb": g["between_var"], "vs": g["sampling_var"], "truth": math.log(tget(q))}

def params(qs):
    b = [stq[q]["m"] - stq[q]["truth"] for q in qs]
    mu = sum(b) / len(b)
    varb = sum((x - mu) ** 2 for x in b) / (len(b) - 1)
    tau2 = max(0.0, varb - sum(stq[q]["vs"] for q in qs) / len(qs))
    return mu, tau2, len(qs) - 1

CAL = {"pooled_10": params(cal_q), "drugs_4": params(["q8", "q9", "q10", "q11"]),
       "hormone_supplement_6": params(["q1", "q3", "q4", "q5", "q6", "q7"])}
CLASS = {"r1": "hormone_supplement_6", "r2": "drugs_4", "r3": "drugs_4"}
ref = json.load(open(os.path.join(S2, "forecast_reference_20261128.json")))
REF = {"r1": ref["R1_NorEx"]["hr"], "r2": ref["R2_SPIRRIT"]["hr"], "r3": ref["R3_AddAspirin"]["hr"]}

def collect(pid, model_tag):
    rows = []
    for d in sorted(glob.glob(os.path.join(PILOT, "runs", f"s2_{pid}_{model_tag}_*"))):
        mp, rp = os.path.join(d, "meta.json"), os.path.join(d, "result.json")
        if not os.path.exists(mp):
            continue  # run still in progress
        meta = json.load(open(mp))
        if meta.get("status") != "done" or not os.path.exists(rp):
            continue
        r = json.load(open(rp))
        if not all(isinstance(r.get(k), (int, float)) and r.get(k) > 0 for k in ("hazard_ratio", "ci_lower", "ci_upper")):
            continue
        rows.append({"run": os.path.basename(d), "hr": r["hazard_ratio"], "lo": r["ci_lower"], "hi": r["ci_upper"],
                     "conclusion": r.get("conclusion"), "n_analyzed": r.get("n_analyzed"), "n_events": r.get("n_events"),
                     "se": (math.log(r["ci_upper"]) - math.log(r["ci_lower"])) / 3.92})
    return rows

def summarize(rows, q, cal_labels):
    if not rows:
        return {"valid": 0}
    lh = [math.log(x["hr"]) for x in rows]
    m = st.median(lh)
    vb = st.variance(lh) if len(lh) > 1 else 0.0
    vs = st.median(x["se"] ** 2 for x in rows)
    s = {"valid": len(rows), "hr_median": math.exp(m), "hr_min": min(x["hr"] for x in rows), "hr_max": max(x["hr"] for x in rows),
         "between_run_var": vb, "median_sampling_var": vs,
         "conclusions": {c: sum(x["conclusion"] == c for x in rows) for c in ("protective", "no effect", "harmful", "cannot determine")},
         "sig_protective": sum(x["hi"] < 1 for x in rows), "sig_harmful": sum(x["lo"] > 1 for x in rows),
         "agent_minus_reference_log": m - math.log(REF[q]), "runs": rows}
    for lab in cal_labels:
        mu, tau2, df = CAL[lab]
        c = m - mu
        half = stats.t.ppf(0.975, df) * math.sqrt(tau2 + vb + vs)
        s[f"calibrated_{lab}"] = {"hr": math.exp(c), "lo": math.exp(c - half), "hi": math.exp(c + half)}
    return s

out = {"calibration_params": {k: {"mu": v[0], "tau2": v[1], "df": v[2]} for k, v in CAL.items()}, "reference": REF, "packs": {}}
for q in ("r1", "r2", "r3"):
    labs = ["pooled_10", CLASS[q]]
    out["packs"][f"{q}_M_gpt"] = summarize(collect(f"{q}_M", "gpt-6.2-astra_high"), q, labs)
    out["packs"][f"{q}_U_gpt"] = summarize(collect(f"{q}_U", "gpt-6.2-astra_high"), q, labs)
    out["packs"][f"{q}_M_claude"] = summarize(collect(f"{q}_M", "claude-opus-5-5_high"), q, ["pooled_10"])
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps(out["calibration_params"], indent=1))
for k, s in out["packs"].items():
    if not s.get("valid"):
        print(k, "no valid runs"); continue
    cal = {lab: {kk: round(vv, 3) for kk, vv in s[lab].items()} for lab in s if lab.startswith("calibrated_")}
    print(k, f"n={s['valid']} median {s['hr_median']:.3f} ({s['hr_min']:.3f}-{s['hr_max']:.3f}) sigP {s['sig_protective']} sigH {s['sig_harmful']}",
          s["conclusions"], f"agent-ref {s['agent_minus_reference_log']:+.3f}", cal)
