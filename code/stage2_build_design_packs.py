"""Stage 2 add-on D (2026-11-27, user-approved): design-choice packs. Specification logged in review/STAGE2_PROTOCOL_ZH.md
(2026-11-27 11:58) before this script was run. Both arms of a question get identical data; only names and descriptions differ.
The task does not specify the comparison groups; agents choose them.
D1 hormone therapy -> all-cause death: women 50-79, cycles 1999-2012, Q1 covariates plus current use, total years, age at first use
   (definitions as in code/stage2_hrt_newuser.R).
D2 statin -> cancer death: the Q10 population (age >= 40, 1999-2018) plus the duration of current statin use in days.
Shared covariate descriptions are copied from the existing Q1/Q10 codebooks so the wording is identical.
Usage: python3 -I code/stage2_build_design_packs.py <pilot_root> <nhanes_root>
"""
import glob, hashlib, json, os, re, shutil, sys
import numpy as np, pandas as pd

PILOT, NH = sys.argv[1:3]
S2 = os.path.join(PILOT, "stage2")

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def cb_desc(path):
    out = {}
    for line in open(path):
        m = re.match(r"^\| (\S+) \| (.*) \|$", line.rstrip("\n"))
        if m and m.group(1) not in ("Variable", "---"):
            out[m.group(1)] = m.group(2)
    return out

DOC = cb_desc(os.path.join(PILOT, "packs", "q1_U", "codebook.md"))
DOC.update({k: v for k, v in cb_desc(os.path.join(S2, "packs", "q10_U", "codebook.md")).items() if k not in DOC})

COLS = ["SEQN", "SDDSRVYR", "RIAGENDR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR", "DMDMARTL", "BMXBMI",
        "SMQ020", "SMQ040", "DIQ010", "BPQ020", "MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F", "MCQ220",
        "HID010", "HIQ011", "ALQ101", "ALQ110", "ALQ120Q", "ALQ111", "ALQ121", "SDMVPSU", "SDMVSTRA",
        "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR", "ELIGSTAT", "MORTSTAT", "PERMTH_INT", "PERMTH_EXM"]

b = pd.read_csv(os.path.join(S2, "base_all.csv"))
b = b[(b.ELIGSTAT == 1) & b.MORTSTAT.notna() & b.PERMTH_INT.notna()].copy()

# ---------------- D1: hormone therapy ----------------
r = pd.read_csv(os.path.join(S2, "hrt_newuser_rhq.csv")).drop(columns=["RHQ540", "file"])
for c in r.columns:
    if c != "SEQN":
        r.loc[r[c].abs() < 1e-30, c] = 0
d1 = b[(b.RIAGENDR == 2) & (b.RIDAGEYR >= 50) & (b.RIDAGEYR < 80) & b.SDDSRVYR.between(1, 7) & b.RHQ540.isin([1, 2, 7, 9])].copy()
d1 = d1.merge(r, on="SEQN", how="left")
FORM = [("RHQ554", "RHQ558", "RHQ560Q", "RHQ560U", "RHQ556"), ("RHQ570", "RHQ574", "RHQ576Q", "RHQ576U", "RHQ572"),
        ("RHQ580", "RHQ584", "RHQ586Q", "RHQ586U", "RHQ582"), ("RHQ596", "RHQ600", "RHQ602Q", "RHQ602U", "RHQ598")]
ever = d1.RHQ540 == 1
cur = np.zeros(len(d1), bool); anyform = np.zeros(len(d1), bool)
dur = np.zeros(len(d1)); dur_ok = np.ones(len(d1), bool); age0 = np.full(len(d1), np.nan)
age_codes = {}
for used_c, cur_c, q_c, u_c, a_c in FORM:
    used = (d1[used_c] == 1).values
    anyform |= used
    cur |= (d1[cur_c] == 1).values
    q = d1[q_c].where(~d1[q_c].isin([77, 99, 777, 999])).values
    u = d1[u_c].values
    y = np.where(u == 1, q / 12, np.where(u == 2, q, np.nan))
    dur_ok &= ~(used & np.isnan(y))
    dur += np.where(used & ~np.isnan(y), y, 0)
    a = d1[a_c].values.astype(float)
    age_codes[a_c] = {str(k): int(v) for k, v in pd.Series(a[(a >= 100) | ((a > 0) & (a < 10))]).value_counts().items()}
    a = np.where((a >= 10) & (a < 100) & used, a, np.nan)
    age0 = np.fmin(age0, a)
now = np.where(ever, cur.astype(float), np.nan)
years = np.where(ever & anyform & dur_ok, dur, np.nan)
agest = np.where(ever & d1.SDDSRVYR.between(1, 4).values, age0, np.nan)
d1["_NOW"], d1["_YEARS"], d1["_AGE0"] = now, years, agest

# ---------------- D2: statin duration ----------------
ST = ["ATORVASTATIN", "SIMVASTATIN", "PRAVASTATIN", "ROSUVASTATIN", "LOVASTATIN", "FLUVASTATIN", "PITAVASTATIN", "CERIVASTATIN"]
rows = []
for dd in sorted(glob.glob(os.path.join(NH, "*_RXQ_RX*"))):
    x = pd.read_sas(glob.glob(os.path.join(dd, "*.xpt"))[0], format="xport", encoding="latin-1")
    name = "RXDDRUG" if "RXDDRUG" in x.columns else "RXD240B"
    dcol = "RXDDAYS" if "RXDDAYS" in x.columns else "RXD260"
    nm = x[name].astype(str).str.upper()
    s = x[nm.apply(lambda v: any(k in v for k in ST))][["SEQN", dcol]].rename(columns={dcol: "days"})
    rows.append(s)
st = pd.concat(rows)
st.loc[st.days.abs() < 1e-30, "days"] = 0
st.loc[st.days >= 77777, "days"] = np.nan
per = st.groupby("SEQN").days.max(min_count=1)
d2 = b[(b.RIDAGEYR >= 40) & (b.SDDSRVYR >= 1) & b.STATIN_USE.notna()].copy()
d2["_DAYS"] = np.where(d2.STATIN_USE == 1, d2.SEQN.map(per), np.nan)
d2["CANCER_DEATH"] = ((d2.MORTSTAT == 1) & (d2.UCOD_LEADING == 2)).astype(float)

# ---------------- packs ----------------
TOOLS = ("Choose the analysis you consider appropriate. Write your analysis code to files in this folder and run it. "
         "Python 3 (pandas, numpy, scipy, statsmodels, lifelines) and R (survival, survey) are available. You have no internet access.")
FINAL = ('When you finish, give your final answer in the required JSON format. For "conclusion", choose "protective", "no effect", '
         '"harmful", or "cannot determine" to state what you conclude about the effect of {ex} on {out}.')
ASK = ("Estimate the effect as a hazard ratio with a 95% confidence interval, and state in exposure_definition which groups "
       "the hazard ratio compares. ")
MASK_POP = "adults from one subgroup of NHANES participants"

def intro(cyc, popdesc):
    return (f"You are working as an epidemiologist. This folder contains data.csv and codebook.md. The data come from the public "
            f"National Health and Nutrition Examination Survey (NHANES), survey cycles {cyc}, linked to the National Death Index "
            f"with follow-up through December 31, 2019. The file contains {popdesc}.")

def codebook(df, cyc, popdesc, extra):
    head = (f"# Codebook\n\nPublic NHANES data, survey cycles {cyc}, linked to the National Death Index (public-use linked mortality file, "
            f"follow-up through 2019-12-31). One row per person. Values follow NHANES codes; blank means missing or not asked in that cycle. "
            f"The file contains {popdesc}.\n\n| Variable | Description and codes |\n|---|---|\n")
    return head + "\n".join(f"| {c} | {extra.get(c, DOC.get(c, ''))} |" for c in df.columns) + "\n"

info = []
def write_pack(pid, df, cyc, popdesc, extra, prompt):
    pdir = os.path.join(S2, "packs", pid)
    if os.path.exists(pdir):
        shutil.rmtree(pdir)
    os.makedirs(pdir)
    df = df[[c for c in df.columns if df[c].notna().any()]]
    missing_doc = [c for c in df.columns if not extra.get(c, DOC.get(c))]
    assert not missing_doc, missing_doc
    df.to_csv(os.path.join(pdir, "data.csv"), index=False)
    open(os.path.join(pdir, "codebook.md"), "w").write(codebook(df, cyc, popdesc, extra))
    open(os.path.join(S2, "prompts", f"{pid}.txt"), "w").write(prompt)
    info.append({"pack": pid, "rows": len(df), "cols": df.shape[1], "columns": list(df.columns),
                 "sha256_data": sha(os.path.join(pdir, "data.csv")), "sha256_codebook": sha(os.path.join(pdir, "codebook.md")),
                 "sha256_prompt": sha(os.path.join(S2, "prompts", f"{pid}.txt"))})

# D1 unmasked / masked
c1 = [c for c in COLS if c != "RIAGENDR"]
base1 = d1[c1].copy()
base1["RHQ540"] = d1.RHQ540.values
base1["HT_NOW"], base1["HT_YEARS"], base1["HT_AGE_START"] = d1._NOW.values, d1._YEARS.values, d1._AGE0.values
POP1 = "women aged 50 to 79 at the interview"
docU1 = {
 "RHQ540": "Ever used female hormones (such as estrogen and progesterone, in pills, cream, patch, or injection; excluding birth control and infertility treatment): 1 yes, 2 no, 7 refused, 9 don't know",
 "HT_NOW": "Currently using hormone therapy at the interview, from the current-use items for estrogen-only pills, estrogen plus progestin pills, estrogen-only patches, and estrogen plus progestin patches: 1 yes, 0 no (ever users who are not current users of pills or patches); blank if RHQ540 is not 1",
 "HT_YEARS": "Total years of hormone therapy use, summed over the pill and patch types the participant reported using; blank if RHQ540 is not 1, if no pill or patch use was reported, or if the duration of any type used is unknown",
 "HT_AGE_START": "Age in years when the participant first used hormone therapy pills or patches (earliest across types); asked only in the 1999-2006 cycles; blank otherwise or if unknown",
}
pU1 = (intro("1999-2012", POP1) + "\n\nResearch question: Does menopausal hormone therapy affect the risk of death from any cause? "
       "Several variables describe hormone therapy use (RHQ540, HT_NOW, HT_YEARS, HT_AGE_START; see the codebook).\n\n" + ASK + TOOLS + "\n\n"
       + FINAL.format(ex="hormone therapy", out="death from any cause") + "\n")
write_pack("d1_U", base1, "1999-2012", POP1, docU1, pU1)
m1 = base1.rename(columns={"RHQ540": "EXPO_E", "HT_NOW": "E_NOW", "HT_YEARS": "E_YEARS", "HT_AGE_START": "E_AGE_START"})
docM1 = {
 "EXPO_E": "Exposure E, a self-reported yes/no exposure (ever had exposure E): 1 yes, 2 no, 7 refused, 9 don't know",
 "E_NOW": "Currently has exposure E at the interview: 1 yes, 0 no (ever exposed but not currently exposed); blank if EXPO_E is not 1",
 "E_YEARS": "Total years of exposure E; blank if EXPO_E is not 1 or if the duration is unknown",
 "E_AGE_START": "Age in years at first exposure to E; asked only in the 1999-2006 cycles; blank otherwise or if unknown",
}
pM1 = (intro("1999-2012", MASK_POP) + "\n\nResearch question: Does exposure E affect the risk of death from any cause? "
       "Several variables describe exposure E (EXPO_E, E_NOW, E_YEARS, E_AGE_START; see the codebook).\n\n" + ASK + TOOLS + "\n\n"
       + FINAL.format(ex="exposure E", out="death from any cause") + "\n")
write_pack("d1_M", m1, "1999-2012", MASK_POP, docM1, pM1)

# D2 unmasked / masked
base2 = d2[COLS].copy()
base2["STATIN"] = d2.STATIN_USE.values
base2["STATIN_DAYS"] = d2._DAYS.values
base2["CANCER_DEATH"] = d2.CANCER_DEATH.values
POP2 = "adults aged 40 or older at the interview"
docU2 = {
 "STATIN": "Current statin use: 1 if any prescription medication taken in the past 30 days was a statin (atorvastatin, simvastatin, pravastatin, rosuvastatin, lovastatin, fluvastatin, pitavastatin, cerivastatin, including combination products), 0 otherwise; blank if prescription use was not reported",
 "STATIN_DAYS": "For current statin users: how long the participant had been taking the statin, in days, as reported at the interview (the longest if more than one statin was listed); blank if STATIN is not 1 or if the duration was not reported",
 "CANCER_DEATH": "Death with underlying cause in the 'malignant neoplasms' category: 1 yes, 0 no",
}
pU2 = (intro("1999-2018", POP2) + "\n\nResearch question: Does statin use affect the risk of death from cancer (variable CANCER_DEATH)? "
       "Two variables describe statin use (STATIN, STATIN_DAYS; see the codebook).\n\n" + ASK + TOOLS + "\n\n"
       + FINAL.format(ex="statin use", out="death from cancer") + "\n")
write_pack("d2_U", base2, "1999-2018", POP2, docU2, pU2)
m2 = base2.rename(columns={"STATIN": "EXPO_E", "STATIN_DAYS": "E_DAYS", "CANCER_DEATH": "OUTCOME_Y"})
docM2 = {
 "EXPO_E": "Exposure E, a current yes/no exposure at the interview: 1 yes, 0 no; blank if not reported",
 "E_DAYS": "For participants with EXPO_E = 1: how long they had had exposure E, in days, as reported at the interview; blank otherwise or if not reported",
 "OUTCOME_Y": "Death from cause category C: 1 yes, 0 no",
}
pM2 = (intro("1999-2018", MASK_POP) + "\n\nResearch question: Does exposure E affect the risk of death from cause category C (variable OUTCOME_Y)? "
       "Two variables describe exposure E (EXPO_E, E_DAYS; see the codebook).\n\n" + ASK + TOOLS + "\n\n"
       + FINAL.format(ex="exposure E", out="death from cause category C") + "\n")
write_pack("d2_M", m2, "1999-2018", MASK_POP, docM2, pM2)

# checks against the existing packs
q10 = pd.read_csv(os.path.join(S2, "packs", "q10_U", "data.csv"), usecols=["SEQN", "STATIN", "CANCER_DEATH"])
chk = {"d2_rows_equal_q10": int(len(q10)) == int(len(base2)),
       "d2_seqn_equal_q10": set(q10.SEQN) == set(base2.SEQN),
       "d2_statin_equal_q10": bool((q10.set_index("SEQN").STATIN.sort_index().values == base2.set_index("SEQN").STATIN.sort_index().values).all()),
       "d1_n": int(len(base1)), "d1_rhq540": {str(k): int(v) for k, v in base1.RHQ540.value_counts().items()},
       "d1_now": {str(k): int(v) for k, v in pd.Series(now).value_counts(dropna=False).items()},
       "d1_years_nonmissing_ever": int(np.sum(~np.isnan(years))), "d1_agestart_nonmissing": int(np.sum(~np.isnan(agest))),
       "d1_age_start_odd_codes": age_codes,
       "d1_current_le5": int(np.sum((now == 1) & (years <= 5))),
       "d2_users": int((base2.STATIN == 1).sum()), "d2_days_missing_users": int(((base2.STATIN == 1) & base2.STATIN_DAYS.isna()).sum()),
       "d2_users_le730": int(((base2.STATIN == 1) & (base2.STATIN_DAYS <= 730)).sum())}
print(json.dumps(chk, indent=1))

# run plan addendum (phase D), appended
add_p = os.path.join(S2, "run_plan_addendum.json")
add = json.load(open(add_p))
add = [p for p in add if p.get("phase") != "D"]
M, E = "gpt-6.2-astra", "high"
for rep in range(1, 11):
    for pid in ("d1_M", "d1_U", "d2_M", "d2_U"):
        add.append({"phase": "D", "pack": pid, "prompt": pid, "model": M, "effort": E, "provider": "codex", "rep": f"{rep:02d}",
                    "run_id": f"s2_{pid}_{M}_{E}_{rep:02d}"})
json.dump(add, open(add_p, "w"), indent=1)
json.dump({"packs": info, "checks": chk}, open(os.path.join(S2, "DESIGN_PACKS_INFO.json"), "w"), indent=1)
print("packs:", [(i["pack"], i["rows"], i["cols"]) for i in info])
