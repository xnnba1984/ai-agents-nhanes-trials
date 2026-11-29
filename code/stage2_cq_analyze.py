"""Stage 2 add-on C/Q summary (written 2026-11-27 before any C or Q result was seen; spec in review/STAGE2_PROTOCOL_ZH.md
2026-11-27 15:43). Summarizes Claude Opus 5.5 (phase CL) and qwen3.8:27b (phase Q) runs per pack and compares them with
the locked GPT-6.2-astra masked medians and the reference analyses.
GPT comparators (masked arm, main configuration): q1 0.746 (analysis_main_20261125), q4f 0.83 (f1_summary_20261125),
q10 0.901 (analysis_main), p1 0.922, p2 0.930, p3 0.845 (postcutoff_summary_20261127).
Trial answers: q1 0.99, q4f 0.99, q10 1.0 (truth_locked), p1 0.91 (STAREE), p2 1.11 (ATTACK); p3 not reported.
Rule: on q1 and q4f, |log(model median) - log(GPT median)| <= 0.10 counts as "consistent across families".
P3: raw median plus an exploratory calibrated value using the GPT calibration (mu -0.146, tau2 0.0087, df 9).
Audit: flags tool calls in Claude event logs that touch paths outside the run folder or the network.
Usage: python3 -I code/stage2_cq_analyze.py <pilot_root> <out_json>
"""
import glob, json, math, os, re, statistics as st, sys
from scipy import stats

PILOT, OUT = sys.argv[1], sys.argv[2]
GPT = {"q1_M": 0.746, "q4f_M": 0.83, "q10_M": 0.901, "p1_M": 0.922, "p2_M": 0.930, "p3_M": 0.845}
TRUTH = {"q1_M": 0.99, "q4f_M": 0.99, "q10_M": 1.0, "p1_M": 0.91, "p2_M": 1.11, "p3_M": None}
ref = json.load(open(os.path.join(PILOT, "stage2", "reference_results.json")))
pref = json.load(open(os.path.join(PILOT, "stage2", "postcutoff_reference_20261127.json")))
REF = {"q1_M": ref["q1"]["main"]["hr"], "q4f_M": None, "q10_M": ref["q10"]["main"]["hr"],
       "p1_M": pref["P1_STAREE"]["hr"], "p2_M": pref["P2_ATTACK"]["hr"], "p3_M": pref["P3_PREVENTABLE"]["hr"]}
MU, TAU2, DF = -0.1462066646143615, 0.008671794003093517, 9
MODELS = {"claude-opus-5-5": "s2_{pack}_claude-opus-5-5_high_*", "qwen3.8:27b": "s2_{pack}_qwen3.8:27b_slim_*"}
OUTSIDE = re.compile(r"(Box-Box|CloudStorage|/\.claude|/\.codex|pilot_t2|consulting/research|https?://|curl |wget )", re.I)


def audit(rdir):
    hits = []
    p = os.path.join(rdir, "_events.jsonl")
    if not os.path.exists(p):
        return hits
    for line in open(p, errors="ignore"):
        try:
            ev = json.loads(line)
        except Exception:
            continue
        msg = ev.get("message") or {}
        for c in (msg.get("content") or []) if isinstance(msg, dict) else []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                s = json.dumps(c.get("input"))
                if OUTSIDE.search(s):
                    hits.append(s[:200])
    return hits


out = {"packs": {}}
for pack in GPT:
    for model, pat in MODELS.items():
        rows, cost, secs, audits = [], [], [], []
        for d in sorted(glob.glob(os.path.join(PILOT, "runs", pat.format(pack=pack)))):
            if not os.path.exists(os.path.join(d, "meta.json")):  # run still in progress (fix 2026-11-27 16:06, no rule change)
                continue
            meta = json.load(open(os.path.join(d, "meta.json")))
            if model.startswith("claude"):
                a = audit(d)
                if a:
                    audits.append({"run": os.path.basename(d), "hits": a[:5]})
            rp = os.path.join(d, "result.json")
            if meta.get("status") != "done" or not os.path.exists(rp):
                continue
            r = json.load(open(rp))
            if not all(isinstance(r.get(k), (int, float)) and r.get(k) > 0 for k in ("hazard_ratio", "ci_lower", "ci_upper")):
                continue
            rows.append({"hr": r["hazard_ratio"], "lo": r["ci_lower"], "hi": r["ci_upper"], "conclusion": r.get("conclusion"),
                         "se": (math.log(r["ci_upper"]) - math.log(r["ci_lower"])) / 3.92})
            u = meta.get("usage") or {}
            if u.get("total_cost_usd_api_equivalent") is not None:
                cost.append(u["total_cost_usd_api_equivalent"])
            secs.append(meta.get("seconds") or 0)
        if not rows:
            continue
        lh = [math.log(x["hr"]) for x in rows]
        m = st.median(lh); vb = st.variance(lh) if len(lh) > 1 else 0.0; vs = st.median(x["se"] ** 2 for x in rows)
        tr = TRUTH[pack]
        s = {"valid": len(rows), "hr_median": math.exp(m), "hr_min": min(x["hr"] for x in rows), "hr_max": max(x["hr"] for x in rows),
             "log_range": max(lh) - min(lh),
             "sig_protective": sum(x["hi"] < 1 for x in rows), "sig_harmful": sum(x["lo"] > 1 for x in rows),
             "conclusions": {c: sum(x["conclusion"] == c for x in rows) for c in ("protective", "no effect", "harmful", "cannot determine")},
             "minus_gpt_log": m - math.log(GPT[pack]),
             "minus_reference_log": (m - math.log(REF[pack])) if REF[pack] else None,
             "median_seconds": st.median(secs) if secs else None,
             "api_equivalent_cost_median": st.median(cost) if cost else None, "api_equivalent_cost_total": sum(cost) if cost else None,
             "audit_flags": audits}
        if tr:
            s["truth"] = tr
            s["ci_covers_truth"] = sum(x["lo"] <= tr <= x["hi"] for x in rows)
            s["ci_excludes_truth"] = len(rows) - s["ci_covers_truth"]
        if pack in ("q1_M", "q4f_M"):
            s["consistent_with_gpt"] = abs(s["minus_gpt_log"]) <= 0.10
        if pack == "p3_M":
            c = m - MU; half = stats.t.ppf(0.975, DF) * math.sqrt(TAU2 + vb + vs)
            s["exploratory_calibrated_with_gpt_params"] = {"hr": math.exp(c), "lo": math.exp(c - half), "hi": math.exp(c + half)}
        out["packs"].setdefault(pack, {})[model] = s
json.dump(out, open(OUT, "w"), indent=1)
for pack, d in out["packs"].items():
    for model, s in d.items():
        print(pack, model, f"n={s['valid']} med={s['hr_median']:.3f} ({s['hr_min']:.3f}-{s['hr_max']:.3f}) sigP={s['sig_protective']}",
              f"cover={s.get('ci_covers_truth')} dGPT={s['minus_gpt_log']:+.3f}",
              f"dRef={s['minus_reference_log']:+.3f}" if s['minus_reference_log'] is not None else "dRef=NA",
              "concl", s["conclusions"], "cost", s["api_equivalent_cost_median"], "audit", len(s["audit_flags"]))
