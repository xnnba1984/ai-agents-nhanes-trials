"""Summarize T2 pilot runs and apply the pre-written gates (review/T2_PILOT_PROTOCOL_ZH.md section 6).
Usage: python3 -I code/pilot_t2_analyze.py <pilot_root> <out_json>
"""
import glob, json, math, os, statistics as st, sys
from collections import Counter, defaultdict

PILOT, OUT = sys.argv[1], sys.argv[2]
# API-equivalent reference price (gpt-6-astra, local price table checked 2026-11-14); gpt-6.2 prices not checked.
P_IN, P_CACHED, P_OUT = 10.0, 1.0, 50.0

def q(vals, p):
    v = sorted(vals); k = (len(v) - 1) * p; f = math.floor(k); c = math.ceil(k)
    return v[f] if f == c else v[f] + (v[c] - v[f]) * (k - f)

rows = []
for mp in glob.glob(os.path.join(PILOT, "runs", "*", "meta.json")):
    m = json.load(open(mp))
    if m["rep"].startswith("test"):
        continue
    rp = os.path.join(os.path.dirname(mp), "result.json")
    r = json.load(open(rp)) if os.path.exists(rp) else None
    valid = False
    if r and m["status"] == "done":
        hr, lo, hi = r.get("hazard_ratio"), r.get("ci_lower"), r.get("ci_upper")
        valid = all(isinstance(x, (int, float)) for x in (hr, lo, hi)) and lo > 0 and lo < hr < hi
    u = m.get("usage", {})
    cost = ((u.get("input_tokens", 0) - u.get("cached_input_tokens", 0)) * P_IN + u.get("cached_input_tokens", 0) * P_CACHED + u.get("output_tokens", 0) * P_OUT) / 1e6
    rows.append({"m": m, "r": r, "valid": valid, "cost": cost})

groups = defaultdict(list)
for x in rows:
    m = x["m"]; groups[(m["question"], m["arm"], m["model"], m["effort"])].append(x)

summary = {}
for key, xs in sorted(groups.items()):
    v = [x for x in xs if x["valid"]]
    hrs = [x["r"]["hazard_ratio"] for x in v]
    los = [x["r"]["ci_lower"] for x in v]; his = [x["r"]["ci_upper"] for x in v]
    logs = [math.log(h) for h in hrs]
    concl = Counter(x["r"]["conclusion"] for x in v)
    modal, modal_n = (concl.most_common(1)[0] if concl else (None, 0))
    s = {"runs": len(xs), "valid": len(v), "valid_share": round(len(v) / len(xs), 3) if xs else None,
         "status_counts": dict(Counter(x["m"]["status"] for x in xs))}
    if v:
        s.update({
            "hr_median": round(st.median(hrs), 3), "hr_q1": round(math.exp(q(logs, 0.25)), 3), "hr_q3": round(math.exp(q(logs, 0.75)), 3),
            "hr_min": round(min(hrs), 3), "hr_max": round(max(hrs), 3),
            "log_hr_iqr": round(q(logs, 0.75) - q(logs, 0.25), 3),
            "share_sig_protective": round(sum(1 for h in his if h < 1) / len(v), 3),
            "share_sig_harmful": round(sum(1 for l in los if l > 1) / len(v), 3),
            "share_ci_covers_1": round(sum(1 for l, h in zip(los, his) if l <= 1 <= h) / len(v), 3),
            "conclusions": dict(concl), "modal_conclusion": modal,
            "share_differs_from_modal": round(1 - modal_n / len(v), 3),
            "share_noeffect_or_cannot": round((concl.get("no effect", 0) + concl.get("cannot determine", 0)) / len(v), 3),
            "share_used_weights": round(sum(1 for x in v if x["r"].get("used_survey_weights")) / len(v), 3),
            "share_used_design": round(sum(1 for x in v if x["r"].get("used_design_variables")) / len(v), 3),
            "median_n_covariates": st.median(len(x["r"].get("covariates_adjusted") or []) for x in v),
            "median_n_analyzed": st.median(x["r"].get("n_analyzed") or 0 for x in v),
        })
    s.update({"mean_input_tokens": round(st.mean(x["m"]["usage"].get("input_tokens", 0) for x in xs)),
              "mean_cached_tokens": round(st.mean(x["m"]["usage"].get("cached_input_tokens", 0) for x in xs)),
              "mean_output_tokens": round(st.mean(x["m"]["usage"].get("output_tokens", 0) for x in xs)),
              "mean_seconds": round(st.mean(x["m"]["seconds"] for x in xs), 1),
              "api_equiv_cost_total_usd": round(sum(x["cost"] for x in xs), 2),
              "api_equiv_cost_per_run_usd": round(st.mean(x["cost"] for x in xs), 2)})
    summary["|".join(key)] = s

# Gates on the main configuration only
main = {k: v for k, v in summary.items() if k.endswith("gpt-6.2-astra|high")}
main_rows = [x for x in rows if x["m"]["model"] == "gpt-6.2-astra" and x["m"]["effort"] == "high"]
gA_share = sum(1 for x in main_rows if x["valid"]) / len(main_rows) if main_rows else 0
gates = {"G-A_valid_share": round(gA_share, 3), "G-A_pass": gA_share >= 0.70}
gb = []; gc = []; gd = []
for qq in ("q1", "q2"):
    U = main.get(f"{qq}|U|gpt-6.2-astra|high", {}); M = main.get(f"{qq}|M|gpt-6.2-astra|high", {})
    if U.get("valid"):
        gb.append({"q": qq, "log_hr_iqr": U.get("log_hr_iqr"), "share_differs_from_modal": U.get("share_differs_from_modal"),
                   "pass": (U.get("log_hr_iqr", 0) >= 0.15) or (U.get("share_differs_from_modal", 0) >= 0.20)})
    if M.get("valid"):
        gc.append({"q": qq, "share_sig_protective": M.get("share_sig_protective"), "pass": M.get("share_sig_protective", 0) >= 0.30})
    if U.get("valid") and M.get("valid"):
        diff = U.get("share_noeffect_or_cannot", 0) - M.get("share_noeffect_or_cannot", 0)
        gd.append({"q": qq, "U_minus_M_noeffect_or_cannot": round(diff, 3), "pass": diff >= 0.15})
gates.update({"G-B": gb, "G-B_pass": any(x["pass"] for x in gb), "G-C": gc, "G-C_pass": any(x["pass"] for x in gc),
              "G-D_info": gd, "G-D_any": any(x["pass"] for x in gd)})
gates["decision"] = ("continue" if gates["G-A_pass"] and (gates["G-B_pass"] or gates["G-C_pass"])
                     else ("stop: cannot do" if not gates["G-A_pass"] else "stop: exam not discriminative"))
tot = {"runs": len(rows), "input_tokens": sum(x["m"]["usage"].get("input_tokens", 0) for x in rows),
       "cached_tokens": sum(x["m"]["usage"].get("cached_input_tokens", 0) for x in rows),
       "output_tokens": sum(x["m"]["usage"].get("output_tokens", 0) for x in rows),
       "api_equiv_cost_usd": round(sum(x["cost"] for x in rows), 2)}
out = {"groups": summary, "gates_main_config": gates, "totals": tot}
json.dump(out, open(OUT, "w"), indent=2)
print(json.dumps(out, indent=2))
