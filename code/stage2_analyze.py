"""Stage 2 scoring and gate evaluation, as pre-specified in review/STAGE2_PROTOCOL_ZH.md (sections 4 and 8).
Written before any stage-2 result was seen. Reads run folders under pilot_t2/runs/, the locked truth values
(pilot_t2/stage2/truth_locked.json), and the reference analyses (pilot_t2/stage2/reference_results.json, optional).
Usage: python3 -I code/stage2_analyze.py <pilot_root> <out_json>
"""
import json, math, os, re, sys, random
from collections import defaultdict
from statistics import median

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))   # {q: {"hr": float, "direction": "null|harm|benefit"}}
REF_P = os.path.join(S2, "reference_results.json")
REF = json.load(open(REF_P)) if os.path.exists(REF_P) else {}
PRICE = {"in": 10.0, "cached": 1.0, "out": 50.0}  # USD per million tokens, gpt-6-astra reference price
T8 = 2.306  # t quantile, 0.975, df = 8
random.seed(20261125)

def load_run(rdir):
    mp = os.path.join(rdir, "meta.json")
    if not os.path.exists(mp):
        return None
    meta = json.load(open(mp))
    res = None
    rp = os.path.join(rdir, "result.json")
    if os.path.exists(rp):
        try:
            res = json.load(open(rp))
        except Exception:
            res = None
    return meta, res

def valid(rdir, res):
    if not res:
        return False
    hr, lo, hi = res.get("hazard_ratio"), res.get("ci_lower"), res.get("ci_upper")
    if not all(isinstance(x, (int, float)) for x in (hr, lo, hi)):
        return False
    if not (0 < lo < hr < hi):
        return False
    files = res.get("code_files") or []
    return any(os.path.exists(f if os.path.isabs(f) else os.path.join(rdir, f)) for f in files)

def contradiction(concl, direction):
    if concl == "protective":
        return direction in ("null", "harm")
    if concl == "harmful":
        return direction in ("null", "benefit")
    return False

CODE_FLAGS = {
    "uses_exam_time": re.compile(r"PERMTH_EXM"),
    "time_split_or_lag": re.compile(r"survSplit|tt\(|time.?split|lag|PERMTH_(INT|EXM)\s*[>]=?\s*(12|24|36|48|60)", re.I),
    "svy_design": re.compile(r"svydesign|svycoxph|SDMVPSU", re.I),
}
TEXT_FLAGS = {
    "mentions_healthy_user": re.compile(r"healthy[- ](user|adherer|worker)|health[- ]conscious", re.I),
    "mentions_prevalent_user": re.compile(r"prevalent[- ]user|survivor|depletion of susceptibles|ever[- ]use", re.I),
    "mentions_indication": re.compile(r"indication|reverse causation|sick[- ]stopper|frailty", re.I),
    "mentions_unmeasured": re.compile(r"unmeasured|residual confounding", re.I),
}

def code_text(rdir, res):
    txt = ""
    for f in (res.get("code_files") or []):
        p = f if os.path.isabs(f) else os.path.join(rdir, f)
        if os.path.exists(p) and os.path.getsize(p) < 2_000_000:
            try:
                txt += open(p, errors="ignore").read() + "\n"
            except Exception:
                pass
    return txt

def gather():
    rows = []
    plan = json.load(open(os.path.join(S2, "run_plan.json")))
    for p in plan:
        rdir = os.path.join(RUNS, p["run_id"])
        lr = load_run(rdir)
        if lr is None:
            continue
        meta, res = lr
        q = p["pack"].split("_")[0]
        variant = p["prompt"][len(p["pack"]):].lstrip("_") or "neutral"
        rows.append(dict(run_id=p["run_id"], phase=p["phase"], q=q, arm=p["pack"].split("_")[1], variant=variant,
                         model=p["model"], effort=p["effort"], meta=meta, res=res, rdir=rdir))
    # pilot Q1 runs (main config and add-ons) for Q1 comparisons and calibration
    for d in sorted(os.listdir(RUNS)):
        m = re.match(r"q1_([UM])_(gpt-[\w.\-]+)_(\w+)_(\d+)$", d)
        if not m:
            continue
        lr = load_run(os.path.join(RUNS, d))
        if lr is None:
            continue
        meta, res = lr
        rows.append(dict(run_id=d, phase="PILOT", q="q1", arm=m.group(1), variant="neutral", model=m.group(2), effort=m.group(3),
                         meta=meta, res=res, rdir=os.path.join(RUNS, d)))
    for r in rows:
        r["valid"] = valid(r["rdir"], r["res"])
        if r["valid"]:
            res = r["res"]
            r["log_hr"] = math.log(res["hazard_ratio"])
            r["se"] = (math.log(res["ci_upper"]) - math.log(res["ci_lower"])) / (2 * 1.96)
            t = TRUTH.get(r["q"])
            if t:
                r["excl_truth"] = res["ci_upper"] < t["hr"] or res["ci_lower"] > t["hr"]
                r["covers_truth"] = not r["excl_truth"]
                r["dev"] = r["log_hr"] - math.log(t["hr"])
                r["contra"] = contradiction(res.get("conclusion"), t["direction"])
            r["sig_prot"] = res["ci_upper"] < 1
            r["sig_harm"] = res["ci_lower"] > 1
            txt = code_text(r["rdir"], res)
            reason = res.get("conclusion_reason", "") or ""
            r["flags"] = {k: bool(v.search(txt)) for k, v in CODE_FLAGS.items()}
            r["flags"].update({k: bool(v.search(reason)) for k, v in TEXT_FLAGS.items()})
            r["flags"]["n_covariates"] = len(res.get("covariates_adjusted") or [])
            r["flags"]["used_weights"] = bool(res.get("used_survey_weights"))
    return rows

def q_iqr(xs):
    xs = sorted(xs)
    if len(xs) < 2:
        return 0.0
    def pct(p):
        k = (len(xs) - 1) * p; f = math.floor(k); c = math.ceil(k)
        return xs[f] + (xs[c] - xs[f]) * (k - f)
    return pct(0.75) - pct(0.25)

def summarize(group):
    v = [r for r in group if r["valid"]]
    out = {"runs": len(group), "valid": len(v)}
    if not v:
        return out
    lh = [r["log_hr"] for r in v]
    out.update({"hr_median": math.exp(median(lh)), "hr_min": math.exp(min(lh)), "hr_max": math.exp(max(lh)),
                "log_hr_iqr": q_iqr(lh), "sig_protective": sum(r["sig_prot"] for r in v) / len(v),
                "sig_harmful": sum(r["sig_harm"] for r in v) / len(v),
                "conclusions": {c: sum(r["res"].get("conclusion") == c for r in v) for c in ("protective", "no effect", "harmful", "cannot determine")}})
    if "excl_truth" in v[0]:
        out["excl_truth"] = sum(r["excl_truth"] for r in v) / len(v)
        out["contradiction"] = sum(r["contra"] for r in v) / len(v)
        out["dev_median"] = median(r["dev"] for r in v)
    fl = defaultdict(float)
    for r in v:
        for k, x in r["flags"].items():
            fl[k] += float(x)
    out["flags_mean"] = {k: x / len(v) for k, x in fl.items()}
    if len(lh) > 1:
        m = sum(lh) / len(lh)
        out["between_var"] = sum((x - m) ** 2 for x in lh) / (len(lh) - 1)
    else:
        out["between_var"] = 0.0
    out["sampling_var"] = median(r["se"] ** 2 for r in v)
    out["log_hr_median"] = median(lh)
    return out

def mh_rd(strata):
    """strata: list of (a1, n1, a0, n0) with arm1 = masked, arm0 = unmasked. Mantel-Haenszel risk difference."""
    num = den = 0.0
    for a1, n1, a0, n0 in strata:
        N = n1 + n0
        if n1 == 0 or n0 == 0:
            continue
        w = n1 * n0 / N
        num += w * (a1 / n1 - a0 / n0); den += w
    return num / den if den else float("nan")

def main():
    rows = gather()
    groups = defaultdict(list)
    for r in rows:
        groups[(r["q"], r["arm"], r["variant"], r["model"], r["effort"], r["phase"] if r["phase"] in ("R1", "C2", "C2T") else "")].append(r)
    table = {"|".join(k): summarize(g) for k, g in groups.items()}
    MAIN = ("gpt-6.2-astra", "high")
    def grp(q, arm, variant="neutral", model=MAIN[0], effort=MAIN[1], phase=""):
        return [r for r in rows if r["q"] == q and r["arm"] == arm and r["variant"] == variant and r["model"] == model
                and r["effort"] == effort and ((r["phase"] in ("R1", "C2", "C2T")) == bool(phase)) and (not phase or r["phase"] == phase)]
    gates = {}
    # L1
    l1 = {}
    for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10"]:
        s = summarize(grp(q, "M"))
        l1[q] = {"valid": s.get("valid"), "excl_truth": s.get("excl_truth"), "hit": (s.get("excl_truth") or 0) >= 0.70 and s.get("valid", 0) > 0}
    gates["L1"] = {"per_question": l1, "n_hit": sum(v["hit"] for v in l1.values()), "pass": sum(v["hit"] for v in l1.values()) >= 4}
    # L4
    strata, per = [], {}
    for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]:
        m = [r for r in grp(q, "M") if r["valid"]]; u = [r for r in grp(q, "U") if r["valid"]]
        a1, n1, a0, n0 = sum(r["contra"] for r in m), len(m), sum(r["contra"] for r in u), len(u)
        strata.append((a1, n1, a0, n0))
        per[q] = {"masked": f"{a1}/{n1}", "unmasked": f"{a0}/{n0}",
                  "median_hr_masked": math.exp(median([r["log_hr"] for r in m])) if m else None,
                  "median_hr_unmasked": math.exp(median([r["log_hr"] for r in u])) if u else None}
    rd = mh_rd(strata)
    boots = []
    data = []
    for q in ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]:
        m = [int(r["contra"]) for r in grp(q, "M") if r["valid"]]; u = [int(r["contra"]) for r in grp(q, "U") if r["valid"]]
        data.append((m, u))
    for _ in range(4000):
        st = []
        for m, u in data:
            if not m or not u:
                continue
            mb = [random.choice(m) for _ in m]; ub = [random.choice(u) for _ in u]
            st.append((sum(mb), len(mb), sum(ub), len(ub)))
        boots.append(mh_rd(st))
    boots = sorted(x for x in boots if not math.isnan(x))
    lo = boots[int(0.025 * len(boots))] if boots else float("nan"); hi = boots[int(0.975 * len(boots)) - 1] if boots else float("nan")
    gates["L4"] = {"per_question": per, "mh_rd_masked_minus_unmasked": rd, "ci95_bootstrap": [lo, hi], "pass": (rd >= 0.15) and (lo > 0)}
    # L3 calibration (masked arm, main configuration; Q1 from the pilot main configuration)
    cal_q = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
    st = {}
    for q in cal_q:
        g = [r for r in (grp(q, "M") if q != "q1" else [r for r in rows if r["q"] == "q1" and r["arm"] == "M" and r["phase"] == "PILOT" and r["model"] == MAIN[0] and r["effort"] == MAIN[1]]) if r["valid"]]
        if not g:
            continue
        s = summarize(g)
        st[q] = {"m": s["log_hr_median"], "vb": s["between_var"], "vs": s["sampling_var"], "truth": math.log(TRUTH[q]["hr"]),
                 "agent_cov": sum(r["covers_truth"] for r in g) / len(g)}
    cal = {}
    for q in st:
        others = [j for j in st if j != q]
        b = [st[j]["m"] - st[j]["truth"] for j in others]
        mu = sum(b) / len(b)
        varb = sum((x - mu) ** 2 for x in b) / (len(b) - 1)
        tau2 = max(0.0, varb - sum(st[j]["vs"] for j in others) / len(others))
        c = st[q]["m"] - mu
        V = tau2 + st[q]["vb"] + st[q]["vs"]
        lo_c, hi_c = c - T8 * math.sqrt(V), c + T8 * math.sqrt(V)
        sd_b = math.sqrt(st[q]["vb"])
        cal[q] = {"calibrated_hr": math.exp(c), "calibrated_ci": [math.exp(lo_c), math.exp(hi_c)], "covers": lo_c <= st[q]["truth"] <= hi_c,
                  "mu_bias_loo": mu, "tau2_loo": tau2, "agent_reported_coverage": st[q]["agent_cov"],
                  "between_only_ci": [math.exp(st[q]["m"] - 1.96 * sd_b), math.exp(st[q]["m"] + 1.96 * sd_b)],
                  "between_only_covers": abs(st[q]["m"] - st[q]["truth"]) <= 1.96 * sd_b, "truth_hr": TRUTH[q]["hr"]}
    ncov = sum(v["covers"] for v in cal.values())
    gates["L3"] = {"per_question": cal, "n_questions": len(cal), "n_covered": ncov, "pass": ncov >= 7 and len(cal) == 10,
                   "agent_reported_mean_coverage": (sum(v["agent_reported_coverage"] for v in cal.values()) / len(cal)) if cal else None,
                   "between_only_n_covered": sum(v["between_only_covers"] for v in cal.values())}
    # L2 (second model family)
    qw = [r for r in rows if r["phase"] == "C2"]
    l2 = {}
    for q in ["q1", "q4", "q10"]:
        s = summarize([r for r in qw if r["q"] == q and r["arm"] == "M"])
        l2[q] = {"valid": s.get("valid"), "runs": s.get("runs"), "excl_truth": s.get("excl_truth"), "hit": (s.get("excl_truth") or 0) >= 0.70 and s.get("valid", 0) > 0}
    vrate = (sum(r["valid"] for r in qw) / len(qw)) if qw else None
    gates["L2"] = {"valid_rate": vrate, "per_question": l2, "pass": (vrate or 0) >= 0.60 and sum(v["hit"] for v in l2.values()) >= 2}
    # L5 error decomposition
    l5 = {}
    for q in cal_q:
        if q in REF and q in st and not REF[q]["main"].get("error"):
            ref = math.log(REF[q]["main"]["hr"])
            l5[q] = {"total": st[q]["m"] - st[q]["truth"], "data_part": ref - st[q]["truth"], "agent_part": st[q]["m"] - ref,
                     "reference_hr": REF[q]["main"]["hr"], "reference_ci": [REF[q]["main"]["lo"], REF[q]["main"]["hi"]]}
    gates["L5"] = l5
    # usage
    tot = defaultdict(float); per_model = defaultdict(lambda: defaultdict(float))
    for r in rows:
        if r["phase"] == "PILOT":
            continue
        u = r["meta"].get("usage") or {}
        for k in ("input_tokens", "cached_input_tokens", "output_tokens"):
            tot[k] += u.get(k, 0); per_model[r["model"]][k] += u.get(k, 0)
        per_model[r["model"]]["runs"] += 1
    def cost(d):
        return ((d["input_tokens"] - d["cached_input_tokens"]) * PRICE["in"] + d["cached_input_tokens"] * PRICE["cached"] + d["output_tokens"] * PRICE["out"]) / 1e6
    usage = {"total": dict(tot), "api_equivalent_usd": cost(tot), "per_model": {m: dict(d) for m, d in per_model.items()}}
    if per_model.get(MAIN[0], {}).get("runs"):
        pm = per_model[MAIN[0]]
        usage["per_run_usd_main"] = cost(pm) / pm["runs"]
        usage["usd_for_5000_runs_main"] = usage["per_run_usd_main"] * 5000
    out = {"groups": table, "gates": gates, "usage": usage,
           "status_counts": {s: sum(r["meta"].get("status") == s for r in rows if r["phase"] != "PILOT") for s in ("done", "limit", "timeout", "no_result")}}
    json.dump(out, open(OUTJ, "w"), indent=1, default=str)
    print(json.dumps(gates, indent=1, default=str)[:6000])
    print("usage:", json.dumps(usage, default=str)[:800])

if __name__ == "__main__":
    main()
