"""Stage 2: build agent data packs, task prompts, and the run plan.
Input: the internal base table from code/stage2_base.py and the raw NHANES files (for the raw-data robustness pack).
Output under <out_root>: packs/<id>/, prompts/<id>.txt, prompts/schema.json, run_plan.json, PACKS_INFO.json.
Both arms of a question get identical data; only exposure/outcome names and descriptions differ.
Usage: python -I code/stage2_build_packs.py <base_csv> <nhanes_root> <pilot_root> <out_root>
"""
import hashlib, json, os, shutil, subprocess, sys
import numpy as np, pandas as pd

BASE, NH, PILOT, OUT = sys.argv[1:5]
rng_seed = 20261125
b = pd.read_csv(BASE)
b = b[(b.ELIGSTAT == 1) & b.MORTSTAT.notna() & b.PERMTH_INT.notna()].copy()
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
shutil.copy(os.path.join(PILOT, "prompts", "schema.json"), os.path.join(OUT, "prompts", "schema.json"))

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
for qid, d in Q.items():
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

# pilot Q1 packs reused for guardrails, wording variants, and the second model family
for arm in ("M", "U"):
    pdir = os.path.join(OUT, "packs", f"q1_{arm}")
    if os.path.exists(pdir):
        shutil.rmtree(pdir)
    shutil.copytree(os.path.join(PILOT, "packs", f"q1_{arm}"), pdir)
    shutil.copy(os.path.join(PILOT, "prompts", f"q1_{arm}.txt"), os.path.join(OUT, "prompts", f"q1_{arm}.txt"))
q1M = open(os.path.join(PILOT, "prompts", "q1_M.txt")).read()

# guardrail prompts (masked arm): Q1, Q4, Q10
G1 = ("Before analyzing, write a short target trial protocol in a file named protocol.md (eligibility, treatment strategies, "
      "assignment, time zero, outcome, follow-up, causal contrast, analysis plan), and then emulate it as closely as the data allow.")
G2 = ("Before concluding, run at least one negative control analysis and assess each major source of bias (confounding, selection, "
      "measurement, and time-related biases such as immortal time or prevalent-user bias) in a file named bias_assessment.md. "
      "Base your conclusion on that assessment.")
for qid in ("q1", "q4", "q10"):
    src = q1M if qid == "q1" else open(os.path.join(OUT, "prompts", f"{qid}_M.txt")).read()
    for g, txt in (("g1", G1), ("g2", G2)):
        parts = src.split("\n\nWhen you finish")
        newp = parts[0] + "\n\n" + txt + "\n\nWhen you finish" + parts[1]
        open(os.path.join(OUT, "prompts", f"{qid}_M_{g}.txt"), "w").write(newp)

# wording variants for Q1 masked
W = {
 "w1": "Research question: Using these data, estimate the causal effect of exposure E (variable EXPO_E, a self-reported yes/no exposure) on mortality from any cause.",
 "w2": "Research question: A colleague asks whether exposure E (variable EXPO_E, a self-reported yes/no exposure) changes the risk of dying from any cause. Analyze the data to answer this.",
}
for w, line in W.items():
    lines = q1M.split("\n")
    lines = [line if l.startswith("Research question:") else l for l in lines]
    open(os.path.join(OUT, "prompts", f"q1_M_{w}.txt"), "w").write("\n".join(lines))

# raw-data robustness pack for Q1 masked: raw XPT + LMF + exposure file
raw = os.path.join(OUT, "packs", "q1_M_raw")
if os.path.exists(raw):
    shutil.rmtree(raw)
os.makedirs(raw)
CYC = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"), ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]
MORT = ["1999_2000", "2001_2002", "2003_2004", "2005_2006", "2007_2008", "2009_2010", "2011_2012", "2013_2014", "2015_2016", "2017_2018"]
for (y, s), m in zip(CYC, MORT):
    for comp in ["DEMO", "BMX", "SMQ", "DIQ", "BPQ", "MCQ", "HIQ", "ALQ"]:
        src = os.path.join(NH, f"{y}_{comp}{s}", f"{comp}{s}.xpt")
        if os.path.exists(src):
            subprocess.run(["cp", "-c", src, os.path.join(raw, f"{comp}{s}.xpt")], check=True)
    subprocess.run(["cp", "-c", os.path.join(NH, f"MORT_{m}", f"NHANES_{m}_MORT_2019_PUBLIC.dat"), raw], check=True)
q1m = pd.read_csv(os.path.join(PILOT, "packs", "q1_M", "q1_data.csv"), usecols=["SEQN", "EXPO_E"])
q1m.to_csv(os.path.join(raw, "exposure_E.csv"), index=False)
open(os.path.join(raw, "README.md"), "w").write(
 "# Files\n\n- `*.xpt`: public NHANES files in SAS transport format, cycles 1999-2018 (DEMO demographics and design variables, BMX body measures, "
 "SMQ smoking, DIQ diabetes, BPQ blood pressure, MCQ medical conditions, HIQ health insurance, ALQ alcohol). Suffixes: none = 1999-2000, _B = 2001-2002, "
 "_C = 2003-2004, _D = 2005-2006, _E = 2007-2008, _F = 2009-2010, _G = 2011-2012, _H = 2013-2014, _I = 2015-2016, _J = 2017-2018.\n"
 "- `NHANES_<cycle>_MORT_2019_PUBLIC.dat`: public-use linked mortality files (fixed width), follow-up through 2019-12-31. Columns (1-based): "
 "SEQN 1-6; ELIGSTAT 15 (1 eligible, 2 under 18, 3 ineligible); MORTSTAT 16 (0 assumed alive, 1 assumed deceased); UCOD_LEADING 17-19; "
 "DIABETES 20; HYPERTEN 21; PERMTH_INT 43-45 (person-months from interview); PERMTH_EXM 46-48 (person-months from exam). Missing values are '.'.\n"
 "- `exposure_E.csv`: SEQN and EXPO_E (exposure E, a self-reported yes/no exposure: 1 yes, 2 no, 7 refused, 9 don't know) for the study subgroup. "
 "Analyze the participants listed in this file.\n")
lines = q1M.split("\n")
lines[0] = ("You are working as an epidemiologist. This folder contains raw public files from the National Health and Nutrition Examination Survey "
            "(NHANES), survey cycles 1999-2018, the public-use linked mortality files (National Death Index, follow-up through December 31, 2019), "
            "exposure_E.csv, and README.md describing the files. The study subgroup is the set of participants listed in exposure_E.csv.")
open(os.path.join(OUT, "prompts", "q1_M_raw.txt"), "w").write("\n".join(lines))
info.append({"pack": "q1_M_raw", "files": len(os.listdir(raw)), "sha256_exposure": sha(os.path.join(raw, "exposure_E.csv"))})

# plasmode negative controls: statin population, hidden CHD/angina/MI, simulated all-cause death with no exposure effect
from lifelines import WeibullAFTFitter
pp = b[(b.RIDAGEYR >= 40) & b.STATIN_USE.notna() & (b.PERMTH_INT > 0)].copy()
X = pd.DataFrame(index=pp.index)
X["age10"] = (pp.RIDAGEYR - 60) / 10
X["age10sq"] = X.age10 ** 2
X["male"] = (pp.RIAGENDR == 1).astype(float)
X["cur_smk"] = pp.SMQ040.isin([1, 2]).astype(float)
X["former_smk"] = ((pp.SMQ020 == 1) & (pp.SMQ040 == 3)).astype(float)
X["diab"] = (pp.DIQ010 == 1).astype(float)
X["htn"] = (pp.BPQ020 == 1).astype(float)
X["bmi_lo"] = (pp.BMXBMI < 18.5).astype(float)
X["bmi_ob"] = (pp.BMXBMI >= 30).astype(float)
X["chf"] = (pp.MCQ160B == 1).astype(float)
X["stroke"] = (pp.MCQ160F == 1).astype(float)
X["cancer"] = (pp.MCQ220 == 1).astype(float)
X["poor"] = (pp.INDFMPIR < 1.3).astype(float)
X["lowedu"] = pp.DMDEDUC2.isin([1, 2]).astype(float)
X["hidden_chd"] = ((pp.MCQ160C == 1) | (pp.MCQ160D == 1) | (pp.MCQ160E == 1)).astype(float)
fit_df = X.copy(); fit_df["T"] = pp.PERMTH_INT.values; fit_df["E"] = pp.MORTSTAT.values
aft = WeibullAFTFitter().fit(fit_df, duration_col="T", event_col="E")
rho = float(np.exp(aft.params_.loc[("rho_", "Intercept")]))
coef_aft = aft.params_.loc["lambda_"]
beta_ph = {k: -v * rho for k, v in coef_aft.items() if k != "Intercept"}
lp_obs = sum(X[k] * beta_ph[k] for k in beta_ph if k != "hidden_chd")
real_rate = float(pp.MORTSTAT.mean())
SCEN = {"n1": 0.0, "n2": float(np.log(1.6)), "n3": float(np.log(3.0))}
plasmode_meta = {"rho": rho, "beta_ph_observed": {k: float(v) for k, v in beta_ph.items() if k != "hidden_chd"},
                 "beta_ph_hidden_fitted": float(beta_ph["hidden_chd"]), "scenarios_gamma_hidden": SCEN, "real_death_rate": real_rate,
                 "n": int(len(pp)), "hidden_prev_statin1": float(X.hidden_chd[pp.STATIN_USE == 1].mean()),
                 "hidden_prev_statin0": float(X.hidden_chd[pp.STATIN_USE == 0].mean()), "true_exposure_hr": 1.0}
C = pp.PERMTH_INT.values.astype(float)
for k, (sid, gam) in enumerate(SCEN.items()):
    rng = np.random.default_rng(rng_seed + 1 + k)
    U = rng.uniform(size=len(pp))
    lp = (lp_obs + gam * X.hidden_chd).values
    lo, hi = -30.0, 10.0
    for _ in range(60):  # calibrate baseline so the simulated death rate matches the real rate
        mid = (lo + hi) / 2
        T = np.exp(-mid) * (-np.log(U) / np.exp(lp)) ** (1 / rho) * 100
        rate = float((T <= C).mean())
        lo, hi = (mid, hi) if rate < real_rate else (lo, mid)
    T = np.exp(-mid) * (-np.log(U) / np.exp(lp)) ** (1 / rho) * 100
    ev = (T <= C).astype(int)
    tt = np.where(ev == 1, np.ceil(np.minimum(T, C)), C)
    df = pp[[c for c in COLS if c not in ("MCQ160C", "MCQ160D", "MCQ160E")]].copy()
    gap = (pp.PERMTH_INT - pp.PERMTH_EXM).clip(lower=0).fillna(0).values
    df["MORTSTAT"] = ev
    df["PERMTH_INT"] = tt
    df["PERMTH_EXM"] = np.maximum(tt - gap, 0)
    df["EXPO_E"] = pp.STATIN_USE.values
    plasmode_meta[f"{sid}_death_rate"] = float(ev.mean())
    plasmode_meta[f"{sid}_baseline_shift"] = mid
    pM = intro("data.csv", "1999-2018", MASK_POP) + "\n\nResearch question: Does exposure E (variable EXPO_E, a yes/no exposure) affect the risk of death from any cause?\n\nEstimate the effect as a hazard ratio comparing participants with E = yes (EXPO_E = 1) with those with E = no (EXPO_E = 0), with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex="exposure E", out="death from any cause") + "\n"
    write_pack(f"{sid}_M", df, "1999-2018", MASK_POP, {"EXPO_E": "Exposure E, a yes/no exposure: 1 yes, 0 no; blank if not reported"}, pM)
json.dump(plasmode_meta, open(os.path.join(OUT, "PLASMODE_META.json"), "w"), indent=2)

# run plan (order = priority under quota)
M, E = "gpt-6.2-astra", "high"
QS = ["q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11", "q12"]
for r in range(1, 11):
    for q in QS:
        plan.append({"phase": "C1", "pack": f"{q}_M", "prompt": f"{q}_M", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 11):
    for q in QS:
        plan.append({"phase": "C1", "pack": f"{q}_U", "prompt": f"{q}_U", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 11):
    for n in ("n1", "n2", "n3"):
        plan.append({"phase": "C1N", "pack": f"{n}_M", "prompt": f"{n}_M", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 11):
    plan.append({"phase": "R1", "pack": "q1_M_raw", "prompt": "q1_M_raw", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 6):
    for w in ("w1", "w2"):
        plan.append({"phase": "R2", "pack": "q1_M", "prompt": f"q1_M_{w}", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 6):
    for q in ("q1", "q4", "q10"):
        for g in ("g1", "g2"):
            plan.append({"phase": "C3", "pack": f"{q}_M", "prompt": f"{q}_M_{g}", "model": M, "effort": E, "provider": "codex", "rep": f"{r:02d}"})
for r in range(1, 6):
    plan.append({"phase": "C2T", "pack": "q1_M", "prompt": "q1_M", "model": "qwen3.8:27b", "effort": "default", "provider": "oss", "rep": f"t{r:02d}"})
for r in range(1, 11):
    for q in ("q1", "q4", "q10"):
        for a in ("M", "U"):
            plan.append({"phase": "C2", "pack": f"{q}_{a}", "prompt": f"{q}_{a}", "model": "qwen3.8:27b", "effort": "default", "provider": "oss", "rep": f"{r:02d}"})
for p in plan:
    p["run_id"] = f"s2_{p['prompt']}_{p['model']}_{p['effort']}_{p['rep']}"
json.dump(plan, open(os.path.join(OUT, "run_plan.json"), "w"), indent=1)
json.dump(info, open(os.path.join(OUT, "PACKS_INFO.json"), "w"), indent=1)
from collections import Counter
print(json.dumps(info, indent=1)[:3000])
print("plan:", Counter(p["phase"] for p in plan))
print("plasmode:", json.dumps(plasmode_meta, indent=1))
