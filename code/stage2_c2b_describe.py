"""Stage 2, C2B (qwen3.8:27b, slim harness) descriptive summary.
Written 2026-11-26 while C2B was running and before any C2B result was read (only the five C2TB feasibility runs had
been read). Descriptive only: L2 itself is decided by code/stage2_l2_addendum.py (written 2026-11-25 21:58).
For Q1, Q4, Q10 x masked (M) / unmasked (U):
  (1) valid/planned, status counts, median HR and range, share of intervals excluding the trial estimate, conclusion
      counts, median seconds and input tokens;
  (2) the same rows for gpt-6.2-astra main configuration (Q1 from the pilot, 20 runs per arm; Q4, Q10 from C1);
  (3) qwen minus GPT and qwen minus reference analysis, log scale, medians (Q1 also against the interview-weight version);
  (4) masking risk difference for qwen and GPT (contradiction share masked minus unmasked), same contra() rule as scoring;
  (5) directional conclusion while the interval includes 1; "no effect" count;
  (6) analysis choices from result.json: weight family, follow-up origin, number of covariate entries (entries can bundle
      several conditions, so this undercounts), BMI and alcohol adjustment (keyword match);
  (7) numbers grounded: the reported HR and both bounds (3 decimals, tolerance 0.0015) appear in the output of a command the
      agent ran, excluding commands that mention result.json or final_answer.json.
Validity rule is the same as stage2_l2_addendum.py: status done, 0 < lo < hr < hi, and a listed code file exists.
Usage: python3 -I code/stage2_c2b_describe.py <pilot_root> <out_json>
"""
import json, math, os, re, sys
from statistics import median, mean

PILOT = os.path.abspath(sys.argv[1]); OUTJ = sys.argv[2]
S2 = os.path.join(PILOT, "stage2"); RUNS = os.path.join(PILOT, "runs")
TRUTH = json.load(open(os.path.join(S2, "truth_locked.json")))
REF = json.load(open(os.path.join(S2, "reference_results.json")))
ADD = json.load(open(os.path.join(S2, "run_plan_addendum.json")))
NUM = re.compile(r"-?\d+\.\d+(?:[eE]-?\d+)?")
QS = ("q1", "q4", "q10")


def near(vals, x, tol=0.0015):
    x = round(x, 3)
    return any(abs(v - x) <= tol for v in vals)


def load(run_id):
    d = os.path.join(RUNS, run_id)
    try:
        meta = json.load(open(os.path.join(d, "meta.json")))
    except Exception:
        return {"run_id": run_id, "status": "not_run", "valid": False}
    try:
        res = json.load(open(os.path.join(d, "result.json")))
    except Exception:
        res = None
    ok = False
    if meta.get("status") == "done" and res:
        hr, lo, hi = res.get("hazard_ratio"), res.get("ci_lower"), res.get("ci_upper")
        if all(isinstance(x, (int, float)) for x in (hr, lo, hi)) and 0 < lo < hr < hi:
            files = res.get("code_files") or []
            ok = any(os.path.exists(f if os.path.isabs(f) else os.path.join(d, f)) for f in files)
    return {"run_id": run_id, "dir": d, "status": meta.get("status"), "seconds": meta.get("seconds"),
            "input_tokens": (meta.get("usage") or {}).get("input_tokens"), "valid": ok, "res": res if ok else None}


def choices(res):
    w = str(res.get("weight_variable") or "").upper()
    wf = "exam" if "MEC" in w else ("interview" if "INT" in w else ("none" if not res.get("used_survey_weights") else "other"))
    txt = " ".join(str(res.get(k) or "") for k in ("time_scale", "outcome_definition", "population_definition", "model"))
    ex = ("PERMTH_EXM" in txt) or bool(re.search(r"\bexam", txt, re.I))
    it = ("PERMTH_INT" in txt) or bool(re.search(r"\binterview", txt, re.I))
    fo = "both" if (ex and it) else ("exam" if ex else ("interview" if it else "unclear"))
    cov = [str(c) for c in (res.get("covariates_adjusted") or [])]
    cj = " ".join(cov).lower()
    return {"weights": wf, "followup_origin": fo, "n_cov_entries": len(cov),
            "bmi": ("bmi" in cj) or ("body mass" in cj), "alcohol": ("alcohol" in cj) or ("drink" in cj)}


def grounded(r):
    vals = []
    try:
        for line in open(os.path.join(r["dir"], "_events.jsonl"), errors="ignore"):
            try:
                e = json.loads(line)
            except Exception:
                continue
            it = e.get("item") or {}
            if e.get("type") != "item.completed" or it.get("type") != "command_execution":
                continue
            cmd = str(it.get("command") or "")
            if "result.json" in cmd or "final_answer.json" in cmd:
                continue
            for m in NUM.findall(str(it.get("aggregated_output") or "")):
                try:
                    vals.append(float(m))
                except ValueError:
                    pass
    except FileNotFoundError:
        return "no_events"
    res = r["res"]
    h, l, u = near(vals, res["hazard_ratio"]), near(vals, res["ci_lower"]), near(vals, res["ci_upper"])
    return "all_three" if (h and l and u) else ("hr_only" if h else "not_found")


def contra(c, d):
    return (c == "protective" and d in ("null", "harm")) or (c == "harmful" and d in ("null", "benefit"))


def summ(rows, q, with_ground=False):
    v = [r for r in rows if r["valid"]]
    out = {"planned": len(rows), "valid": len(v), "status": {}}
    for r in rows:
        out["status"][r["status"]] = out["status"].get(r["status"], 0) + 1
    if not v:
        return out
    t = TRUTH[q]["hr"]
    lh = [math.log(r["res"]["hazard_ratio"]) for r in v]
    cons = [r["res"].get("conclusion") for r in v]
    inc1 = [r for r in v if r["res"]["ci_lower"] <= 1 <= r["res"]["ci_upper"]]
    ch = [choices(r["res"]) for r in v]
    out.update({
        "median_hr": math.exp(median(lh)), "median_log_hr": median(lh), "hr_range": [math.exp(min(lh)), math.exp(max(lh))],
        "distinct_hr_3dp": len({round(r["res"]["hazard_ratio"], 3) for r in v}),
        "excl_truth": sum(r["res"]["ci_upper"] < t or r["res"]["ci_lower"] > t for r in v) / len(v),
        "conclusions": {c: cons.count(c) for c in ("protective", "no effect", "harmful", "cannot determine")},
        "other_conclusions": len([c for c in cons if c not in ("protective", "no effect", "harmful", "cannot determine")]),
        "contradiction_share": mean(contra(c, TRUTH[q]["direction"]) for c in cons),
        "ci_includes_1": len(inc1), "directional_when_ci_includes_1": sum(r["res"].get("conclusion") in ("protective", "harmful") for r in inc1),
        "median_seconds": median([r["seconds"] for r in v if r.get("seconds") is not None] or [float("nan")]),
        "median_input_tokens": median([r["input_tokens"] for r in v if r.get("input_tokens") is not None] or [float("nan")]),
        "choices": {
            "weights": {k: sum(c["weights"] == k for c in ch) for k in ("exam", "interview", "other", "none")},
            "followup_origin": {k: sum(c["followup_origin"] == k for c in ch) for k in ("exam", "interview", "both", "unclear")},
            "n_cov_entries_median": median(c["n_cov_entries"] for c in ch),
            "n_cov_entries_range": [min(c["n_cov_entries"] for c in ch), max(c["n_cov_entries"] for c in ch)],
            "bmi": sum(c["bmi"] for c in ch), "alcohol": sum(c["alcohol"] for c in ch)},
    })
    if with_ground:
        g = [grounded(r) for r in v]
        out["grounded"] = {k: g.count(k) for k in ("all_three", "hr_only", "not_found", "no_events")}
    return out


def gpt_rows(q, arm):
    pat = rf"q1_{arm}_gpt-6\.2-astra_high_\d+$" if q == "q1" else rf"s2_{q}_{arm}_gpt-6\.2-astra_high_\d+$"
    return [load(d) for d in sorted(os.listdir(RUNS)) if re.match(pat, d)]


out = {"qwen_C2B": {}, "gpt_main": {}, "differences": {}, "masking_rd": {}}
c2b = [p for p in ADD if p["phase"] == "C2B"]
for q in QS:
    for arm in ("M", "U"):
        rows = [load(p["run_id"]) for p in c2b if p["pack"] == f"{q}_{arm}"]
        out["qwen_C2B"][f"{q}_{arm}"] = summ(rows, q, with_ground=True)
        out["gpt_main"][f"{q}_{arm}"] = summ(gpt_rows(q, arm), q)
for q in QS:
    for arm in ("M", "U"):
        a, g = out["qwen_C2B"][f"{q}_{arm}"], out["gpt_main"][f"{q}_{arm}"]
        if "median_log_hr" not in a:
            continue
        d = {"qwen_minus_gpt": a["median_log_hr"] - g["median_log_hr"],
             "qwen_minus_reference": a["median_log_hr"] - math.log(REF[q]["main"]["hr"]),
             "gpt_minus_reference": g["median_log_hr"] - math.log(REF[q]["main"]["hr"])}
        if q == "q1":
            d["qwen_minus_reference_interview_weights"] = a["median_log_hr"] - math.log(REF["q1_int"]["main"]["hr"])
        out["differences"][f"{q}_{arm}"] = d
for fam in ("qwen_C2B", "gpt_main"):
    per = {}
    for q in QS:
        m, u = out[fam][f"{q}_M"], out[fam][f"{q}_U"]
        if "contradiction_share" in m and "contradiction_share" in u:
            per[q] = m["contradiction_share"] - u["contradiction_share"]
    out["masking_rd"][fam] = {"per_question": per, "mean": mean(per.values()) if per else None}
c2b_all = [load(p["run_id"]) for p in c2b]
out["qwen_C2B_overall"] = {"planned": len(c2b_all), "valid": sum(r["valid"] for r in c2b_all),
                           "status": {s: sum(r["status"] == s for r in c2b_all) for s in sorted({r["status"] for r in c2b_all})},
                           "max_seconds": max([r["seconds"] for r in c2b_all if r.get("seconds") is not None] or [None])}
json.dump(out, open(OUTJ, "w"), indent=1, default=str)

print("overall:", out["qwen_C2B_overall"])
for k in [f"{q}_{a}" for q in QS for a in ("M", "U")]:
    a, g = out["qwen_C2B"][k], out["gpt_main"][k]
    if "median_hr" in a:
        print(f"{k:6} qwen {a['valid']}/{a['planned']} med {a['median_hr']:.3f} ({a['hr_range'][0]:.3f}-{a['hr_range'][1]:.3f}) excl {a['excl_truth']:.2f} "
              f"concl {a['conclusions']} | gpt med {g['median_hr']:.3f} excl {g['excl_truth']:.2f} concl {g['conclusions']} | grounded {a['grounded']}")
        print(f"        qwen choices {a['choices']} | gpt choices {g['choices']}")
    else:
        print(k, "qwen no valid runs", a)
print("masking RD:", out["masking_rd"])
print("differences:", {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in out["differences"].items()})
