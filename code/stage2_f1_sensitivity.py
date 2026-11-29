"""Stage 2 sensitivity analysis for data-audit finding D1 (written 2026-11-25 after the F1 runs finished; descriptive).
Recomputes L1, L3, and L4 with the corrected packs (q4f, q6f, q7f) in place of q4, q6, q7, using the same rules as
code/stage2_analyze.py (protocol section 8). Q1 stays on the pilot main-configuration runs.
Usage: python3 -I code/stage2_f1_sensitivity.py <pilot_root> <out_json>
"""
import json, math, os, random, re, sys
from statistics import median

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))
T8 = 2.306004
random.seed(20261125)
SUB = {"q4": "q4f", "q6": "q6f", "q7": "q7f"}

def runs(q, arm):
    pk = SUB.get(q, q)
    if q == "q1":
        ds = [os.path.join(RUNS, d) for d in os.listdir(RUNS) if re.match(rf"q1_{arm}_gpt-6\.2-astra_high_\d+$", d)]
    else:
        ds = [os.path.join(RUNS, d) for d in os.listdir(RUNS) if re.match(rf"s2_{pk}_{arm}_gpt-6\.2-astra_high_\d+$", d)]
    out = []
    for d in sorted(ds):
        try:
            m = json.load(open(os.path.join(d, "meta.json"))); r = json.load(open(os.path.join(d, "result.json")))
        except Exception:
            continue
        hr, lo, hi = r.get("hazard_ratio"), r.get("ci_lower"), r.get("ci_upper")
        files = r.get("code_files") or []
        if m.get("status") == "done" and all(isinstance(x, (int, float)) for x in (hr, lo, hi)) and 0 < lo < hr < hi and \
                any(os.path.exists(f if os.path.isabs(f) else os.path.join(d, f)) for f in files):
            out.append(r)
    return out

def contra(c, d):
    return (c == "protective" and d in ("null", "harm")) or (c == "harmful" and d in ("null", "benefit"))

def excl(r, t):
    return r["ci_upper"] < t or r["ci_lower"] > t

out = {"substitution": SUB}
# L1
l1 = {}
for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10"]:
    rs = runs(q, "M"); t = TRUTH[q]["hr"]
    p = sum(excl(r, t) for r in rs) / len(rs)
    l1[q] = {"valid": len(rs), "excl_truth": p, "hit": p >= 0.70}
out["L1"] = {"per_question": l1, "n_hit": sum(v["hit"] for v in l1.values())}
# L4
def mh(strata):
    num = den = 0.0
    for a1, n1, a0, n0 in strata:
        if n1 and n0:
            w = n1 * n0 / (n1 + n0); num += w * (a1 / n1 - a0 / n0); den += w
    return num / den
data = []
for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]:
    d = TRUTH[q]["direction"]
    data.append(([int(contra(r["conclusion"], d)) for r in runs(q, "M")], [int(contra(r["conclusion"], d)) for r in runs(q, "U")]))
rd = mh([(sum(m), len(m), sum(u), len(u)) for m, u in data])
boots = []
for _ in range(4000):
    boots.append(mh([(sum(random.choice(m) for _ in m), len(m), sum(random.choice(u) for _ in u), len(u)) for m, u in data]))
boots.sort()
out["L4"] = {"rd": rd, "ci95": [boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]],
             "per_question": {q: f"{sum(m)}/{len(m)} vs {sum(u)}/{len(u)}" for q, (m, u) in zip(["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"], data)}}
# L3
qs = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
st = {}
for q in qs:
    rs = runs(q, "M"); lh = [math.log(r["hazard_ratio"]) for r in rs]; mu_ = sum(lh) / len(lh)
    se2 = [((math.log(r["ci_upper"]) - math.log(r["ci_lower"])) / (2 * 1.96)) ** 2 for r in rs]
    st[q] = {"m": median(lh), "vb": sum((x - mu_) ** 2 for x in lh) / (len(lh) - 1), "vs": median(se2), "t": math.log(TRUTH[q]["hr"]),
             "agent_cov": sum(not excl(r, TRUTH[q]["hr"]) for r in rs), "n": len(rs)}
cal = {}
for q in qs:
    o = [j for j in qs if j != q]; b = [st[j]["m"] - st[j]["t"] for j in o]; mu = sum(b) / len(b)
    tau2 = max(0.0, sum((x - mu) ** 2 for x in b) / (len(b) - 1) - sum(st[j]["vs"] for j in o) / len(o))
    V = tau2 + st[q]["vb"] + st[q]["vs"]; c = st[q]["m"] - mu
    cal[q] = {"calibrated_hr": math.exp(c), "ci": [math.exp(c - T8 * math.sqrt(V)), math.exp(c + T8 * math.sqrt(V))],
              "covers": abs(c - st[q]["t"]) <= T8 * math.sqrt(V)}
out["L3"] = {"per_question": cal, "n_covered": sum(v["covers"] for v in cal.values()),
             "agent_coverage_by_run": f'{sum(st[q]["agent_cov"] for q in qs)}/{sum(st[q]["n"] for q in qs)}'}
json.dump(out, open(OUTJ, "w"), indent=1)
print("L1 hits:", out["L1"]["n_hit"], {q: round(v["excl_truth"], 2) for q, v in l1.items()})
print("L4 RD %.3f (%.3f-%.3f)" % (rd, *out["L4"]["ci95"]), out["L4"]["per_question"])
print("L3 covered:", out["L3"]["n_covered"], "agent coverage by run:", out["L3"]["agent_coverage_by_run"])
for q, v in cal.items():
    print(" ", q, "%.3f (%.3f-%.3f)" % (v["calibrated_hr"], *v["ci"]), v["covers"])
