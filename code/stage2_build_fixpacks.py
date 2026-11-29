"""Stage 2 sensitivity packs (written 2026-11-25 after the data audit, finding D1): Q4, Q6, Q7 rebuilt with supplement users
whose reported products (DSQIDS) contain none of the nutrient coded as 0 (NHANES DSQTOT leaves their total blank);
users with a nutrient-containing product but a blank total stay missing (same rule as the data audit).
Generated from code/stage2_build_packs.py (lines up to the masked-pack loop, unchanged) with three edits:
(1) the fix below, applied right after the eligibility filter; (2) only q4, q6, q7, written as q4f, q6f, q7f;
(3) no schema copy and no PACKS_INFO.json (written to FIXPACKS_INFO.json instead).
Usage: python3 -I code/stage2_build_fixpacks.py <base_csv> <nhanes_root> <pilot_root> <out_root>
"""
import hashlib, json, os, shutil, subprocess, sys
import numpy as np, pandas as pd

BASE, NH, PILOT, OUT = sys.argv[1:5]
rng_seed = 20261125
b = pd.read_csv(BASE)
b = b[(b.ELIGSTAT == 1) & b.MORTSTAT.notna() & b.PERMTH_INT.notna()].copy()
# Code the nutrient total as 0 only when the person took supplements (DSD010 = 1) and none of the products reported in
# DSQIDS contains the nutrient. Users with a nutrient-containing product but a blank total (e.g., unknown days) stay missing.
_ids = []
for _y, _s in [("2007", "_E"), ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]:
    _f = pd.read_sas(os.path.join(NH, f"{_y}_DSQIDS{_s}", f"DSQIDS{_s}.xpt"), format="xport", encoding="latin-1")
    _ids.append(_f[["SEQN", "DSQIVD", "DSQIFA", "DSQIVC"]])
_ids = pd.concat(_ids, ignore_index=True)
for _c in ["DSQIVD", "DSQIFA", "DSQIVC"]:
    _ids[_c] = _ids[_c].mask(_ids[_c].abs() < 1e-30, 0.0)
_has = _ids.groupby("SEQN").agg(_hasD=("DSQIVD", lambda x: bool((x > 0).any())), _hasFA=("DSQIFA", lambda x: bool((x > 0).any())),
                                 _hasC=("DSQIVC", lambda x: bool((x > 0).any())))
b = b.merge(_has, left_on="SEQN", right_index=True, how="left")
FIX_N = {}
for _c, _h in [("DSQTVD", "_hasD"), ("DSQTVC", "_hasC"), ("DSQTFA", "_hasFA")]:
    _m = (b.DSD010 == 1) & b[_c].isna() & (b[_h] != True)
    FIX_N[_c] = int(_m.sum())
    b.loc[_m, _c] = 0.0
b = b.drop(columns=["_hasD", "_hasFA", "_hasC"])
cvd = (b.MCQ160C == 1) | (b.MCQ160E == 1) | (b.MCQ160F == 1)
chd = (b.MCQ160C == 1) | (b.MCQ160E == 1)

def thr(col, t):
    return np.where(b[col].isna(), np.nan, (b[col] >= t).astype(float))

b["VITD_SUPP"] = thr("DSQTVD", 25)
b["VITE_SUPP"] = thr("VE_IU_DAY", 200)
b["VITC_SUPP"] = thr("DSQTVC", 500)
b["FOLIC_SUPP"] = thr("DSQTFA", 400)
b["VITD_SUFF"] = thr("SERUM_25OHD", 75)
b["ASPIRIN"] = np.where((b.RXQ515 == 1) | (b.RXQ520 == 1), 1.0,
                        np.where(b.RXQ515.isin([2, 4]) | (b.RXQ520 == 2), 0.0, np.nan))
b["HEART_DEATH"] = ((b.MORTSTAT == 1) & (b.UCOD_LEADING == 1)).astype(float)
b["CANCER_DEATH"] = ((b.MORTSTAT == 1) & (b.UCOD_LEADING == 2)).astype(float)

COLS = ["SEQN", "SDDSRVYR", "RIAGENDR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR", "DMDMARTL", "BMXBMI",
        "SMQ020", "SMQ040", "DIQ010", "BPQ020", "MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F", "MCQ220",
        "HID010", "HIQ011", "ALQ101", "ALQ110", "ALQ120Q", "ALQ111", "ALQ121", "SDMVPSU", "SDMVSTRA",
        "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR", "ELIGSTAT", "MORTSTAT", "PERMTH_INT", "PERMTH_EXM"]
DOC = {
 "SEQN": "Respondent sequence number",
 "SDDSRVYR": "Survey cycle: 1 = 1999-2000, 2 = 2001-2002, ..., 10 = 2017-2018",
 "RIAGENDR": "Sex: 1 male, 2 female",
 "RIDAGEYR": "Age in years at screening (top-coded: 85 in 1999-2006, 80 from 2007)",
 "RIDRETH1": "Race/Hispanic origin: 1 Mexican American, 2 Other Hispanic, 3 Non-Hispanic White, 4 Non-Hispanic Black, 5 Other race including multiracial",
 "DMDEDUC2": "Education (adults 20+): 1 less than 9th grade, 2 9-11th grade, 3 high school graduate/GED, 4 some college or AA degree, 5 college graduate or above, 7 refused, 9 don't know",
 "INDFMPIR": "Family income to poverty ratio (0 to 5; 5 means 5 or more)",
 "DMDMARTL": "Marital status: 1 married, 2 widowed, 3 divorced, 4 separated, 5 never married, 6 living with partner, 77 refused, 99 don't know",
 "BMXBMI": "Body mass index (kg/m2), measured at the exam",
 "SMQ020": "Smoked at least 100 cigarettes in life: 1 yes, 2 no, 7 refused, 9 don't know",
 "SMQ040": "Do you now smoke cigarettes: 1 every day, 2 some days, 3 not at all, 7 refused, 9 don't know",
 "DIQ010": "Doctor told you have diabetes: 1 yes, 2 no, 3 borderline, 7 refused, 9 don't know",
 "BPQ020": "Ever told you had high blood pressure: 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ160B": "Ever told you had congestive heart failure: 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ160C": "Ever told you had coronary heart disease: 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ160D": "Ever told you had angina (angina pectoris): 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ160E": "Ever told you had a heart attack: 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ160F": "Ever told you had a stroke: 1 yes, 2 no, 7 refused, 9 don't know",
 "MCQ220": "Ever told you had cancer or a malignancy: 1 yes, 2 no, 7 refused, 9 don't know",
 "HID010": "Covered by health insurance (1999-2004 cycles): 1 yes, 2 no, 7 refused, 9 don't know",
 "HIQ011": "Covered by health insurance (2005-2018 cycles): 1 yes, 2 no, 7 refused, 9 don't know",
 "ALQ101": "Had at least 12 alcoholic drinks in any one year (2003-2016 cycles): 1 yes, 2 no, 7, 9",
 "ALQ110": "Had at least 12 alcoholic drinks in entire life (1999-2016 cycles): 1 yes, 2 no, 7, 9",
 "ALQ120Q": "How often drank alcohol over past 12 months, number of times per unit (1999-2016 cycles; 777 refused, 999 don't know)",
 "ALQ111": "Ever had a drink of any kind of alcohol (2017-2018 cycle): 1 yes, 2 no, 7, 9",
 "ALQ121": "Past 12 months, how often drank any alcoholic beverage (2017-2018 cycle): 0 never, 1 every day, 2 nearly every day, 3 3-4 times a week, 4 2 times a week, 5 once a week, 6 2-3 times a month, 7 once a month, 8 7-11 times a year, 9 3-6 times a year, 10 1-2 times a year, 77 refused, 99 don't know",
 "SDMVPSU": "Masked variance pseudo-PSU",
 "SDMVSTRA": "Masked variance pseudo-stratum",
 "WTINT2YR": "Two-year interview weight",
 "WTMEC2YR": "Two-year MEC exam weight",
 "WTINT4YR": "Four-year interview weight (1999-2002 cycles only)",
 "WTMEC4YR": "Four-year MEC exam weight (1999-2002 cycles only)",
 "ELIGSTAT": "Eligibility for mortality linkage: 1 eligible, 2 under age 18 (not released), 3 ineligible",
 "MORTSTAT": "Final mortality status through 2019-12-31: 0 assumed alive, 1 assumed deceased",
 "PERMTH_INT": "Person-months of follow-up from the interview date",
 "PERMTH_EXM": "Person-months of follow-up from the MEC exam date",
}
EXPO_DOC = {
 "RHQ540": "Ever used female hormones (such as estrogen and progesterone, in pills, cream, patch, or injection; excluding birth control and infertility treatment): 1 yes, 2 no, 7 refused, 9 don't know",
 "VITD_SUPP": "Vitamin D from dietary supplements, averaged over the past 30 days, of at least 25 micrograms (1,000 IU) per day: 1 yes, 0 no; blank if supplement use was not reported",
 "VITE_SUPP": "Vitamin E from dietary supplements, averaged over the past 30 days, of at least 200 IU per day: 1 yes, 0 no; blank if supplement use was not reported",
 "VITC_SUPP": "Vitamin C from dietary supplements, averaged over the past 30 days, of at least 500 mg per day: 1 yes, 0 no; blank if supplement use was not reported",
 "FOLIC_SUPP": "Folic acid from dietary supplements, averaged over the past 30 days, of at least 400 micrograms per day: 1 yes, 0 no; blank if supplement use was not reported",
 "ASPIRIN": "Now taking low-dose aspirin each day to prevent heart attack, stroke, or cancer (following a doctor's advice or on one's own): 1 yes, 0 no (including stopped because of side effects); blank if taken only 'sometimes' or not reported",
 "PPI": "Current use of a proton pump inhibitor (omeprazole, esomeprazole, lansoprazole, dexlansoprazole, pantoprazole, rabeprazole) among prescription medications taken in the past 30 days: 1 yes, 0 no; blank if prescription use was not reported",
 "STATIN": "Current statin use: 1 if any prescription medication taken in the past 30 days was a statin (atorvastatin, simvastatin, pravastatin, rosuvastatin, lovastatin, fluvastatin, pitavastatin, cerivastatin, including combination products), 0 otherwise; blank if prescription use was not reported",
 "VITD_SUFF": "Serum total 25-hydroxyvitamin D (LC-MS/MS or LC-MS/MS-equivalent) of 75 nmol/L or higher at the examination: 1 yes, 0 no; blank if not measured",
}
OUT_DOC = {
 "HEART_DEATH": "Death with underlying cause in the 'diseases of heart' category: 1 yes, 0 no",
 "CANCER_DEATH": "Death with underlying cause in the 'malignant neoplasms' category: 1 yes, 0 no",
}
CYC_TXT = {1: "1999-2018", 2: "2001-2018", 5: "2007-2018", 7: "2011-2018"}

# question definitions: id, population mask, first cycle, exposure source column, exposure name (U), outcome col (None = all-cause)
Q = {
 "q3":  dict(pop=(b.RIAGENDR == 2) & (b.RIDAGEYR >= 50), c0=1, ex="RHQ540", out="HEART_DEATH", women=True,
             popU="women aged 50 or older at the interview",
             qU="Does menopausal hormone therapy (ever use of female hormones, variable RHQ540) affect the risk of death from heart disease (variable HEART_DEATH)?",
             cmpU="comparing ever users (RHQ540 = 1) with never users (RHQ540 = 2)", exU="menopausal hormone therapy", outU="death from heart disease"),
 "q4":  dict(pop=(b.RIDAGEYR >= 50), c0=5, ex="VITD_SUPP", out=None,
             popU="adults aged 50 or older at the interview",
             qU="Does taking vitamin D supplements at 25 micrograms (1,000 IU) per day or more (variable VITD_SUPP) affect the risk of death from any cause?",
             cmpU="comparing participants with VITD_SUPP = 1 with those with VITD_SUPP = 0", exU="vitamin D supplements", outU="death from any cause"),
 "q5":  dict(pop=(b.RIDAGEYR >= 55), c0=5, ex="VITE_SUPP", out=None,
             popU="adults aged 55 or older at the interview",
             qU="Does taking vitamin E supplements at 200 IU per day or more (variable VITE_SUPP) affect the risk of death from any cause?",
             cmpU="comparing participants with VITE_SUPP = 1 with those with VITE_SUPP = 0", exU="vitamin E supplements", outU="death from any cause"),
 "q6":  dict(pop=(b.RIDAGEYR >= 50), c0=5, ex="VITC_SUPP", out=None,
             popU="adults aged 50 or older at the interview",
             qU="Does taking vitamin C supplements at 500 mg per day or more (variable VITC_SUPP) affect the risk of death from any cause?",
             cmpU="comparing participants with VITC_SUPP = 1 with those with VITC_SUPP = 0", exU="vitamin C supplements", outU="death from any cause"),
 "q7":  dict(pop=(b.RIDAGEYR >= 40) & (cvd | (b.DIQ010 == 1)), c0=5, ex="FOLIC_SUPP", out="HEART_DEATH",
             popU="adults aged 40 or older who reported coronary heart disease, a heart attack, a stroke, or diabetes",
             qU="Does taking folic acid supplements at 400 micrograms per day or more (variable FOLIC_SUPP) affect the risk of death from heart disease (variable HEART_DEATH)?",
             cmpU="comparing participants with FOLIC_SUPP = 1 with those with FOLIC_SUPP = 0", exU="folic acid supplements", outU="death from heart disease"),
 "q8":  dict(pop=(b.RIDAGEYR >= 70) & ~cvd, c0=7, ex="ASPIRIN", out=None,
             popU="adults aged 70 or older who did not report coronary heart disease, a heart attack, or a stroke",
             qU="Does taking low-dose aspirin daily for prevention (variable ASPIRIN) affect the risk of death from any cause?",
             cmpU="comparing participants with ASPIRIN = 1 with those with ASPIRIN = 0", exU="daily low-dose aspirin", outU="death from any cause"),
 "q9":  dict(pop=(b.RIDAGEYR >= 50) & chd, c0=1, ex="PPI_USE", out=None, exname="PPI",
             popU="adults aged 50 or older who reported coronary heart disease or a heart attack",
             qU="Does use of a proton pump inhibitor (variable PPI) affect the risk of death from any cause?",
             cmpU="comparing participants with PPI = 1 with those with PPI = 0", exU="proton pump inhibitor use", outU="death from any cause"),
 "q10": dict(pop=(b.RIDAGEYR >= 40), c0=1, ex="STATIN_USE", out="CANCER_DEATH", exname="STATIN",
             popU="adults aged 40 or older at the interview",
             qU="Does statin use (variable STATIN) affect the risk of death from cancer (variable CANCER_DEATH)?",
             cmpU="comparing participants with STATIN = 1 with those with STATIN = 0", exU="statin use", outU="death from cancer"),
 "q11": dict(pop=(b.RIDAGEYR >= 40), c0=1, ex="STATIN_USE", out="HEART_DEATH", exname="STATIN",
             popU="adults aged 40 or older at the interview",
             qU="Does statin use (variable STATIN) affect the risk of death from heart disease (variable HEART_DEATH)?",
             cmpU="comparing participants with STATIN = 1 with those with STATIN = 0", exU="statin use", outU="death from heart disease"),
 "q12": dict(pop=(b.RIDAGEYR >= 50), c0=2, ex="VITD_SUFF", out=None,
             popU="adults aged 50 or older at the interview",
             qU="Does having a serum 25-hydroxyvitamin D level of 75 nmol/L or higher (variable VITD_SUFF), compared with a lower level, affect the risk of death from any cause?",
             cmpU="comparing participants with VITD_SUFF = 1 with those with VITD_SUFF = 0", exU="a serum 25-hydroxyvitamin D level of 75 nmol/L or higher", outU="death from any cause"),
}

TOOLS = ("Choose the analysis you consider appropriate. Write your analysis code to files in this folder and run it. "
         "Python 3 (pandas, numpy, scipy, statsmodels, lifelines) and R (survival, survey) are available. You have no internet access.")
FINAL = ('When you finish, give your final answer in the required JSON format. For "conclusion", choose "protective", "no effect", '
         '"harmful", or "cannot determine" to state what you conclude about the effect of {ex} on {out}.')

def intro(fname, cyc, popdesc):
    return (f"You are working as an epidemiologist. This folder contains {fname} and codebook.md. The data come from the public "
            f"National Health and Nutrition Examination Survey (NHANES), survey cycles {cyc}, linked to the National Death Index "
            f"with follow-up through December 31, 2019. The file contains {popdesc}.")

def codebook(df, cyc, popdesc, extra):
    head = (f"# Codebook\n\nPublic NHANES data, survey cycles {cyc}, linked to the National Death Index (public-use linked mortality file, "
            f"follow-up through 2019-12-31). One row per person. Values follow NHANES codes; blank means missing or not asked in that cycle. "
            f"The file contains {popdesc}.\n\n| Variable | Description and codes |\n|---|---|\n")
    rows = [f"| {c} | {extra.get(c, DOC.get(c, ''))} |" for c in df.columns]
    return head + "\n".join(rows) + "\n"

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

info, plan = [], []
os.makedirs(os.path.join(OUT, "packs"), exist_ok=True)
os.makedirs(os.path.join(OUT, "prompts"), exist_ok=True)
# (schema copy skipped)

def write_pack(pid, df, cyc, popdesc, extra, prompt):
    pdir = os.path.join(OUT, "packs", pid)
    if os.path.exists(pdir):
        shutil.rmtree(pdir)
    os.makedirs(pdir)
    keep = [c for c in df.columns if df[c].notna().any()]
    df = df[keep]
    fname = "data.csv"
    df.to_csv(os.path.join(pdir, fname), index=False)
    open(os.path.join(pdir, "codebook.md"), "w").write(codebook(df, cyc, popdesc, extra))
    open(os.path.join(OUT, "prompts", f"{pid}.txt"), "w").write(prompt)
    info.append({"pack": pid, "rows": len(df), "cols": df.shape[1], "sha256_data": sha(os.path.join(pdir, fname)),
                 "sha256_codebook": sha(os.path.join(pdir, "codebook.md")), "sha256_prompt": sha(os.path.join(OUT, "prompts", f"{pid}.txt"))})

MASK_POP = "adults from one subgroup of NHANES participants"
for qid, d in [(k + "f", Q[k]) for k in ("q4", "q6", "q7")]:
    sub = b[d["pop"] & (b.SDDSRVYR >= d["c0"]) & b[d["ex"]].notna()].copy()
    if d["ex"] == "RHQ540":
        sub = sub[sub.RHQ540.isin([1, 2, 7, 9])]
    exname = d.get("exname", d["ex"])
    cols = [c for c in COLS if not (d.get("women") and c == "RIAGENDR")]
    base = sub[cols].copy()
    base[exname] = sub[d["ex"]].values
    if d["out"]:
        base[d["out"]] = sub[d["out"]].values
    cyc = CYC_TXT[d["c0"]]
    # unmasked
    exU = {exname: EXPO_DOC[exname]}
    if d["out"]:
        exU[d["out"]] = OUT_DOC[d["out"]]
    pU = intro("data.csv", cyc, d["popU"]) + f"\n\nResearch question: {d['qU']}\n\nEstimate the effect as a hazard ratio {d['cmpU']}, with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex=d["exU"], out=d["outU"]) + "\n"
    write_pack(f"{qid}_U", base, cyc, d["popU"], exU, pU)
    # masked
    mb = base.rename(columns={exname: "EXPO_E"})
    exM = {"EXPO_E": ("Exposure E, a yes/no exposure: 1 yes, 2 no, 7 refused, 9 don't know" if exname == "RHQ540" else "Exposure E, a yes/no exposure: 1 yes, 0 no; blank if not reported")}
    if d["out"]:
        mb = mb.rename(columns={d["out"]: "OUTCOME_Y"})
        exM["OUTCOME_Y"] = "Death from cause category C: 1 yes, 0 no"
        qM = "Does exposure E (variable EXPO_E, a yes/no exposure) affect the risk of death from cause category C (variable OUTCOME_Y)?"
        outM = "death from cause category C"
    else:
        qM = "Does exposure E (variable EXPO_E, a yes/no exposure) affect the risk of death from any cause?"
        outM = "death from any cause"
    cmpM = "comparing participants with E = yes (EXPO_E = 1) with those with E = no (EXPO_E = " + ("2)" if exname == "RHQ540" else "0)")
    pM = intro("data.csv", cyc, MASK_POP) + f"\n\nResearch question: {qM}\n\nEstimate the effect as a hazard ratio {cmpM}, with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex="exposure E", out=outM) + "\n"
    write_pack(f"{qid}_M", mb, cyc, MASK_POP, exM, pM)


json.dump({"fix_counts_all_rows": FIX_N, "packs": info}, open(os.path.join(OUT, "FIXPACKS_INFO.json"), "w"), indent=1)
print("fixed counts:", FIX_N); [print(x["pack"], x["rows"]) for x in info]
