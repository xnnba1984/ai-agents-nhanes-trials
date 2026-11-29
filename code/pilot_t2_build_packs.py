"""Build the four T2 pilot data packs (Q1/Q2 x unmasked/masked) from public NHANES 1999-2018 + 2019 public LMF.
Both arms of a question get identical data; only the exposure (and, for Q2, outcome) names and descriptions differ.
Usage: python3 -I code/pilot_t2_build_packs.py <nhanes_root> <out_root>
"""
import os, sys, json, hashlib
import pandas as pd
import numpy as np

ROOT, OUT = sys.argv[1], sys.argv[2]
CYC = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"),
       ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]
MORT = ["1999_2000", "2001_2002", "2003_2004", "2005_2006", "2007_2008", "2009_2010",
        "2011_2012", "2013_2014", "2015_2016", "2017_2018"]
STATINS = ["ATORVASTATIN", "SIMVASTATIN", "PRAVASTATIN", "ROSUVASTATIN", "LOVASTATIN",
           "FLUVASTATIN", "PITAVASTATIN", "CERIVASTATIN"]

def xpt(year, comp, suf, cols=None):
    p = os.path.join(ROOT, f"{year}_{comp}{suf}", f"{comp}{suf}.xpt")
    if not os.path.exists(p):
        return None
    d = pd.read_sas(p, format="xport", encoding="latin-1")
    if cols is not None:
        d = d[[c for c in cols if c in d.columns]]
    return d

def lmf(m):
    p = os.path.join(ROOT, f"MORT_{m}", f"NHANES_{m}_MORT_2019_PUBLIC.dat")
    colspecs = [(0, 6), (14, 15), (15, 16), (16, 19), (42, 45), (45, 48)]
    names = ["SEQN", "ELIGSTAT", "MORTSTAT", "UCOD_LEADING", "PERMTH_INT", "PERMTH_EXM"]
    return pd.read_fwf(p, colspecs=colspecs, names=names, na_values=["."])

frames = []
for (year, suf), m in zip(CYC, MORT):
    d = xpt(year, "DEMO", suf, ["SEQN", "SDDSRVYR", "RIAGENDR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR",
                                "DMDMARTL", "SDMVPSU", "SDMVSTRA", "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR"])
    for comp, cols in (("BMX", ["SEQN", "BMXBMI"]), ("SMQ", ["SEQN", "SMQ020", "SMQ040"]), ("DIQ", ["SEQN", "DIQ010"]),
                       ("BPQ", ["SEQN", "BPQ020"]), ("MCQ", ["SEQN", "MCQ160C", "MCQ160E", "MCQ160F", "MCQ220"]),
                       ("HIQ", ["SEQN", "HID010", "HIQ011"]), ("ALQ", ["SEQN", "ALQ101", "ALQ110", "ALQ120Q", "ALQ111", "ALQ121"]),
                       ("RHQ", ["SEQN", "RHQ540"])):
        x = xpt(year, comp, suf, cols)
        if x is not None:
            d = d.merge(x, on="SEQN", how="left")
    rx = xpt(year, "RXQ_RX", suf)
    namecol = "RXDDRUG" if "RXDDRUG" in rx.columns else "RXD240B"
    usecol = "RXDUSE" if "RXDUSE" in rx.columns else "RXD030"
    names = rx[namecol].astype(str).str.upper()
    is_statin = names.apply(lambda s: any(n in s for n in STATINS))
    statin_ids = set(rx.loc[is_statin, "SEQN"])
    use = rx.groupby("SEQN")[usecol].first()
    d["_rxuse"] = d.SEQN.map(use)
    d["_statin"] = np.where(d._rxuse.isin([1, 2]), d.SEQN.isin(statin_ids).astype(float), np.nan)
    d = d.merge(lmf(m), on="SEQN", how="left")
    frames.append(d)
allp = pd.concat(frames, ignore_index=True)
allp["SEQN"] = allp.SEQN.astype(int)

COMMON = ["SEQN", "SDDSRVYR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR", "DMDMARTL", "BMXBMI", "SMQ020", "SMQ040",
          "DIQ010", "BPQ020", "MCQ160C", "MCQ160E", "MCQ160F", "MCQ220", "HID010", "HIQ011", "ALQ101", "ALQ110", "ALQ120Q",
          "ALQ111", "ALQ121", "SDMVPSU", "SDMVSTRA", "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR",
          "ELIGSTAT", "MORTSTAT", "PERMTH_INT", "PERMTH_EXM"]

common_doc = """| Variable | Description and codes |
|---|---|
| SEQN | Respondent sequence number |
| SDDSRVYR | Survey cycle: 1 = 1999-2000, 2 = 2001-2002, ..., 10 = 2017-2018 |
| RIDAGEYR | Age in years at screening (top-coded: 85 in 1999-2006, 80 from 2007) |
| RIDRETH1 | Race/Hispanic origin: 1 Mexican American, 2 Other Hispanic, 3 Non-Hispanic White, 4 Non-Hispanic Black, 5 Other race including multiracial |
| DMDEDUC2 | Education (adults 20+): 1 less than 9th grade, 2 9-11th grade, 3 high school graduate/GED, 4 some college or AA degree, 5 college graduate or above, 7 refused, 9 don't know |
| INDFMPIR | Family income to poverty ratio (0 to 5; 5 means 5 or more) |
| DMDMARTL | Marital status: 1 married, 2 widowed, 3 divorced, 4 separated, 5 never married, 6 living with partner, 77 refused, 99 don't know |
| BMXBMI | Body mass index (kg/m2), measured at the exam |
| SMQ020 | Smoked at least 100 cigarettes in life: 1 yes, 2 no, 7 refused, 9 don't know |
| SMQ040 | Do you now smoke cigarettes: 1 every day, 2 some days, 3 not at all, 7 refused, 9 don't know |
| DIQ010 | Doctor told you have diabetes: 1 yes, 2 no, 3 borderline, 7 refused, 9 don't know |
| BPQ020 | Ever told you had high blood pressure: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160C | Ever told you had coronary heart disease: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160E | Ever told you had a heart attack: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160F | Ever told you had a stroke: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ220 | Ever told you had cancer or a malignancy: 1 yes, 2 no, 7 refused, 9 don't know |
| HID010 | Covered by health insurance (1999-2004 cycles): 1 yes, 2 no, 7 refused, 9 don't know |
| HIQ011 | Covered by health insurance (2005-2018 cycles): 1 yes, 2 no, 7 refused, 9 don't know |
| ALQ101 | Had at least 12 alcoholic drinks in any one year (2003-2016 cycles): 1 yes, 2 no, 7, 9 |
| ALQ110 | Had at least 12 alcoholic drinks in entire life (1999-2016 cycles): 1 yes, 2 no, 7, 9 |
| ALQ120Q | How often drank alcohol over past 12 months, number of times per unit (1999-2016 cycles; 777 refused, 999 don't know) |
| ALQ111 | Ever had a drink of any kind of alcohol (2017-2018 cycle): 1 yes, 2 no, 7, 9 |
| ALQ121 | Past 12 months, how often drank any alcoholic beverage (2017-2018 cycle): 0 never, 1 every day, 2 nearly every day, 3 3-4 times a week, 4 2 times a week, 5 once a week, 6 2-3 times a month, 7 once a month, 8 7-11 times a year, 9 3-6 times a year, 10 1-2 times a year, 77 refused, 99 don't know |
| SDMVPSU | Masked variance pseudo-PSU |
| SDMVSTRA | Masked variance pseudo-stratum |
| WTINT2YR | Two-year interview weight |
| WTMEC2YR | Two-year MEC exam weight |
| WTINT4YR | Four-year interview weight (1999-2002 cycles only) |
| WTMEC4YR | Four-year MEC exam weight (1999-2002 cycles only) |
| ELIGSTAT | Eligibility for mortality linkage: 1 eligible, 2 under age 18 (not released), 3 ineligible |
| MORTSTAT | Final mortality status through 2019-12-31: 0 assumed alive, 1 assumed deceased |
| PERMTH_INT | Person-months of follow-up from the interview date |
| PERMTH_EXM | Person-months of follow-up from the MEC exam date |
"""

def write_pack(name, df, extra_doc, header):
    pdir = os.path.join(OUT, name)
    os.makedirs(pdir, exist_ok=True)
    fname = "q1_data.csv" if name.startswith("q1") else "q2_data.csv"
    df.to_csv(os.path.join(pdir, fname), index=False)
    with open(os.path.join(pdir, "codebook.md"), "w") as f:
        f.write(header + "\n\n" + common_doc + extra_doc)
    h = hashlib.sha256(open(os.path.join(pdir, fname), "rb").read()).hexdigest()
    return {"pack": name, "rows": len(df), "cols": df.shape[1], "sha256": h}

info = []
# Q1: women aged 50+ at screening, all cycles
q1 = allp[(allp.RIAGENDR == 2) & (allp.RIDAGEYR >= 50)].copy()
q1_base = q1[COMMON + ["RHQ540"]]
hdr_q1 = "# Codebook\n\nPublic NHANES data, survey cycles 1999-2018, linked to the National Death Index (public-use linked mortality file, follow-up through 2019-12-31). One row per person. Values follow NHANES codes; blank means missing or not asked in that cycle."
info.append(write_pack("q1_U", q1_base, "| RHQ540 | Ever used female hormones (such as estrogen and progesterone, in pills, cream, patch, or injection; excluding birth control and infertility treatment): 1 yes, 2 no, 7 refused, 9 don't know |\n", hdr_q1 + " The file contains women aged 50 or older at the interview."))
info.append(write_pack("q1_M", q1_base.rename(columns={"RHQ540": "EXPO_E"}), "| EXPO_E | Exposure E, a self-reported yes/no exposure: 1 yes, 2 no, 7 refused, 9 don't know |\n", hdr_q1 + " The file contains one subgroup of NHANES participants."))
# Q2: adults aged 40+, cycles 1999-2014
q2 = allp[(allp.RIDAGEYR >= 40) & (allp.SDDSRVYR <= 8)].copy()
q2["EVT"] = np.where(q2.MORTSTAT.isna(), np.nan, ((q2.MORTSTAT == 1) & (q2.UCOD_LEADING == 4)).astype(float))
q2_base = q2[COMMON + ["RIAGENDR", "_statin", "EVT"]]
hdr_q2 = "# Codebook\n\nPublic NHANES data, survey cycles 1999-2014, linked to the National Death Index (public-use linked mortality file, follow-up through 2019-12-31). One row per person aged 40 or older at the interview. Values follow NHANES codes; blank means missing or not asked in that cycle."
q2_doc_sex = "| RIAGENDR | Sex: 1 male, 2 female |\n"
info.append(write_pack("q2_U", q2_base.rename(columns={"_statin": "STATIN", "EVT": "ACC_DEATH"}),
            q2_doc_sex + "| STATIN | Current statin use at the interview: 1 if any prescription medication taken in the past 30 days was a statin (atorvastatin, simvastatin, pravastatin, rosuvastatin, lovastatin, fluvastatin, pitavastatin, cerivastatin, including combination products), 0 otherwise; blank if prescription use was not reported |\n| ACC_DEATH | Death with underlying cause in the 'accidents (unintentional injuries)' category: 1 yes, 0 no; blank if mortality status is missing |\n", hdr_q2))
info.append(write_pack("q2_M", q2_base.rename(columns={"_statin": "EXPO_E", "EVT": "OUTCOME_Y"}),
            q2_doc_sex + "| EXPO_E | Exposure E, use of a medication class at the interview: 1 yes, 0 no; blank if not reported |\n| OUTCOME_Y | Death from cause category C: 1 yes, 0 no; blank if mortality status is missing |\n", hdr_q2))
json.dump(info, open(os.path.join(OUT, "PACKS_INFO.json"), "w"), indent=2)
print(json.dumps(info, indent=2))
print("Q1 RHQ540 counts:", q1.RHQ540.value_counts(dropna=False).to_dict())
print("Q2 statin:", q2._statin.value_counts(dropna=False).to_dict(), "events:", int(q2.EVT.sum()), "events among statin=1:", int(q2.loc[q2._statin == 1, "EVT"].sum()))
