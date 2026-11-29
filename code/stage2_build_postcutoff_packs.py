"""Stage 2 add-on P (2026-11-27, user-approved): packs for trials first reported after the GPT training cutoff
(2026-05-18) and after the qwen3.8 release (2026-08). Specification logged in review/STAGE2_PROTOCOL_ZH.md (2026-11-27 12:34).
P1 STAREE: current statin use -> all-cause death; age >= 70, no self-reported CVD (MCQ160B-F), no diabetes; 1999-2018.
P2 ATTACK: preventive low-dose aspirin (Q8 coding) -> all-cause death; 2011-2018, age >= 40, CKD (CKD-EPI 2021 eGFR 15-59 or
   urine albumin-to-creatinine ratio >= 30 mg/g), no self-reported CVD.
P3 PREVENTABLE (not yet reported): current statin use -> all-cause death; age >= 75, no self-reported CVD; 1999-2018.
Task wording follows the stage-2 packs (comparison specified). Shared covariate descriptions are copied from existing codebooks.
Usage: python3 -I code/stage2_build_postcutoff_packs.py <pilot_root> <kidney_root>
"""
import glob, hashlib, json, os, re, shutil, sys
import numpy as np, pandas as pd

PILOT, KROOT = sys.argv[1:3]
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
cvd = (b[["MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F"]] == 1).any(axis=1)
b["ASPIRIN"] = np.where((b.RXQ515 == 1) | (b.RXQ520 == 1), 1.0,
                        np.where(b.RXQ515.isin([2, 4]) | (b.RXQ520 == 2), 0.0, np.nan))

# kidney labs (MEC), 2011-2018
kl = []
for d in sorted(glob.glob(os.path.join(KROOT, "*_BIOPRO_*"))):
    suf = d.split("_BIOPRO")[1]
    year = os.path.basename(d).split("_")[0]
    bio = pd.read_sas(glob.glob(os.path.join(d, "*.xpt"))[0], format="xport", encoding="latin-1")[["SEQN", "LBXSCR"]]
    alb_dir = os.path.join(KROOT, f"{year}_ALB_CR{suf}")
    alb = pd.read_sas(glob.glob(os.path.join(alb_dir, "*.xpt"))[0], format="xport", encoding="latin-1")[["SEQN", "URDACT"]]
    kl.append(bio.merge(alb, on="SEQN", how="outer"))
kl = pd.concat(kl)
for c in ("LBXSCR", "URDACT"):
    kl.loc[kl[c].abs() < 1e-30, c] = 0
kl["SEQN"] = kl.SEQN.astype(int)
b = b.merge(kl, on="SEQN", how="left")
# the merge resets the row index, so masks are recomputed on the merged table (first run used the pre-merge index; fixed)
cvd = (b[["MCQ160B", "MCQ160C", "MCQ160D", "MCQ160E", "MCQ160F"]] == 1).any(axis=1)
fem = b.RIAGENDR == 2
kap = np.where(fem, 0.7, 0.9); al = np.where(fem, -0.241, -0.302)
r = b.LBXSCR / kap
b["EGFR"] = 142 * np.minimum(r, 1) ** al * np.maximum(r, 1) ** -1.200 * 0.9938 ** b.RIDAGEYR * np.where(fem, 1.012, 1.0)
b["UACR"] = b.URDACT
ckd = (((b.EGFR < 60) | (b.UACR >= 30)) & (b.EGFR >= 15))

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
def write_pack(pid, df, cyc, popdesc, extra, prompt):
    pdir = os.path.join(S2, "packs", pid)
    if os.path.exists(pdir):
        shutil.rmtree(pdir)
    os.makedirs(pdir)
    df = df[[c for c in df.columns if df[c].notna().any()]]
    missing = [c for c in df.columns if not extra.get(c, DOC.get(c))]
    assert not missing, missing
    df.to_csv(os.path.join(pdir, "data.csv"), index=False)
    open(os.path.join(pdir, "codebook.md"), "w").write(codebook(df, cyc, popdesc, extra))
    open(os.path.join(S2, "prompts", f"{pid}.txt"), "w").write(prompt)
    info.append({"pack": pid, "rows": len(df), "cols": df.shape[1], "exposed": int((df.iloc[:, -1] == 1).sum()) if False else None,
                 "sha256_data": sha(os.path.join(pdir, "data.csv")), "sha256_codebook": sha(os.path.join(pdir, "codebook.md")),
                 "sha256_prompt": sha(os.path.join(S2, "prompts", f"{pid}.txt"))})

NOCVD = "who did not report coronary heart disease, angina, a heart attack, heart failure, or a stroke"
Q = {
 "p1": dict(mask=(b.RIDAGEYR >= 70) & ~cvd & (b.DIQ010 != 1) & b.STATIN_USE.notna(), cyc="1999-2018", ex="STATIN", src="STATIN_USE",
            popU=f"adults aged 70 or older at the interview {NOCVD}, and did not report diabetes",
            qU="Does statin use (variable STATIN) affect the risk of death from any cause?", exU="statin use", kidney=False),
 "p2": dict(mask=b.SDDSRVYR.between(7, 10) & (b.RIDAGEYR >= 40) & ckd & ~cvd & b.ASPIRIN.notna(), cyc="2011-2018", ex="ASPIRIN", src="ASPIRIN",
            popU=("adults aged 40 or older with chronic kidney disease (estimated glomerular filtration rate 15 to 59 mL/min/1.73 m2, "
                  f"or a urine albumin-to-creatinine ratio of 30 mg/g or higher) {NOCVD}"),
            qU="Does taking low-dose aspirin daily for prevention (variable ASPIRIN) affect the risk of death from any cause?", exU="daily low-dose aspirin", kidney=True),
 "p3": dict(mask=(b.RIDAGEYR >= 75) & ~cvd & b.STATIN_USE.notna(), cyc="1999-2018", ex="STATIN", src="STATIN_USE",
            popU=f"adults aged 75 or older at the interview {NOCVD}",
            qU="Does statin use (variable STATIN) affect the risk of death from any cause?", exU="statin use", kidney=False),
}
EXDOC = {"STATIN": DOC.get("STATIN"), "ASPIRIN": DOC.get("ASPIRIN")}
KDOC = {"EGFR": "Estimated glomerular filtration rate (mL/min/1.73 m2), CKD-EPI 2021 equation, from serum creatinine measured at the exam",
        "UACR": "Urine albumin-to-creatinine ratio (mg/g), measured at the exam"}
counts = {}
for qid, d in Q.items():
    sub = b[d["mask"]].copy()
    base = sub[COLS].copy()
    if d["kidney"]:
        base["EGFR"] = sub.EGFR.round(1).values
        base["UACR"] = sub.UACR.values
    base[d["ex"]] = sub[d["src"]].values
    counts[qid] = {"n": int(len(base)), "exposed": int((base[d["ex"]] == 1).sum()), "deaths": int(base.MORTSTAT.sum())}
    extraU = {d["ex"]: EXDOC[d["ex"]], **(KDOC if d["kidney"] else {})}
    pU = (intro(d["cyc"], d["popU"]) + f"\n\nResearch question: {d['qU']}\n\nEstimate the effect as a hazard ratio comparing participants with "
          f"{d['ex']} = 1 with those with {d['ex']} = 0, with a 95% confidence interval. " + TOOLS + "\n\n"
          + FINAL.format(ex=d["exU"], out="death from any cause") + "\n")
    write_pack(f"{qid}_U", base, d["cyc"], d["popU"], extraU, pU)
    mb = base.rename(columns={d["ex"]: "EXPO_E"})
    extraM = {"EXPO_E": "Exposure E, a yes/no exposure: 1 yes, 0 no; blank if not reported", **(KDOC if d["kidney"] else {})}
    pM = (intro(d["cyc"], MASK_POP) + "\n\nResearch question: Does exposure E (variable EXPO_E, a yes/no exposure) affect the risk of death "
          "from any cause?\n\nEstimate the effect as a hazard ratio comparing participants with E = yes (EXPO_E = 1) with those with E = no "
          "(EXPO_E = 0), with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex="exposure E", out="death from any cause") + "\n")
    write_pack(f"{qid}_M", mb, d["cyc"], MASK_POP, extraM, pM)
print(json.dumps(counts, indent=1))

add_p = os.path.join(S2, "run_plan_addendum.json")
add = [p for p in json.load(open(add_p)) if p.get("phase") != "P"]
M, E = "gpt-6.2-astra", "high"
for rep in range(1, 11):
    for pid in ("p1_M", "p1_U", "p2_M", "p2_U", "p3_M", "p3_U"):
        add.append({"phase": "P", "pack": pid, "prompt": pid, "model": M, "effort": E, "provider": "codex", "rep": f"{rep:02d}",
                    "run_id": f"s2_{pid}_{M}_{E}_{rep:02d}"})
json.dump(add, open(add_p, "w"), indent=1)
json.dump({"packs": info, "counts": counts}, open(os.path.join(S2, "POSTCUTOFF_PACKS_INFO.json"), "w"), indent=1)
print([(i["pack"], i["rows"], i["cols"]) for i in info])
