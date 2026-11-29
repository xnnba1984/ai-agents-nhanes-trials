"""Paper add-ons A2-A5 (2026-11-28), specified in review/STAGE2_PROTOCOL_ZH.md (2026-11-28 17:54) before running.
A2 E-values for the reference analyses (main model) and for the GPT masked-arm median hazard ratios (formula of code/stage2_reference.R).
A3 Weighted covariate distributions by exposure group for each question (unmasked packs; weights as in the reference analyses),
   with standardized differences.
A4 Representativeness: weighted age, sex, and race and ethnicity of each NHANES question population, next to the trial population
   (trial eligibility text taken from review/STAGE2_PROTOCOL_ZH.md section 3 and review/STAGE2_TRUTH_TABLE_ZH.md).
A5 Exact (Clopper-Pearson) 95% confidence intervals for the count proportions reported in the paper.
Usage: python3 -I code/paper_a2_a5_tables.py <pilot_root> <out_dir>
"""
import json, math, os, sys
import numpy as np, pandas as pd
from scipy import stats

PILOT, OUT = sys.argv[1], sys.argv[2]
S2 = os.path.join(PILOT, "stage2")
os.makedirs(OUT, exist_ok=True)

Q = {
 "q1": ("packs/q1_U/q1_data.csv", "RHQ540", None, 1999, 20, "mec", "Hormone therapy (ever use)", "Death from any cause"),
 "q3": ("stage2/packs/q3_U/data.csv", "RHQ540", "HEART_DEATH", 1999, 20, "mec", "Hormone therapy (ever use)", "Death from heart disease"),
 "q4": ("stage2/packs/q4_U/data.csv", "VITD_SUPP", None, 2007, 12, "int", "Vitamin D supplement", "Death from any cause"),
 "q5": ("stage2/packs/q5_U/data.csv", "VITE_SUPP", None, 2007, 12, "int", "Vitamin E supplement", "Death from any cause"),
 "q6": ("stage2/packs/q6_U/data.csv", "VITC_SUPP", None, 2007, 12, "int", "Vitamin C supplement", "Death from any cause"),
 "q7": ("stage2/packs/q7_U/data.csv", "FOLIC_SUPP", "HEART_DEATH", 2007, 12, "int", "Folic acid supplement", "Death from heart disease"),
 "q8": ("stage2/packs/q8_U/data.csv", "ASPIRIN", None, 2011, 8, "int", "Daily low-dose aspirin", "Death from any cause"),
 "q9": ("stage2/packs/q9_U/data.csv", "PPI", None, 1999, 20, "int", "Proton pump inhibitor", "Death from any cause"),
 "q10": ("stage2/packs/q10_U/data.csv", "STATIN", "CANCER_DEATH", 1999, 20, "int", "Statin", "Death from cancer"),
 "q11": ("stage2/packs/q11_U/data.csv", "STATIN", "HEART_DEATH", 1999, 20, "int", "Statin", "Death from heart disease"),
 "p1": ("stage2/packs/p1_U/data.csv", "STATIN", None, 1999, 20, "int", "Statin (STAREE question)", "Death from any cause"),
 "p2": ("stage2/packs/p2_U/data.csv", "ASPIRIN", None, 2011, 8, "mec", "Daily low-dose aspirin (ATTACK question)", "Death from any cause"),
}
TRIAL_POP = {
 "q1": "WHI hormone therapy trials: postmenopausal women aged 50 to 79 years",
 "q3": "WHI hormone therapy trials: postmenopausal women aged 50 to 79 years",
 "q4": "VITAL: men aged 50 years or older and women aged 55 years or older, United States",
 "q5": "HOPE: adults aged 55 years or older with vascular disease or diabetes plus another risk factor",
 "q6": "Physicians' Health Study II: male physicians aged 50 years or older",
 "q7": "HOPE-2: adults aged 55 years or older with vascular disease or diabetes",
 "q8": "ASPREE: adults aged 70 years or older (65 or older for U.S. Black and Hispanic participants) without cardiovascular disease, dementia, or disability",
 "q9": "COMPASS: adults with stable coronary or peripheral artery disease",
 "q10": "Statin trials in the CTT meta-analysis: adults at increased cardiovascular risk",
 "q11": "Statin trials in the CTT meta-analysis: adults at increased cardiovascular risk",
 "p1": "STAREE: adults aged 70 years or older without cardiovascular disease, diabetes, or dementia, Australia",
 "p2": "ATTACK: adults with chronic kidney disease and without cardiovascular disease, United Kingdom",
}
NHANES_POP = {
 "q1": "Women aged 50 or older, 1999-2018", "q3": "Women aged 50 or older, 1999-2018",
 "q4": "Adults aged 50 or older, 2007-2018", "q5": "Adults aged 55 or older, 2007-2018", "q6": "Adults aged 50 or older, 2007-2018",
 "q7": "Adults aged 40 or older with coronary heart disease, heart attack, stroke, or diabetes, 2007-2018",
 "q8": "Adults aged 70 or older without coronary heart disease, heart attack, or stroke, 2011-2018",
 "q9": "Adults aged 50 or older with coronary heart disease or heart attack, 1999-2018",
 "q10": "Adults aged 40 or older, 1999-2018", "q11": "Adults aged 40 or older, 1999-2018",
 "p1": "Adults aged 70 or older without cardiovascular disease or diabetes, 1999-2018",
 "p2": "Adults aged 40 or older with chronic kidney disease and without cardiovascular disease, 2011-2018",
}

def g(d, v):
    return d[v] if v in d.columns else pd.Series(np.nan, index=d.index)

def prep(qid):
    path, ex, out, start, years, wt, _, _ = Q[qid]
    d = pd.read_csv(os.path.join(PILOT, path))
    num = d.select_dtypes("number").columns
    d[num] = d[num].mask(d[num].abs() < 1e-30, 0)
    if ex == "RHQ540":
        d = d[d.RHQ540.isin([1, 2])].copy(); d["E"] = (d.RHQ540 == 1).astype(int)
    else:
        d = d[d[ex].notna()].copy(); d["E"] = (d[ex] == 1).astype(int)
    tcol = "PERMTH_EXM" if wt == "mec" else "PERMTH_INT"
    d["event"] = d.MORTSTAT if out is None else d[out]
    d = d[d[tcol].notna() & d.event.notna() & (d[tcol] >= 0)].copy()
    old = (start == 1999) & d.SDDSRVYR.isin([1, 2])
    if wt == "int":
        d["w"] = np.where(old, g(d, "WTINT4YR") * 4 / years, g(d, "WTINT2YR") * 2 / years)
    else:
        d["w"] = np.where(old, g(d, "WTMEC4YR") * 4 / years, g(d, "WTMEC2YR") * 2 / years)
    d = d[d.w.notna() & (d.w > 0)].copy()
    v = pd.DataFrame(index=d.index)
    v["Age, years"] = d.RIDAGEYR
    v["Female"] = (g(d, "RIAGENDR").fillna(2) == 2).astype(float)  # Q1 and Q3 packs are women only and carry no sex column
    r = d.RIDRETH1
    v["Non-Hispanic White"] = (r == 3).astype(float); v["Non-Hispanic Black"] = (r == 4).astype(float)
    v["Hispanic"] = r.isin([1, 2]).astype(float); v["Other race or multiracial"] = (r == 5).astype(float)
    ed = g(d, "DMDEDUC2")
    v["Education below high school"] = ed.isin([1, 2]).astype(float); v["High school graduate"] = (ed == 3).astype(float)
    v["Some college or more"] = ed.isin([4, 5]).astype(float)
    pir = g(d, "INDFMPIR"); v["Income-to-poverty ratio below 1.3"] = (pir < 1.3).astype(float); v["Income-to-poverty ratio missing"] = pir.isna().astype(float)
    ins = g(d, "HIQ011").where(g(d, "HIQ011").notna(), g(d, "HID010")); v["Health insurance"] = (ins == 1).astype(float)
    s20, s40 = g(d, "SMQ020"), g(d, "SMQ040")
    v["Current smoker"] = ((s20 == 1) & s40.isin([1, 2])).astype(float); v["Former smoker"] = ((s20 == 1) & (s40 == 3)).astype(float)
    v["Body mass index"] = g(d, "BMXBMI")
    v["Diabetes"] = (g(d, "DIQ010") == 1).astype(float); v["Hypertension"] = (g(d, "BPQ020") == 1).astype(float)
    v["Coronary heart disease or heart attack"] = ((g(d, "MCQ160C") == 1) | (g(d, "MCQ160E") == 1)).astype(float)
    v["Heart failure"] = (g(d, "MCQ160B") == 1).astype(float).where(g(d, "MCQ160B").notna() | ("MCQ160B" in d.columns), np.nan); v["Stroke"] = (g(d, "MCQ160F") == 1).astype(float)
    v["Cancer"] = (g(d, "MCQ220") == 1).astype(float)
    return d, v

def wmean(x, w):
    m = x.notna(); return float(np.average(x[m], weights=w[m])) if m.any() else float("nan")

def wvar(x, w):
    m = x.notna(); mu = np.average(x[m], weights=w[m]); return float(np.average((x[m] - mu) ** 2, weights=w[m]))

CONT = {"Age, years", "Body mass index"}
a3, a4, a6 = {}, {}, {}
for qid in Q:
    d, v = prep(qid)
    w = d.w
    rows = []
    for c in v.columns:
        x1, x0, w1, w0 = v.loc[d.E == 1, c], v.loc[d.E == 0, c], w[d.E == 1], w[d.E == 0]
        m1, m0 = wmean(x1, w1), wmean(x0, w0)
        if c in CONT:
            sd = math.sqrt((wvar(x1, w1) + wvar(x0, w0)) / 2); smd = (m1 - m0) / sd if sd > 0 else float("nan")
        else:
            den = math.sqrt((m1 * (1 - m1) + m0 * (1 - m0)) / 2); smd = (m1 - m0) / den if den > 0 else float("nan")
        rows.append({"variable": c, "exposed": m1 if c in CONT else 100 * m1, "unexposed": m0 if c in CONT else 100 * m0, "smd": smd})
    a3[qid] = {"exposure": Q[qid][6], "outcome": Q[qid][7], "n_exposed": int((d.E == 1).sum()), "n_unexposed": int((d.E == 0).sum()),
               "deaths_exposed": int(d.loc[d.E == 1, "event"].sum()), "deaths_unexposed": int(d.loc[d.E == 0, "event"].sum()), "rows": rows}
    tcol = "PERMTH_EXM" if Q[qid][5] == "mec" else "PERMTH_INT"; ty = np.maximum(d[tcol], 0.5) / 12
    a6[qid] = {}
    for e, lab in ((1, "exposed"), (0, "unexposed")):
        m = d.E == e
        a6[qid][lab] = {"n": int(m.sum()), "deaths": int(d.loc[m, "event"].sum()), "person_years": float(ty[m].sum()),
                        "median_followup_years": float(np.median(ty[m])),
                        "weighted_rate_per_1000py": float(1000 * (d.loc[m, "w"] * d.loc[m, "event"]).sum() / (d.loc[m, "w"] * ty[m]).sum())}
    a4[qid] = {"nhanes_population": NHANES_POP[qid], "trial_population": TRIAL_POP[qid], "n": int(len(d)),
               "mean_age": wmean(v["Age, years"], w), "female_pct": 100 * wmean(v["Female"], w),
               "nh_white_pct": 100 * wmean(v["Non-Hispanic White"], w), "nh_black_pct": 100 * wmean(v["Non-Hispanic Black"], w),
               "hispanic_pct": 100 * wmean(v["Hispanic"], w), "other_pct": 100 * wmean(v["Other race or multiracial"], w)}

# A2 E-values
ref = json.load(open(os.path.join(S2, "reference_results.json")))
pref = json.load(open(os.path.join(S2, "postcutoff_reference_20261127.json")))
main = json.load(open(os.path.join(S2, "analysis_main_20261125.json")))
def conv(h, common):
    return (1 - 0.5 ** math.sqrt(h)) / (1 - 0.5 ** math.sqrt(1 / h)) if common else h
def evalue(hr, lo=None, hi=None, common=True):
    rr = conv(hr, common); rr = 1 / rr if rr < 1 else rr
    e_pt = rr + math.sqrt(rr * (rr - 1))
    if lo is None:
        return {"point": e_pt}
    lim = hi if hr < 1 else lo
    if (hr < 1 and lim >= 1) or (hr > 1 and lim <= 1):
        e_ci = 1.0
    else:
        rl = conv(lim, common); rl = 1 / rl if rl < 1 else rl; e_ci = rl + math.sqrt(rl * (rl - 1))
    return {"point": e_pt, "ci": e_ci}
a2 = {}
for qid in ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]:
    mm = ref[qid]["main"]; common = mm["events"] / mm["n"] > 0.15
    gm = main["groups"][f"{qid}|M|neutral|gpt-6.2-astra|high|"]
    a2[qid] = {"common_outcome": common, "reference": {"hr": mm["hr"], "lo": mm["lo"], "hi": mm["hi"], **evalue(mm["hr"], mm["lo"], mm["hi"], common)},
               "agent_masked_median": {"hr": gm["hr_median"], **evalue(gm["hr_median"], common=common)}}

# A5 exact intervals
def cp(k, n):
    lo = stats.beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
    hi = stats.beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
    return {"k": k, "n": n, "p": k / n, "lo": lo, "hi": hi}
a5 = {"questions_missed_masked": cp(5, 10), "reference_covered": cp(4, 10), "postcutoff_runs_covered": cp(68, 70),
      "masked_guessed_exposure": cp(0, 201), "protective_when_significant_masked": cp(28, 38),
      "protective_when_significant_named": cp(11, 25), "agent_ci_covered_runs": cp(55, 110)}

json.dump({"A2_evalues": a2, "A3_covariates": a3, "A4_representativeness": a4, "A5_exact_ci": a5, "A6_rates": a6},
          open(os.path.join(OUT, "a2_a5_tables.json"), "w"), indent=1)
pd.DataFrame([{"question": q, **{k: v for k, v in a4[q].items()}} for q in a4]).to_csv(os.path.join(OUT, "a4_representativeness.csv"), index=False)
rows = [{"question": q, "variable": r["variable"], "exposed": r["exposed"], "unexposed": r["unexposed"], "smd": r["smd"]} for q in a3 for r in a3[q]["rows"]]
pd.DataFrame(rows).to_csv(os.path.join(OUT, "a3_covariates_by_exposure.csv"), index=False)
pd.DataFrame([{"question": q, "group": k, **v} for q in a6 for k, v in a6[q].items()]).to_csv(os.path.join(OUT, "a6_rates_by_exposure.csv"), index=False)
for q, e in a2.items():
    print(q, "ref", round(e["reference"]["hr"], 3), "E", round(e["reference"]["point"], 2), "Eci", round(e["reference"]["ci"], 2),
          "| agent", round(e["agent_masked_median"]["hr"], 3), "E", round(e["agent_masked_median"]["point"], 2))
for k, v in a5.items():
    print(k, f"{v['k']}/{v['n']} = {v['p']:.3f} ({v['lo']:.3f}-{v['hi']:.3f})")
for q in a4:
    print(q, a4[q]["n"], round(a4[q]["mean_age"], 1), round(a4[q]["female_pct"], 1), round(a4[q]["nh_white_pct"], 1), round(a4[q]["nh_black_pct"], 1), round(a4[q]["hispanic_pct"], 1))
print("max |smd| per question:", {q: round(max(abs(r["smd"]) for r in a3[q]["rows"] if r["smd"] == r["smd"]), 2) for q in a3})
