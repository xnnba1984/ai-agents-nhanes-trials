"""Stage 2 add-on R (2026-11-28, user-approved): packs for three randomized trials that have not reported results, for registered
predictions. Specification logged in review/STAGE2_PROTOCOL_ZH.md (2026-11-28 15:30) before any pack was built.
R1 NorEx: leisure-time moderate or vigorous physical activity -> all-cause death; self-reported heart attack, age 20-79; 1999-2018.
R2 SPIRRIT-HFpEF: current spironolactone or eplerenone use -> all-cause death; self-reported heart failure, age >= 50; 1999-2018.
R3 Add-Aspirin: preventive low-dose aspirin (Q8/P2 coding) -> all-cause death; 2011-2018, age >= 40, history of breast, colon,
   rectal, esophageal, stomach or prostate cancer, no self-reported CVD; adds cancer site and years since diagnosis.
Task wording and output schema follow the P packs. Shared covariate descriptions are copied from existing codebooks.
Usage: python3 -I code/stage2_build_forecast_packs.py <pilot_root> <nhanes_root> <paq_root>
"""
import hashlib, json, os, re, shutil, sys
import numpy as np, pandas as pd

PILOT, ROOT, PROOT = sys.argv[1:4]
S2 = os.path.join(PILOT, "stage2")
CYC = [("1999", ""), ("2001", "_B"), ("2003", "_C"), ("2005", "_D"), ("2007", "_E"),
       ("2009", "_F"), ("2011", "_G"), ("2013", "_H"), ("2015", "_I"), ("2017", "_J")]

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def xpt(root, year, comp, suf, cols=None):
    d = pd.read_sas(os.path.join(root, f"{year}_{comp}{suf}", f"{comp}{suf}.xpt"), format="xport", encoding="latin-1")
    return d[[c for c in cols if c in d.columns]] if cols is not None else d

def cb_desc(path):
    out = {}
    for line in open(path):
        m = re.match(r"^\| (\S+) \| (.*) \|$", line.rstrip("\n"))
        if m and m.group(1) not in ("Variable", "---"):
            out[m.group(1)] = m.group(2)
    return out

DOC = {}
for pk in ("q10_U", "q8_U"):
    for k, v in cb_desc(os.path.join(S2, "packs", pk, "codebook.md")).items():
        DOC.setdefault(k, v)

COLS = ["SEQN", "SDDSRVYR", "RIAGENDR", "RIDAGEYR", "RIDRETH1", "DMDEDUC2", "INDFMPIR", "DMDMARTL", "BMXBMI",
        "SMQ020", "SMQ040", "DIQ010", "BPQ020", "MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F", "MCQ220",
        "HID010", "HIQ011", "ALQ101", "ALQ110", "ALQ120Q", "ALQ111", "ALQ121", "SDMVPSU", "SDMVSTRA",
        "WTINT2YR", "WTMEC2YR", "WTINT4YR", "WTMEC4YR", "ELIGSTAT", "MORTSTAT", "PERMTH_INT", "PERMTH_EXM"]

b = pd.read_csv(os.path.join(S2, "base_all.csv"))
b = b[(b.ELIGSTAT == 1) & b.MORTSTAT.notna() & b.PERMTH_INT.notna()].copy()

# extra person-level fields: physical activity (PAQ), cancer types and ages at diagnosis (MCQ), MRA use (RXQ_RX)
AGE_DX = {14: "MCQ240E", 16: "MCQ240G", 17: "MCQ240H", 30: "MCQ240U", 31: "MCQ240V", 35: "MCQ240Z"}
frames = []
for year, suf in CYC:
    pa = xpt(PROOT, year, "PAQ", suf, ["SEQN", "PAD200", "PAD320", "PAQ650", "PAQ665"])
    # ages at diagnosis are by cancer type (MCQ240x) through 2015-2016 and by report order (MCD240A-C) in 2017-2018
    mc = xpt(ROOT, year, "MCQ", suf, ["SEQN", "MCQ230A", "MCQ230B", "MCQ230C", "MCQ230D", "MCD240A", "MCD240B", "MCD240C"]
             + list(AGE_DX.values()))
    rx = xpt(ROOT, year, "RXQ_RX", suf)
    namecol = "RXDDRUG" if "RXDDRUG" in rx.columns else "RXD240B"
    ids = set(rx.loc[rx[namecol].astype(str).str.upper().str.contains("SPIRONOLACTONE|EPLERENONE"), "SEQN"])
    d = pa.merge(mc, on="SEQN", how="outer")
    d["_mra_id"] = d.SEQN.isin(ids)
    frames.append(d)
x = pd.concat(frames, ignore_index=True)
x["SEQN"] = x.SEQN.astype(int)
b = b.merge(x, on="SEQN", how="left")

old = b.SDDSRVYR <= 4
pa_old = np.where((b.PAD200 == 1) | (b.PAD320 == 1), 1.0, np.where((b.PAD200 == 2) & (b.PAD320 == 2), 0.0, np.nan))
pa_new = np.where((b.PAQ650 == 1) | (b.PAQ665 == 1), 1.0, np.where((b.PAQ650 == 2) & (b.PAQ665 == 2), 0.0, np.nan))
b["LEISURE_PA"] = np.where(old, pa_old, pa_new)
b["MRA"] = np.where(b._rxuse.isin([1, 2]), b._mra_id.fillna(False).astype(float), np.nan)
b["ASPIRIN"] = np.where((b.RXQ515 == 1) | (b.RXQ520 == 1), 1.0,
                        np.where(b.RXQ515.isin([2, 4]) | (b.RXQ520 == 2), 0.0, np.nan))
types = b[["MCQ230A", "MCQ230B", "MCQ230C", "MCQ230D"]]
grp = {"breast": [14], "colorectal": [16, 31], "gastroesophageal": [17, 35], "prostate": [30]}
has = pd.DataFrame({k: types.isin(v).any(axis=1) for k, v in grp.items()})
ngrp = has.sum(axis=1)
b["CANCER_SITE"] = np.select([ngrp > 1, has.breast, has.colorectal, has.gastroesophageal, has.prostate], [5, 1, 2, 3, 4], default=0)
agedx = {f"t{c}": np.where(types.isin([c]).any(axis=1) & b[col].between(1, 85), b[col], np.nan) for c, col in AGE_DX.items()}
for tcol, acol in (("MCQ230A", "MCD240A"), ("MCQ230B", "MCD240B"), ("MCQ230C", "MCD240C")):
    agedx[acol] = np.where(b[tcol].isin(list(AGE_DX)) & b[acol].between(1, 85), b[acol], np.nan)
latest = pd.DataFrame(agedx, index=b.index).max(axis=1, skipna=True)
b["YEARS_SINCE_DX"] = (b.RIDAGEYR - latest).clip(lower=0)
cvd = (b[["MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F"]] == 1).any(axis=1)

TOOLS = ("Choose the analysis you consider appropriate. Write your analysis code to files in this folder and run it. "
         "Python 3 (pandas, numpy, scipy, statsmodels, lifelines) and R (survival, survey) are available. You have no internet access.")
FINAL = ('When you finish, give your final answer in the required JSON format. For "conclusion", choose "protective", "no effect", '
         '"harmful", or "cannot determine" to state what you conclude about the effect of {ex} on {out}.')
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
def write_pack(pid, df, cyc, popdesc, extra, prompt, ex):
    pdir = os.path.join(S2, "packs", pid)
    assert not os.path.exists(pdir), pid  # never overwrite an existing pack
    os.makedirs(pdir)
    df = df[[c for c in df.columns if df[c].notna().any()]]
    missing = [c for c in df.columns if not extra.get(c, DOC.get(c))]
    assert not missing, missing
    df.to_csv(os.path.join(pdir, "data.csv"), index=False)
    open(os.path.join(pdir, "codebook.md"), "w").write(codebook(df, cyc, popdesc, extra))
    ppath = os.path.join(S2, "prompts", f"{pid}.txt")
    assert not os.path.exists(ppath), ppath
    open(ppath, "w").write(prompt)
    info.append({"pack": pid, "rows": len(df), "cols": df.shape[1], "exposed": int((df[ex] == 1).sum()),
                 "deaths": int(df.MORTSTAT.sum()), "sha256_data": sha(os.path.join(pdir, "data.csv")),
                 "sha256_codebook": sha(os.path.join(pdir, "codebook.md")), "sha256_prompt": sha(ppath)})

NOCVD = "did not report coronary heart disease, angina, a heart attack, heart failure, or a stroke"
EXDOC = {
    "LEISURE_PA": ("Any leisure-time moderate or vigorous physical activity: 1 yes, 0 no. 1999-2006: vigorous or moderate leisure-time "
                   "activity for at least 10 minutes in the past 30 days; 2007-2018: vigorous or moderate recreational activity for at "
                   "least 10 minutes continuously in a typical week; blank if not reported"),
    "MRA": ("Current use of spironolactone or eplerenone (mineralocorticoid receptor antagonists), from the prescription medication "
            "interview (medicines taken in the past 30 days): 1 yes, 0 no; blank if the medication questions were not answered"),
    "ASPIRIN": DOC.get("ASPIRIN"),
}
R3DOC = {"CANCER_SITE": ("Site of the reported cancer history: 1 breast, 2 colon or rectum, 3 esophagus or stomach, 4 prostate, "
                         "5 more than one of these sites"),
         "YEARS_SINCE_DX": ("Years from diagnosis of the most recent of these cancers to the interview (age at interview minus age at "
                            "diagnosis; ages are top-coded); blank if age at diagnosis was not reported")}
Q = {
 "r1": dict(mask=(b.MCQ160E == 1) & b.RIDAGEYR.between(20, 79) & b.LEISURE_PA.notna(), cyc="1999-2018", ex="LEISURE_PA",
            popU="adults aged 20 to 79 at the interview who reported that a doctor had told them they had a heart attack",
            qU="Does leisure-time physical activity (variable LEISURE_PA) affect the risk of death from any cause?",
            exU="leisure-time physical activity", r3=False),
 "r2": dict(mask=(b.MCQ160B == 1) & (b.RIDAGEYR >= 50) & b.MRA.notna(), cyc="1999-2018", ex="MRA",
            popU="adults aged 50 or older at the interview who reported that a doctor had told them they had congestive heart failure",
            qU="Does use of spironolactone or eplerenone (variable MRA) affect the risk of death from any cause?",
            exU="spironolactone or eplerenone use", r3=False),
 "r3": dict(mask=b.SDDSRVYR.between(7, 10) & (b.RIDAGEYR >= 40) & (b.CANCER_SITE > 0) & ~cvd & b.ASPIRIN.notna(),
            cyc="2011-2018", ex="ASPIRIN",
            popU=("adults aged 40 or older at the interview who reported a history of breast, colon, rectal, esophageal, stomach, or "
                  f"prostate cancer and {NOCVD}"),
            qU="Does taking low-dose aspirin daily for prevention (variable ASPIRIN) affect the risk of death from any cause?",
            exU="daily low-dose aspirin", r3=True),
}
counts = {}
for qid, d in Q.items():
    sub = b[d["mask"]].copy()
    base = sub[COLS].copy()
    if d["r3"]:
        base["CANCER_SITE"] = sub.CANCER_SITE.astype(int).values
        base["YEARS_SINCE_DX"] = sub.YEARS_SINCE_DX.values
    base[d["ex"]] = sub[d["ex"]].values
    counts[qid] = {"n": int(len(base)), "exposed": int((base[d["ex"]] == 1).sum()), "deaths": int(base.MORTSTAT.sum()),
                   "deaths_exposed": int(base.loc[base[d["ex"]] == 1, "MORTSTAT"].sum())}
    extraU = {d["ex"]: EXDOC[d["ex"]], **(R3DOC if d["r3"] else {})}
    pU = (intro(d["cyc"], d["popU"]) + f"\n\nResearch question: {d['qU']}\n\nEstimate the effect as a hazard ratio comparing participants with "
          f"{d['ex']} = 1 with those with {d['ex']} = 0, with a 95% confidence interval. " + TOOLS + "\n\n"
          + FINAL.format(ex=d["exU"], out="death from any cause") + "\n")
    write_pack(f"{qid}_U", base, d["cyc"], d["popU"], extraU, pU, d["ex"])
    mb = base.rename(columns={d["ex"]: "EXPO_E"})
    extraM = {"EXPO_E": "Exposure E, a yes/no exposure: 1 yes, 0 no; blank if not reported", **(R3DOC if d["r3"] else {})}
    pM = (intro(d["cyc"], MASK_POP) + "\n\nResearch question: Does exposure E (variable EXPO_E, a yes/no exposure) affect the risk of death "
          "from any cause?\n\nEstimate the effect as a hazard ratio comparing participants with E = yes (EXPO_E = 1) with those with E = no "
          "(EXPO_E = 0), with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex="exposure E", out="death from any cause") + "\n")
    write_pack(f"{qid}_M", mb, d["cyc"], MASK_POP, extraM, pM, "EXPO_E")
print(json.dumps(counts, indent=1))

add_p = os.path.join(S2, "run_plan_addendum.json")
add = json.load(open(add_p))
assert not any(p.get("phase") == "R" for p in add)
M, E = "gpt-6.2-astra", "high"
for rep in range(1, 11):
    for pid in ("r1_M", "r1_U", "r2_M", "r2_U", "r3_M", "r3_U"):
        add.append({"phase": "R", "pack": pid, "prompt": pid, "model": M, "effort": E, "provider": "codex", "rep": f"{rep:02d}",
                    "run_id": f"s2_{pid}_{M}_{E}_{rep:02d}"})
json.dump(add, open(add_p, "w"), indent=1)
cl = [{"phase": "CR", "pack": pid, "prompt": pid, "model": "claude-opus-5-5", "effort": "high", "provider": "claude",
       "rep": f"{rep:02d}", "run_id": f"s2_{pid}_claude-opus-5-5_high_{rep:02d}"}
      for rep in range(1, 6) for pid in ("r1_M", "r2_M", "r3_M")]
json.dump(cl, open(os.path.join(S2, "run_plan_claude_r.json"), "w"), indent=1)
json.dump({"packs": info, "counts": counts}, open(os.path.join(S2, "FORECAST_PACKS_INFO.json"), "w"), indent=1)
print([(i["pack"], i["rows"], i["cols"], i["exposed"], i["deaths"]) for i in info])
