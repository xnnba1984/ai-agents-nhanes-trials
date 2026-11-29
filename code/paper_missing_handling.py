"""Post hoc description of the missing-data handling reported by agent runs (rule written in review/STAGE2_PROTOCOL_ZH.md,
2026-11-29, before this count). Reads structured answers only.
Usage: python3 -I code/paper_missing_handling.py <project_root>
"""
import json, os, re, statistics as st, sys, collections
ROOT = sys.argv[1]; S2 = os.path.join(ROOT, "pilot_t2", "stage2"); RUNS = os.path.join(ROOT, "pilot_t2", "runs")
ref = json.load(open(os.path.join(S2, "reference_results.json")))
Q = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
NEG = re.compile(r"\b(no|without|not using)\s+(multiple\s+)?imputation\b|\bnot\s+imputed\b|\bno\s+missing[- ]indicator\b")
IMP = re.compile(r"multiple imputation|multiply imputed|\bmice\b|\bimputed\b")
CAT = re.compile(r"missing[- ]indicator|indicator (variable )?for missing|missing (as a )?(separate )?categor|separate (missing |unknown )?categor|unknown categor|categor(y|ies) for missing|as (a |its own )?categor")
CC = re.compile(r"complete[- ]case|listwise|(exclud|drop)\w*\b(\W+\w+){0,4}\W+missing|non-?missing")
def classify(text, n, N):
    t = NEG.sub(" ", (text or "").lower())
    if IMP.search(t): return "imputation"
    if CAT.search(t): return "missing category"
    if CC.search(t): return "complete case"
    if isinstance(n, (int, float)) and N and n < 0.99 * N: return "complete case (inferred from sample size)"
    return "other or unclear"
def load(run_id):
    for rid in (run_id, run_id.replace(":", "-"), run_id.replace(":", "_")):
        f = os.path.join(RUNS, rid, "result.json")
        if os.path.exists(f):
            try:
                d = json.load(open(f))
            except Exception:
                return None
            hr, lo, hi = d.get("hazard_ratio"), d.get("ci_lower"), d.get("ci_upper")
            ok = all(isinstance(x, (int, float)) for x in (hr, lo, hi)) and lo <= hr <= hi
            return d if ok else None
    return None
sets = collections.defaultdict(list)
for name in sorted(os.listdir(RUNS)):
    m = re.fullmatch(r"q1_(M|U)_gpt-6\.2-astra_high_\d{2}", name) or re.fullmatch(r"s2_(q3|q4|q5|q6|q7|q8|q9|q10|q11)_(M|U)_gpt-6\.2-astra_high_\d{2}", name)
    if m:
        q, arm = ("q1", m.group(1)) if name.startswith("q1_") else (m.group(1), m.group(2))
        sets[("gpt", arm)].append((q, name))
for x in json.load(open(os.path.join(S2, "run_plan_addendum.json"))):
    if x.get("phase") == "C2B":
        q, arm = x["pack"].split("_"); sets[("qwen", arm)].append((q, x["run_id"]))
for x in json.load(open(os.path.join(S2, "run_plan_claude.json"))):
    q, arm = x["pack"].split("_"); sets[("claude", arm)].append((q, x["run_id"]))
out = {}
for key, lst in sorted(sets.items()):
    cnt = collections.Counter(); ratios = []; perq = collections.defaultdict(collections.Counter)
    for q, rid in lst:
        d = load(rid)
        if d is None: continue
        base = q[:-1] if q.endswith("f") else q
        N = ref[q]["main"]["n"] if q in ref else (ref[base]["main"]["n"] if base in ref else None)
        c = classify(d.get("missing_data_handling"), d.get("n_analyzed"), N)
        cnt[c] += 1; perq[q][c] += 1
        if N and isinstance(d.get("n_analyzed"), (int, float)) and q in Q: ratios.append(d["n_analyzed"] / N)
    out[f"{key[0]}_{key[1]}"] = {"valid": sum(cnt.values()), "classes": dict(cnt), "median_share_analyzed": st.median(ratios) if ratios else None,
                                 "per_question": {q: dict(v) for q, v in perq.items()}}
    print(key, sum(cnt.values()), dict(cnt), "median share analyzed:", round(st.median(ratios), 3) if ratios else None)
json.dump(out, open(os.path.join(S2, "paper_analyses_20261128", "missing_handling.json"), "w"), indent=1)
