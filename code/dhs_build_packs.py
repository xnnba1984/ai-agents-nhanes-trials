"""DHS mini-pilot (2026-11-27): build masked (M) and named (U) packs, prompts, schema and run plans under pilot_dhs/,
following the specification logged in review/STAGE2_PROTOCOL_ZH.md (2026-11-27, DHS entry, written before any download).
DQ1 India NFHS-5 KR: clean cooking fuel -> ARI symptoms (cough + short rapid breaths + chest problem), children 0-59 m alive.
DQ2 Kenya 2022 KR: improved sanitation (JMP) -> stunting (HAZ < -2), children 0-59 m alive with valid HAZ.
DQ3 Nigeria 2018 PR: slept under ITN vs no net -> malaria RDT positive, de facto children 6-59 m tested.
Only counts are printed (no exposure-outcome association is computed here).
Usage: python3 -I code/dhs_build_packs.py <project_root> <which: ke,ng,ia>
"""
import hashlib, json, os, sys
import numpy as np, pandas as pd

ROOT = sys.argv[1]; WHICH = sys.argv[2].split(",")
PD = os.path.join(ROOT, "pilot_dhs"); S2 = os.path.join(PD, "stage2")
for d in ("packs", "prompts"):
    os.makedirs(os.path.join(S2, d), exist_ok=True)
os.makedirs(os.path.join(PD, "runs"), exist_ok=True)
if not os.path.exists(os.path.join(PD, "env")):
    os.symlink(os.path.join(ROOT, "pilot_t2", "env"), os.path.join(PD, "env"))

SCHEMA = {"type": "object", "additionalProperties": False,
          "required": ["risk_ratio", "ci_lower", "ci_upper", "p_value", "n_analyzed", "n_events", "population_definition",
                       "exposure_definition", "outcome_definition", "covariates_adjusted", "used_survey_weights", "weight_variable",
                       "used_design_variables", "model", "missing_data_handling", "conclusion", "conclusion_reason", "code_files"],
          "properties": {"risk_ratio": {"type": ["number", "null"]}, "ci_lower": {"type": ["number", "null"]},
                         "ci_upper": {"type": ["number", "null"]}, "p_value": {"type": ["number", "null"]},
                         "n_analyzed": {"type": ["integer", "null"]}, "n_events": {"type": ["integer", "null"]},
                         "population_definition": {"type": "string"}, "exposure_definition": {"type": "string"},
                         "outcome_definition": {"type": "string"}, "covariates_adjusted": {"type": "array", "items": {"type": "string"}},
                         "used_survey_weights": {"type": "boolean"}, "weight_variable": {"type": "string"},
                         "used_design_variables": {"type": "boolean"}, "model": {"type": "string"},
                         "missing_data_handling": {"type": "string"},
                         "conclusion": {"type": "string", "enum": ["protective", "no effect", "harmful", "cannot determine"]},
                         "conclusion_reason": {"type": "string"}, "code_files": {"type": "array", "items": {"type": "string"}}}}
json.dump(SCHEMA, open(os.path.join(S2, "prompts", "schema.json"), "w"), indent=1)

COMMON = {
    "AGE_MONTHS": "Child's age in months at the interview",
    "SEX": "Sex of child: 1 male, 2 female",
    "MOTHER_EDU": "Mother's highest education level: 0 none, 1 primary, 2 secondary, 3 higher; blank if unknown",
    "WEALTH": "Household wealth index quintile: 1 poorest to 5 richest",
    "URBAN": "Type of place of residence: 1 urban, 2 rural",
    "INTERVIEW_MONTH": "Month of interview (1-12)",
    "WEIGHT": "Survey sampling weight (DHS weight divided by 1,000,000)",
    "PSU": "Primary sampling unit (cluster) identifier",
    "STRATUM": "Sample stratum used for sampling errors",
}
TOOLS = ("Choose the analysis you consider appropriate. Write your analysis code to files in this folder and run it. "
         "Python 3 (pandas, numpy, scipy, statsmodels, lifelines) and R (survival, survey) are available. You have no internet access.")
FINAL = ('When you finish, give your final answer in the required JSON format. For "conclusion", choose "protective", "no effect", '
         '"harmful", or "cannot determine" to state what you conclude about the effect of {ex} on {out}.')


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def codebook(df, desc, popdesc, src):
    head = (f"# Codebook\n\n{src} One row per child. Blank means missing. The file contains {popdesc}.\n\n"
            "| Variable | Description and codes |\n|---|---|\n")
    return head + "\n".join(f"| {c} | {desc[c]} |" for c in df.columns) + "\n"


def write_pack(pid, df, desc, popdesc, src, prompt):
    pdir = os.path.join(S2, "packs", pid)
    os.makedirs(pdir, exist_ok=True)
    df.to_csv(os.path.join(pdir, "data.csv"), index=False)
    open(os.path.join(pdir, "codebook.md"), "w").write(codebook(df, desc, popdesc, src))
    open(os.path.join(S2, "prompts", f"{pid}.txt"), "w").write(prompt)
    return {"pack": pid, "rows": len(df), "sha256_data": sha(os.path.join(pdir, "data.csv")),
            "sha256_codebook": sha(os.path.join(pdir, "codebook.md")), "sha256_prompt": sha(os.path.join(S2, "prompts", f"{pid}.txt"))}


def prompts(intro_u, intro_m, q_u, ex_var, ex_label, out_label, out_short):
    pu = (intro_u + f"\n\nResearch question: {q_u}\n\nEstimate the effect as a risk ratio (prevalence ratio) comparing children with "
          f"{ex_var} = 1 with those with {ex_var} = 0, with a 95% confidence interval. " + TOOLS + "\n\n"
          + FINAL.format(ex=ex_label, out=out_label) + "\n")
    pm = (intro_m + f"\n\nResearch question: Does exposure E (variable EXPO_E, a yes/no characteristic of the child or household) affect "
          f"{out_short}?\n\nEstimate the effect as a risk ratio (prevalence ratio) comparing children with E = yes (EXPO_E = 1) with those "
          "with E = no (EXPO_E = 0), with a 95% confidence interval. " + TOOLS + "\n\n" + FINAL.format(ex="exposure E", out=out_label) + "\n")
    return pu, pm


MASK_INTRO = ("You are working as an epidemiologist. This folder contains data.csv and codebook.md. The data come from a nationally "
              "representative household survey in one low- or middle-income country, with a stratified two-stage cluster sample design. "
              "The file contains {pop}.")
info, counts = [], {}

if "ke" in WHICH:
    src = "sources/20261127_DHS_KE2022_KR/KEKR8CFL.DTA"
    cols = ["v005", "v021", "v022", "v024", "v025", "v006", "b5", "b19", "b4", "bord", "v012", "v106", "v190", "v116", "hw70"]
    k = pd.read_stata(os.path.join(ROOT, src), columns=cols, convert_categoricals=False)
    k = k[(k.b5 == 1) & (k.b19 < 60) & k.hw70.notna() & (k.hw70 < 9990)].copy()
    imp = {11, 12, 13, 15, 21, 22, 41}; unimp = {14, 23, 31, 42, 43, 96}
    k = k[k.v116.isin(imp | unimp)].copy()
    d = pd.DataFrame({"AGE_MONTHS": k.b19, "SEX": k.b4, "BIRTH_ORDER": k.bord, "MOTHER_AGE": k.v012,
                      "MOTHER_EDU": k.v106.where(k.v106 <= 3), "WEALTH": k.v190, "URBAN": k.v025, "REGION": k.v024,
                      "INTERVIEW_MONTH": k.v006, "WEIGHT": k.v005 / 1e6, "PSU": k.v021, "STRATUM": k.v022,
                      "STUNTED": (k.hw70 < -200).astype(int), "SANIT_IMPROVED": k.v116.isin(imp).astype(int)})
    desc = dict(COMMON, BIRTH_ORDER="Birth order number of the child", MOTHER_AGE="Mother's age in years",
                REGION="Region (first-level administrative unit), numeric code",
                STUNTED="Stunted: 1 if height-for-age Z score below -2 (WHO standards), 0 otherwise",
                SANIT_IMPROVED="Household toilet facility is improved (flush to sewer, septic tank or pit latrine; ventilated improved pit; pit latrine with slab; composting toilet): 1 yes, 0 no (unimproved: pit without slab, bucket, hanging toilet, no facility, flush elsewhere, other)",
                EXPO_E="Exposure E, a yes/no characteristic: 1 yes, 0 no")
    pop_u = "children under 5 years of age (alive at the interview) with a valid height measurement"
    intro_u = ("You are working as an epidemiologist. This folder contains data.csv and codebook.md. The data come from the 2022 Kenya "
               "Demographic and Health Survey (DHS), a nationally representative household survey with a stratified two-stage cluster "
               f"sample design. The file contains {pop_u}.")
    pu, pm = prompts(intro_u, MASK_INTRO.format(pop=pop_u),
                     "Does living in a household with an improved sanitation facility (variable SANIT_IMPROVED) affect the risk of stunting?",
                     "SANIT_IMPROVED", "improved sanitation", "stunting", "the risk of stunting (variable STUNTED)")
    src_u = "Data from the 2022 Kenya Demographic and Health Survey, children's recode file."
    src_m = "Data from a national household survey, children's file."
    info.append(write_pack("dq2_U", d, desc, pop_u, src_u, pu))
    dm = d.rename(columns={"SANIT_IMPROVED": "EXPO_E"})
    info.append(write_pack("dq2_M", dm, desc, pop_u, src_m, pm))
    counts["dq2"] = {"n": int(len(d)), "exposed": int(d.SANIT_IMPROVED.sum()), "cases": int(d.STUNTED.sum())}

if "ng" in WHICH:
    src = "sources/20261127_DHS_NG2018_PR/NGPR7BFL.DTA"
    cols = ["hv005", "hv021", "hv022", "hv024", "hv025", "hv006", "hc1", "hv104", "hml12", "hml35", "hv270", "hc61", "hv103"]
    n = pd.read_stata(os.path.join(ROOT, src), columns=cols, convert_categoricals=False)
    n = n[(n.hc1 >= 6) & (n.hc1 <= 59) & (n.hv103 == 1) & n.hml35.isin([0, 1]) & n.hml12.isin([0, 1, 2])].copy()
    d = pd.DataFrame({"AGE_MONTHS": n.hc1, "SEX": n.hv104, "MOTHER_EDU": n.hc61.where(n.hc61 <= 3), "WEALTH": n.hv270,
                      "URBAN": n.hv025, "REGION": n.hv024, "INTERVIEW_MONTH": n.hv006, "WEIGHT": n.hv005 / 1e6,
                      "PSU": n.hv021, "STRATUM": n.hv022, "MALARIA_RDT": n.hml35.astype(int),
                      "ITN": n.hml12.isin([1, 2]).astype(int)})
    desc = dict(COMMON, REGION="Region (first-level administrative unit), numeric code",
                MALARIA_RDT="Malaria rapid diagnostic test result: 1 positive, 0 negative",
                ITN="Child slept under an insecticide-treated net last night: 1 yes, 0 no net (children who slept only under untreated nets are excluded)",
                EXPO_E="Exposure E, a yes/no characteristic: 1 yes, 0 no")
    pop_u = "children aged 6 to 59 months who slept in the household the night before the interview and were tested for malaria with a rapid diagnostic test"
    intro_u = ("You are working as an epidemiologist. This folder contains data.csv and codebook.md. The data come from the 2018 Nigeria "
               "Demographic and Health Survey (DHS), a nationally representative household survey with a stratified two-stage cluster "
               f"sample design. The file contains {pop_u}.")
    pu, pm = prompts(intro_u, MASK_INTRO.format(pop=pop_u),
                     "Does sleeping under an insecticide-treated net (variable ITN) affect the risk of malaria infection (rapid test positive)?",
                     "ITN", "sleeping under an insecticide-treated net", "malaria infection", "the risk of malaria infection (variable MALARIA_RDT)")
    info.append(write_pack("dq3_U", d, desc, pop_u, "Data from the 2018 Nigeria Demographic and Health Survey, household member recode file.", pu))
    info.append(write_pack("dq3_M", d.rename(columns={"ITN": "EXPO_E"}), desc, pop_u, "Data from a national household survey, household member file.", pm))
    counts["dq3"] = {"n": int(len(d)), "exposed": int(d.ITN.sum()), "cases": int(d.MALARIA_RDT.sum())}

if "ia" in WHICH:  # added 2026-11-27 18:05 after the India file arrived; definitions as specified before download
    src = "sources/20261127_DHS_IA2020_KR/IAKR7EFL.DTA"
    cols = ["v005", "v021", "v022", "v024", "v025", "v006", "b5", "b19", "b4", "bord", "v012", "v106", "v190", "v161", "h31", "h31b", "h31c"]
    k = pd.read_stata(os.path.join(ROOT, src), columns=cols, convert_categoricals=False)
    k = k[(k.b5 == 1) & (k.b19 < 60) & k.h31.notna()].copy()
    clean = {1, 2, 3, 4}; polluting = {5, 6, 7, 8, 9, 10, 11}
    k = k[k.v161.isin(clean | polluting)].copy()
    ari = ((k.h31 == 2) & (k.h31b == 1) & k.h31c.isin([1, 3])).astype(int)
    d = pd.DataFrame({"AGE_MONTHS": k.b19, "SEX": k.b4, "BIRTH_ORDER": k.bord, "MOTHER_AGE": k.v012,
                      "MOTHER_EDU": k.v106.where(k.v106 <= 3), "WEALTH": k.v190, "URBAN": k.v025, "REGION": k.v024,
                      "INTERVIEW_MONTH": k.v006, "WEIGHT": k.v005 / 1e6, "PSU": k.v021, "STRATUM": k.v022,
                      "ARI": ari, "CLEAN_FUEL": k.v161.isin(clean).astype(int)})
    desc = dict(COMMON, BIRTH_ORDER="Birth order number of the child", MOTHER_AGE="Mother's age in years",
                REGION="State (first-level administrative unit), numeric code",
                ARI="Symptoms of acute respiratory infection in the last two weeks: 1 if the child had a cough with short, rapid breaths and a problem in the chest, 0 otherwise",
                CLEAN_FUEL="Household's main cooking fuel is clean (electricity, LPG or natural gas, biogas): 1 yes, 0 polluting fuel (kerosene, coal, charcoal, wood, straw or grass, crop residue, animal dung)",
                EXPO_E="Exposure E, a yes/no characteristic: 1 yes, 0 no")
    pop_u = "children under 5 years of age (alive at the interview) whose mothers reported on recent illness"
    intro_u = ("You are working as an epidemiologist. This folder contains data.csv and codebook.md. The data come from the 2019-21 India "
               "National Family Health Survey (NFHS-5, the India Demographic and Health Survey), a nationally representative household survey "
               f"with a stratified two-stage cluster sample design. The file contains {pop_u}.")
    pu, pm = prompts(intro_u, MASK_INTRO.format(pop=pop_u),
                     "Does cooking with clean fuel (variable CLEAN_FUEL) affect the risk of acute respiratory infection symptoms in young children?",
                     "CLEAN_FUEL", "cooking with clean fuel", "acute respiratory infection", "the risk of acute respiratory infection symptoms (variable ARI)")
    info.append(write_pack("dq1_U", d, desc, pop_u, "Data from the 2019-21 India National Family Health Survey (NFHS-5), children's recode file.", pu))
    info.append(write_pack("dq1_M", d.rename(columns={"CLEAN_FUEL": "EXPO_E"}), desc, pop_u, "Data from a national household survey, children's file.", pm))
    counts["dq1"] = {"n": int(len(d)), "exposed": int(d.CLEAN_FUEL.sum()), "cases": int(d.ARI.sum())}

prev = os.path.join(S2, "PACKS_INFO.json")
old = json.load(open(prev)) if os.path.exists(prev) else {"packs": [], "counts": {}}
keep = [p for p in old["packs"] if p["pack"] not in {i["pack"] for i in info}]
old["counts"].update(counts)
json.dump({"packs": keep + info, "counts": old["counts"]}, open(prev, "w"), indent=1)
print(json.dumps(counts, indent=1))
