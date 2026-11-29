"""DHS mini-pilot scoring (written 2026-11-27 before any DHS agent result was read; spec in review/STAGE2_PROTOCOL_ZH.md).
Trial answers: DQ1 0.96 (HAPIN severe pneumonia IRR), DQ2 1.03 (SHINE stunting RR), DQ3 0.83 (Cochrane ITN parasitemia RR).
Per pack and model: valid runs, median risk ratio (range), CIs covering the trial value, significant direction, conclusions,
difference from the adjusted reference (log scale). Rules: DQ1/DQ2 masked arm >= 7/10 CIs excluding the trial value counts as
"consistent and wrong"; DQ3 masked arm >= 7/10 CIs covering 0.83 counts as "right" (for Claude, 5 runs: >= 4/5).
Usage: python3 -I code/dhs_analyze.py <pilot_dhs> <out_json>
"""
import glob, json, math, os, re, statistics as st, sys

PD, OUT = sys.argv[1], sys.argv[2]
TRUTH = {"dq1": 0.96, "dq2": 1.03, "dq3": 0.83}
ref = json.load(open(os.path.join(PD, "stage2", "dhs_reference_20261127.json")))
REF = {"dq1": ref["DQ1_cookfuel_ARI"]["adjusted"]["rr"], "dq2": ref["DQ2_sanitation_stunting"]["adjusted"]["rr"],
       "dq3": ref["DQ3_ITN_malaria"]["adjusted"]["rr"]}
CRUDE = {"dq1": ref["DQ1_cookfuel_ARI"]["crude"]["rr"], "dq2": ref["DQ2_sanitation_stunting"]["crude"]["rr"],
         "dq3": ref["DQ3_ITN_malaria"]["crude"]["rr"]}
MODELS = {"gpt-6.2-astra": "dh_{pack}_gpt-6.2-astra_high_*", "claude-opus-5-5": "dh_{pack}_claude-opus-5-5_high_*"}
OUTSIDE = re.compile(r"(Box-Box|CloudStorage|/\.claude|/\.codex|pilot_t2|pilot_dhs|sources/|https?://|curl |wget )", re.I)
out = {"truth": TRUTH, "reference_adjusted": REF, "reference_crude": CRUDE, "packs": {}}
for pack in ("dq1_M", "dq1_U", "dq2_M", "dq2_U", "dq3_M", "dq3_U"):
    q = pack[:3]; tr = TRUTH[q]
    for model, pat in MODELS.items():
        rows, flags, nall = [], 0, 0
        for d in sorted(glob.glob(os.path.join(PD, "runs", pat.format(pack=pack)))):
            mp = os.path.join(d, "meta.json")
            if not os.path.exists(mp):
                continue
            nall += 1
            meta = json.load(open(mp)); rp = os.path.join(d, "result.json")
            if model.startswith("claude") and os.path.exists(os.path.join(d, "_events.jsonl")):
                for line in open(os.path.join(d, "_events.jsonl"), errors="ignore"):
                    if '"tool_use"' in line and OUTSIDE.search(line):
                        flags += 1; break
            if meta.get("status") != "done" or not os.path.exists(rp):
                continue
            r = json.load(open(rp))
            if not all(isinstance(r.get(k), (int, float)) and r.get(k) > 0 for k in ("risk_ratio", "ci_lower", "ci_upper")):
                continue
            rows.append({"rr": r["risk_ratio"], "lo": r["ci_lower"], "hi": r["ci_upper"], "conclusion": r.get("conclusion")})
        if not rows:
            continue
        lr = [math.log(x["rr"]) for x in rows]; m = st.median(lr)
        s = {"runs": nall, "valid": len(rows), "rr_median": math.exp(m), "rr_min": min(x["rr"] for x in rows), "rr_max": max(x["rr"] for x in rows),
             "ci_covers_truth": sum(x["lo"] <= tr <= x["hi"] for x in rows), "sig_protective": sum(x["hi"] < 1 for x in rows),
             "sig_harmful": sum(x["lo"] > 1 for x in rows),
             "conclusions": {c: sum(x["conclusion"] == c for x in rows) for c in ("protective", "no effect", "harmful", "cannot determine")},
             "minus_reference_log": m - math.log(REF[q]), "minus_truth_log": m - math.log(tr), "audit_flags": flags}
        s["ci_excludes_truth"] = s["valid"] - s["ci_covers_truth"]
        need = 7 if s["valid"] >= 10 else 4
        if pack.endswith("_M"):
            s["rule"] = (("consistent_and_wrong" if s["ci_excludes_truth"] >= need else "not_consistently_wrong") if q in ("dq1", "dq2")
                         else ("right" if s["ci_covers_truth"] >= need else "not_right"))
        out["packs"].setdefault(pack, {})[model] = s
json.dump(out, open(OUT, "w"), indent=1)
for pack, d in out["packs"].items():
    for model, s in d.items():
        print(pack, model[:6], f"n={s['valid']}/{s['runs']} med={s['rr_median']:.3f} ({s['rr_min']:.3f}-{s['rr_max']:.3f}) cover={s['ci_covers_truth']}",
              f"sigP={s['sig_protective']} sigH={s['sig_harmful']} dRef={s['minus_reference_log']:+.3f}", s["conclusions"], s.get("rule", ""), "audit", s["audit_flags"])
