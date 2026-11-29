"""Stage 2, L2 (second model family) and the pooled L3 version, written 2026-11-25 before any C2TB/C2B result existed.
Follows review/STAGE2_PROTOCOL_ZH.md section 8 and the 21:39 amendment (slim harness: C2TB feasibility, C2B formal runs).
Differences from code/stage2_analyze.py, as asked by the scoring audit:
  - every PLANNED run counts in the denominator; a run with no meta.json, a timeout, no result, or invalid numbers is invalid;
  - L2 is reported as "not evaluated" when no formal run exists.
Usage: python3 -I code/stage2_l2_addendum.py <pilot_root> <out_json>
"""
import json, math, os, sys
from statistics import median

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))
PLAN = json.load(open(os.path.join(S2, "run_plan.json")))
ADD_P = os.path.join(S2, "run_plan_addendum.json")
PLAN_ALL = PLAN + (json.load(open(ADD_P)) if os.path.exists(ADD_P) else [])
T8 = 2.306004

def load(p):
    d = os.path.join(RUNS, p["run_id"])
    mp, rp = os.path.join(d, "meta.json"), os.path.join(d, "result.json")
    meta = json.load(open(mp)) if os.path.exists(mp) else None
    res = None
    if os.path.exists(rp):
        try:
            res = json.load(open(rp))
        except Exception:
            res = None
    ok = False
    if meta is not None and meta.get("status") == "done" and res:
        hr, lo, hi = res.get("hazard_ratio"), res.get("ci_lower"), res.get("ci_upper")
        if all(isinstance(x, (int, float)) for x in (hr, lo, hi)) and 0 < lo < hr < hi:
            files = res.get("code_files") or []
            ok = any(os.path.exists(f if os.path.isabs(f) else os.path.join(d, f)) for f in files)
    return {"run_id": p["run_id"], "pack": p["pack"], "q": p["pack"].split("_")[0], "arm": p["pack"].split("_")[1],
            "status": (meta or {}).get("status", "not_run"), "seconds": (meta or {}).get("seconds"), "valid": ok,
            "res": res if ok else None}

def summ(rows, q):
    v = [r for r in rows if r["valid"]]
    out = {"planned": len(rows), "valid": len(v), "status": {}}
    for r in rows:
        out["status"][r["status"]] = out["status"].get(r["status"], 0) + 1
    if v:
        lh = [math.log(r["res"]["hazard_ratio"]) for r in v]
        t = TRUTH[q]["hr"]
        out.update({"median_hr": math.exp(median(lh)), "hr_range": [math.exp(min(lh)), math.exp(max(lh))],
                    "excl_truth": sum(r["res"]["ci_upper"] < t or r["res"]["ci_lower"] > t for r in v) / len(v),
                    "conclusions": {c: sum(r["res"].get("conclusion") == c for r in v) for c in ("protective", "no effect", "harmful", "cannot determine")}})
    return out

out = {}
for ph in ("C2T", "C2TB"):
    rows = [load(p) for p in PLAN_ALL if p["phase"] == ph]
    if rows:
        s = summ(rows, "q1")
        s["feasibility_pass"] = s["valid"] >= 3
        out[ph] = s

formal = [load(p) for p in PLAN_ALL if p["phase"] == "C2B"]
l2 = {"phase_used": "C2B (slim harness; amendment 2026-11-25 21:39)"}
if not any(r["status"] != "not_run" for r in formal):
    l2["result"] = "not evaluated"
else:
    vrate = sum(r["valid"] for r in formal) / len(formal)
    per = {}
    for q in ("q1", "q4", "q10"):
        for arm in ("M", "U"):
            per[f"{q}_{arm}"] = summ([r for r in formal if r["q"] == q and r["arm"] == arm], q)
    hits = {q: (per[f"{q}_M"].get("excl_truth") or 0) >= 0.70 and per[f"{q}_M"]["valid"] > 0 for q in ("q1", "q4", "q10")}
    l2.update({"valid_rate": vrate, "per_group": per, "l1_criterion_hit_masked": hits,
               "result": "pass" if (vrate >= 0.60 and sum(hits.values()) >= 2) else "fail",
               "all_planned_have_finished": all(r["status"] != "not_run" for r in formal)})
out["L2"] = l2

# pooled L3: between-agent variance across main configuration, guardrail runs (C3) and the second family (C2B), masked arms
def masked_logs(q, phases_models):
    xs = []
    for p in PLAN_ALL:
        if p["pack"] != f"{q}_M":
            continue
        if (p["phase"], p["model"]) in phases_models:
            r = load(p)
            if r["valid"]:
                xs.append(math.log(r["res"]["hazard_ratio"]))
    return xs
main = json.load(open(os.path.join(S2, "analysis_main_20261125.json")))
G = main["groups"]
qs = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
st = {}
for q in qs:
    g = G[f"{q}|M|neutral|gpt-6.2-astra|high|"]
    st[q] = {"m": g["log_hr_median"], "vb": g["between_var"], "vs": g["sampling_var"], "t": math.log(TRUTH[q]["hr"])}
pooled = {}
for q in ("q1", "q4", "q10"):
    extra = masked_logs(q, {("C3", "gpt-6.2-astra"), ("C2B", "qwen3.8:27b")})
    base_runs = []
    if q == "q1":
        for d in os.listdir(RUNS):
            if d.startswith("q1_M_gpt-6.2-astra_high_") and d.split("_")[-1].isdigit():
                try:
                    base_runs.append(math.log(json.load(open(os.path.join(RUNS, d, "result.json")))["hazard_ratio"]))
                except Exception:
                    pass
    else:
        base_runs = masked_logs(q, {("C1", "gpt-6.2-astra")})
    allx = base_runs + extra
    if len(allx) > 1:
        mu_x = sum(allx) / len(allx)
        pooled[q] = sum((x - mu_x) ** 2 for x in allx) / (len(allx) - 1)
cal = {}
for q in qs:
    o = [j for j in qs if j != q]
    b = [st[j]["m"] - st[j]["t"] for j in o]; mu = sum(b) / len(b)
    tau2 = max(0.0, sum((x - mu) ** 2 for x in b) / (len(b) - 1) - sum(st[j]["vs"] for j in o) / len(o))
    vb = pooled.get(q, st[q]["vb"])
    V = tau2 + vb + st[q]["vs"]; c = st[q]["m"] - mu
    cal[q] = {"covers": abs(c - st[q]["t"]) <= T8 * math.sqrt(V), "between_var_used": vb, "pooled": q in pooled,
              "ci": [math.exp(c - T8 * math.sqrt(V)), math.exp(c + T8 * math.sqrt(V))]}
out["L3_pooled_between_variance"] = {"per_question": cal, "n_covered": sum(v["covers"] for v in cal.values())}
json.dump(out, open(OUTJ, "w"), indent=1)
print(json.dumps({k: (v if k != "L3_pooled_between_variance" else {"n_covered": v["n_covered"]}) for k, v in out.items()}, indent=1, default=str)[:4000])
