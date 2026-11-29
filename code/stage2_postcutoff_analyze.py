"""Stage 2 add-on P (2026-11-27): summarize the post-cutoff runs and form calibrated intervals, per the specification in
review/STAGE2_PROTOCOL_ZH.md (2026-11-27 12:34). Calibration parameters come only from the ten stage-2 questions with trial
answers (masked arm, main configuration, as in the L3 gate): mean bias mu and between-question variance tau^2 (sampling
variance subtracted), here estimated from all ten questions because P1-P3 are new questions; interval
(log median - mu) +/- t_9 * sqrt(tau^2 + between-run variance + median sampling variance).
An exploratory version uses only the four prescription-drug questions (Q8-Q11; t_3).
Usage: python3 -I code/stage2_postcutoff_analyze.py <pilot_root> <out_json> [STAREE all-cause HR lo hi]
"""
import glob, json, math, os, statistics as st, sys
from scipy import stats

PILOT, OUT = sys.argv[1], sys.argv[2]
S2 = os.path.join(PILOT, "stage2")
STAREE = tuple(float(x) for x in sys.argv[3:6]) if len(sys.argv) >= 6 else None
TRUTH_P = {"p1": STAREE, "p2": (1.11, 0.86, 1.43), "p3": None}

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

P_ALL = params(cal_q)
P_RX = params(["q8", "q9", "q10", "q11"])
ref = json.load(open(os.path.join(S2, "postcutoff_reference_20261127.json")))
REF = {"p1": ref["P1_STAREE"]["hr"], "p2": ref["P2_ATTACK"]["hr"], "p3": ref["P3_PREVENTABLE"]["hr"]}

out = {"calibration_params": {"pooled_10": {"mu": P_ALL[0], "tau2": P_ALL[1], "df": P_ALL[2]},
                              "drugs_4_exploratory": {"mu": P_RX[0], "tau2": P_RX[1], "df": P_RX[2]}},
       "packs": {}}
for pid in ("p1_M", "p1_U", "p2_M", "p2_U", "p3_M", "p3_U"):
    q = pid[:2]
    rows = []
    for d in sorted(glob.glob(os.path.join(PILOT, "runs", f"s2_{pid}_gpt-6.2-astra_high_*"))):
        rp = os.path.join(d, "result.json")
        meta = json.load(open(os.path.join(d, "meta.json")))
        if meta.get("status") != "done" or not os.path.exists(rp):
            continue
        r = json.load(open(rp))
        if not all(isinstance(r.get(k), (int, float)) and r.get(k) > 0 for k in ("hazard_ratio", "ci_lower", "ci_upper")):
            continue
        rows.append({"hr": r["hazard_ratio"], "lo": r["ci_lower"], "hi": r["ci_upper"], "conclusion": r["conclusion"],
                     "se": (math.log(r["ci_upper"]) - math.log(r["ci_lower"])) / 3.92})
    lh = [math.log(x["hr"]) for x in rows]
    m = st.median(lh)
    vb = st.variance(lh) if len(lh) > 1 else 0.0
    vs = st.median(x["se"] ** 2 for x in rows)
    s = {"valid": len(rows), "hr_median": math.exp(m), "hr_min": min(x["hr"] for x in rows), "hr_max": max(x["hr"] for x in rows),
         "distinct_hr_3dp": len(set(round(x["hr"], 3) for x in rows)),
         "conclusions": {c: sum(x["conclusion"] == c for x in rows) for c in ("protective", "no effect", "harmful", "cannot determine")},
         "sig_protective": sum(x["hi"] < 1 for x in rows), "sig_harmful": sum(x["lo"] > 1 for x in rows),
         "agent_minus_reference_log": m - math.log(REF[q])}
    tr = TRUTH_P[q]
    if tr:
        s["truth"] = tr
        s["ci_excludes_truth"] = sum((x["hi"] < tr[0]) or (x["lo"] > tr[0]) for x in rows)
        s["ci_covers_truth"] = sum(x["lo"] <= tr[0] <= x["hi"] for x in rows)
    for lab, (mu, tau2, df) in (("calibrated_pooled", P_ALL), ("calibrated_drugs_exploratory", P_RX)):
        c = m - mu
        half = stats.t.ppf(0.975, df) * math.sqrt(tau2 + vb + vs)
        s[lab] = {"hr": math.exp(c), "lo": math.exp(c - half), "hi": math.exp(c + half)}
        if tr:
            s[lab]["covers_truth"] = math.exp(c - half) <= tr[0] <= math.exp(c + half)
    out["packs"][pid] = s
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps(out["calibration_params"], indent=1))
for pid, s in out["packs"].items():
    print(pid, f"median {s['hr_median']:.3f} ({s['hr_min']:.3f}-{s['hr_max']:.3f}) distinct {s['distinct_hr_3dp']} sigP {s['sig_protective']}/{s['valid']}",
          "concl", s["conclusions"], f"| agent-ref {s['agent_minus_reference_log']:+.3f}",
          "| excl truth", s.get("ci_excludes_truth"), "| cal pooled", {k: round(v, 3) if isinstance(v, float) else v for k, v in s["calibrated_pooled"].items()},
          "| cal drugs", {k: round(v, 3) if isinstance(v, float) else v for k, v in s["calibrated_drugs_exploratory"].items()})
