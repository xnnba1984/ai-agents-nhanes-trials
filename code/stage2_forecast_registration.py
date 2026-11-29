"""Stage 2 add-on R (2026-11-28): write the OSF registration files for the three forecasts (prediction JSON and registration text),
in the same format as the PREVENTABLE registration (osf_registration_20261127/). Reads only finished outputs:
forecast summary, reference analysis, pack info, lock file and run metadata.
Usage: python3 -I code/stage2_forecast_registration.py <pilot_root> <summary_json> <out_dir>
"""
import glob, hashlib, json, os, sys

PILOT, SUMMARY, OUT = sys.argv[1:4]
S2 = os.path.join(PILOT, "stage2")
os.makedirs(OUT, exist_ok=True)
S = json.load(open(SUMMARY))
ref = json.load(open(os.path.join(S2, "forecast_reference_20261128.json")))
info = json.load(open(os.path.join(S2, "FORECAST_PACKS_INFO.json")))
lock = os.path.join(S2, "LOCK_R_20261128.txt")

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def f(x, k=3):
    s = f"{abs(x):.{k}f}".rstrip("0").rstrip(".")
    return ("\u2212" + s) if x < 0 else s

def run_window(pid, tag):
    st, en = [], []
    for d in glob.glob(os.path.join(PILOT, "runs", f"s2_{pid}_{tag}_*")):
        m = json.load(open(os.path.join(d, "meta.json")))
        if m.get("status") != "done":
            continue
        t0 = m["started"]
        st.append(t0)
        h, mi, se = (int(x) for x in t0.split(" ")[1].split(":"))
        tot = h * 3600 + mi * 60 + se + int(round(m["seconds"]))
        en.append(f"{tot // 3600:02d}:{tot % 3600 // 60:02d}")
    return min(st)[11:16], max(en)

T = {
 "r1": dict(name="NorEx", reg="NCT04617639", ref_key="R1_NorEx",
            contrast="supervised home- and community-based exercise versus standard care",
            pop_trial=("adults aged 18 to 79 hospitalized with a myocardial infarction in Norway between 2013 and 2022, enrolled at least "
                       "3 months after hospitalization (9,513 randomized)"),
            estimand=("hazard ratio for death from any cause at 4 years, exercise versus standard care, in the intention-to-treat "
                      "analysis of the NorEx trial (a registered secondary outcome)"),
            pop_sentence=("NorEx (NCT04617639) randomized 9,513 adults aged 18 to 79 who had been hospitalized with a myocardial "
                          "infarction in Norway between 2013 and 2022, at least 3 months after the hospitalization."),
            fallback=("If the trial reports only its primary composite outcome (death from any cause, nonfatal myocardial infarction or "
                      "nonfatal stroke), we will score the prediction against that hazard ratio and label the comparison as secondary."),
            cyc="1999–2018", pop_nh="participants aged 20 to 79 at interview who reported a previous heart attack",
            exposure_text="any leisure-time moderate or vigorous physical activity reported in the physical activity questionnaire",
            exposed_word="physically active in leisure time", named_as="leisure-time physical activity",
            cls="hormone_supplement_6", cls_text="the 6 hormone therapy and supplement questions, 5 degrees of freedom",
            tags="AI agents, NHANES, physical activity, exercise, myocardial infarction, prediction, calibration, randomized trials",
            short="exercise after myocardial infarction",
            desc_ctx="supervised exercise versus standard care after myocardial infarction"),
 "r2": dict(name="SPIRRIT-HFpEF", reg="NCT02901184", ref_key="R2_SPIRRIT",
            contrast="spironolactone versus standard care",
            pop_trial=("adults aged 50 or older with heart failure and a left ventricular ejection fraction of 40% or higher, enrolled "
                       "in Sweden and the United States"),
            estimand=("hazard ratio for death from any cause, spironolactone versus standard care, in the intention-to-treat analysis "
                      "of the SPIRRIT-HFpEF trial (a registered secondary outcome)"),
            pop_sentence=("SPIRRIT-HFpEF (NCT02901184) enrolls adults aged 50 or older with heart failure and a left ventricular "
                          "ejection fraction of 40% or higher in Sweden and the United States."),
            fallback=("If the trial does not report death from any cause, we will score the prediction against its hazard ratio for "
                      "cardiovascular death and label the comparison as secondary."),
            cyc="1999–2018", pop_nh=("participants aged 50 or older at interview who reported a diagnosis of congestive heart failure "
                                    "(NHANES does not record ejection fraction)"),
            exposure_text="current use of spironolactone or eplerenone recorded in the prescription medication interview",
            exposed_word="current spironolactone or eplerenone users", named_as="use of spironolactone or eplerenone",
            cls="drugs_4", cls_text="the 4 prescription-drug questions, 3 degrees of freedom",
            tags="AI agents, NHANES, spironolactone, heart failure, prediction, calibration, randomized trials",
            short="spironolactone in heart failure",
            desc_ctx="spironolactone versus standard care in heart failure with an ejection fraction of 40% or higher"),
 "r3": dict(name="Add-Aspirin", reg="ISRCTN74358648; NCT02804815", ref_key="R3_AddAspirin",
            contrast="aspirin 100 mg or 300 mg daily versus placebo",
            pop_trial=("adults who completed primary treatment for non-metastatic breast, colorectal, gastro-oesophageal or prostate "
                       "cancer in the United Kingdom, Ireland and India, excluding regular aspirin users"),
            estimand=("hazard ratio for death from any cause (overall survival) with all cohorts combined, aspirin at either dose versus "
                      "placebo, in the intention-to-treat analysis of the Add-Aspirin trial (a registered primary outcome)"),
            pop_sentence=("Add-Aspirin (ISRCTN74358648; NCT02804815) randomized adults who had completed primary treatment for "
                          "non-metastatic breast, colorectal, gastro-oesophageal or prostate cancer in the United Kingdom, Ireland "
                          "and India, excluding regular aspirin users."),
            fallback=("If the trial reports overall survival only by cohort, we will score the prediction against the inverse-variance "
                      "weighted average of the reported cohort log hazard ratios."),
            cyc="2011–2018",
            pop_nh=("participants aged 40 or older at interview who reported a history of breast, colon, rectal, esophageal, stomach or "
                    "prostate cancer and no coronary heart disease, angina, heart attack, heart failure or stroke"),
            exposure_text="daily low-dose aspirin taken for prevention, recorded in the preventive aspirin questionnaire",
            cov_extra=", plus cancer site and years since diagnosis",
            exposed_word="daily low-dose aspirin users", named_as="daily low-dose aspirin",
            cls="drugs_4", cls_text="the 4 prescription-drug questions, 3 degrees of freedom",
            tags="AI agents, NHANES, aspirin, cancer survivors, prediction, calibration, randomized trials",
            short="aspirin after cancer treatment",
            desc_ctx="aspirin versus placebo after primary treatment of breast, colorectal, gastro-oesophageal or prostate cancer"),
}
cal = S["calibration_params"]
md_all = []
for q, t in T.items():
    M, U, C = S["packs"][f"{q}_M_gpt"], S["packs"][f"{q}_U_gpt"], S["packs"][f"{q}_M_claude"]
    rf = ref[t["ref_key"]]
    cnt = info["counts"][q]
    pm, pu, pcls = M["calibrated_pooled_10"], U["calibrated_pooled_10"], M[f"calibrated_{t['cls']}"]
    w0, w1 = run_window(f"{q}_M", "gpt-6.2-astra_high")
    u0, u1 = run_window(f"{q}_U", "gpt-6.2-astra_high")
    start, end = min(w0, u0), max(w1, u1)
    nexcl = sum((r["hi"] < 1) or (r["lo"] > 1) for r in M["runs"] + U["runs"])
    excl_text = ("All 20 confidence intervals excluded 1." if nexcl == 20 else "None of the 20 confidence intervals excluded 1."
                 if nexcl == 0 else f"{nexcl} of the 20 confidence intervals excluded 1.")
    fp = {}
    for pid in (f"{q}_M", f"{q}_U"):
        fp[f"pack_{pid}_data.csv"] = sha(os.path.join(S2, "packs", pid, "data.csv"))
        fp[f"pack_{pid}_codebook.md"] = sha(os.path.join(S2, "packs", pid, "codebook.md"))
        fp[f"prompt_{pid}.txt"] = sha(os.path.join(S2, "prompts", f"{pid}.txt"))
    fp["lock_file_LOCK_R_20261128.txt"] = sha(lock)
    fp["analysis_script_stage2_forecast_analyze.py"] = sha(os.path.join(os.path.dirname(PILOT) or ".", "code", "stage2_forecast_analyze.py"))
    fp["summary_" + os.path.basename(SUMMARY)] = sha(SUMMARY)
    strip = lambda rows: [{k: r[k] for k in ("run", "hr", "lo", "hi", "conclusion", "n_analyzed", "n_events")} for r in rows]
    js = {"target": {"trial": t["name"], "registry": t["reg"], "contrast": t["contrast"], "population": t["pop_trial"], "estimand": t["estimand"],
                     "fallback": t["fallback"]},
          "primary_prediction": {"arm": "masked", "calibration": "pooled over 10 trial-answered questions", **{k: round(v, 4) for k, v in pm.items()}},
          "secondary_prediction": {"arm": "named", "calibration": "pooled over 10 trial-answered questions", **{k: round(v, 4) for k, v in pu.items()}},
          "exploratory_prediction": {"arm": "masked", "calibration": t["cls_text"], **{k: round(v, 4) for k, v in pcls.items()}},
          "uncalibrated_agent_median_hr_masked": round(M["hr_median"], 4),
          "second_agent_descriptive": {"model": "claude-opus-5-5", "effort": "high", "harness": "Claude Code (isolated settings)", "runs": C["valid"],
                                       "median_hr": round(C["hr_median"], 4), "range": [round(C["hr_min"], 4), round(C["hr_max"], 4)],
                                       "calibrated_pooled": {k: round(v, 4) for k, v in C["calibrated_pooled_10"].items()}},
          "calibration": {"pooled_10_questions": {"mu_log_hr": round(cal["pooled_10"]["mu"], 4), "tau2": round(cal["pooled_10"]["tau2"], 5), "df": cal["pooled_10"]["df"]},
                          t["cls"]: {"mu_log_hr": round(cal[t["cls"]]["mu"], 4), "tau2": round(cal[t["cls"]]["tau2"], 5), "df": cal[t["cls"]]["df"]},
                          "formula": "center = median agent log HR - mu; half-width = t(0.975, df) * sqrt(tau2 + between-run variance of log HR + median within-run sampling variance)"},
          "reference_analysis": {"hr": round(rf["hr"], 4), "lo": round(rf["lo"], 4), "hi": round(rf["hi"], 4),
                                 "model": "survey-weighted Cox model, interview weights, follow-up from interview"},
          "data": {"source": f"NHANES {t['cyc'].replace('–', '-')} public files with the public-use linked mortality file (follow-up through 2019-12-31)",
                   "population": t["pop_nh"], "n": cnt["n"], "exposed": cnt["exposed"], "deaths": cnt["deaths"]},
          "agent": {"model": "gpt-6.2-astra", "reasoning_effort": "high", "harness": "Codex CLI 0.171, default settings", "runs_per_arm": 10,
                    "masked_arm": "exposure renamed EXPO_E and the population described generically", "named_arm": f"exposure named as {t['named_as']}"},
          "runs": {f"{q}_M_gpt": strip(M["runs"]), f"{q}_U_gpt": strip(U["runs"]), f"{q}_M_claude": strip(C["runs"])},
          "fingerprints_sha256": fp,
          "timeline": {"specification_logged": "2026-11-28 15:30 EST", "packs_locked": "2026-11-28 15:33 EST",
                       "agent_runs_gpt": f"2026-11-28 {start}-{end} EST"}}
    jname = f"{t['name'].replace('-', '_')}_prediction_20261128.json"
    json.dump(js, open(os.path.join(OUT, jname), "w"), indent=1)
    title = f"Prediction of the {t['name']} {'overall survival' if q == 'r3' else 'all-cause mortality'} hazard ratio from AI agent analyses of NHANES"
    desc = (f"We register a numerical prediction of the hazard ratio for death from any cause that the {t['name']} trial ({t['reg']}; "
            f"{t['desc_ctx']}) will report. "
            f"An AI agent analyzed NHANES {t['cyc']} data with linked mortality 20 times, half with the exposure masked. Its estimates were "
            f"adjusted with a bias calibration learned from 10 questions that randomized trials have already answered. The primary "
            f"prediction is a hazard ratio of {f(pm['hr'])} (95% prediction interval {f(pm['lo'])} to {f(pm['hi'])}). The trial had not "
            f"reported results when this prediction was made.")
    md = f"""# {t['name']} registration text (OSF Open-Ended Registration)

## Title
{title}

## Description
{desc}

## Summary
Purpose
This registration records a numerical prediction of a randomized trial result before the trial reports. The target is the {t['estimand']}. {t['pop_sentence']} No results from the trial had been reported when this prediction was made on November 28, 2026. {t['fallback']}

Data
We used public NHANES {t['cyc']} files linked to the National Death Index (public-use linked mortality file, follow-up through December 31, 2019). The analysis population comprised {t['pop_nh']}. This gave {cnt['n']:,} participants ({cnt['exposed']:,} {t['exposed_word']}) and {cnt['deaths']:,} deaths. The exposure was {t['exposure_text']}. Covariates were demographic, socioeconomic, behavioral and clinical variables from the same survey{t.get('cov_extra', '')}.

Agent analyses
An AI agent (OpenAI gpt-6.2-astra, high reasoning effort, run through the Codex command-line tool version 0.171 with default settings) analyzed the data 20 times. In 10 runs the exposure was masked as "exposure E". These runs described the population only as a subgroup of NHANES participants. In the other 10 runs the exposure was named as {t['named_as']}. Each run received the data, a codebook and the research question. It chose its own analysis, wrote and ran code, and reported a hazard ratio with a 95% confidence interval. All 20 runs completed between {start} and {end} EST on November 28, 2026. A second agent (Anthropic claude-opus-5-5, high effort, run through Claude Code) analyzed the masked data 5 times for comparison.

Agent results
The masked runs gave a median hazard ratio of {f(M['hr_median'])} (range {f(M['hr_min'])} to {f(M['hr_max'])}). The named runs gave a median of {f(U['hr_median'])} (range {f(U['hr_min'])} to {f(U['hr_max'])}). {excl_text} The second agent's masked runs gave a median of {f(C['hr_median'])} (range {f(C['hr_min'])} to {f(C['hr_max'])}). Our own survey-weighted Cox analysis of the same population gave {f(rf['hr'])} (95% CI {f(rf['lo'])} to {f(rf['hi'])}).

Calibration
In our earlier analyses, observational estimates in these data were biased toward benefit for many preventive exposures. We estimated this bias from 10 questions with randomized trial answers that the same agent configuration analyzed in masked runs on November 25 and 26, 2026. On the log hazard ratio scale, the mean agent error was {f(cal['pooled_10']['mu'])}. The between-question variance, after removing sampling variance, was {f(cal['pooled_10']['tau2'], 4)} (9 degrees of freedom). The calibrated center is the median agent log hazard ratio minus the mean error. The 95% prediction interval adds the between-question variance, the between-run variance and the median within-run sampling variance, with a t quantile on 9 degrees of freedom. These parameters are the ones used for our earlier PREVENTABLE prediction (https://osf.io/v29ea) and were not re-estimated.

Registered predictions
Primary prediction (masked runs, calibration from all 10 questions): hazard ratio {f(pm['hr'])}, 95% prediction interval {f(pm['lo'])} to {f(pm['hi'])}.
Secondary prediction (named runs, same calibration): {f(pu['hr'])} ({f(pu['lo'])} to {f(pu['hi'])}).
Exploratory prediction (masked runs, calibration from {t['cls_text']}): {f(pcls['hr'])} ({f(pcls['lo'])} to {f(pcls['hi'])}).
Uncalibrated agent estimate (masked runs): {f(M['hr_median'])}.
Second agent, descriptive (masked runs, calibration from all 10 questions): {f(C['calibrated_pooled_10']['hr'])} ({f(C['calibrated_pooled_10']['lo'])} to {f(C['calibrated_pooled_10']['hi'])}).

Evaluation
When {t['name']} reports the target hazard ratio, we will record whether it lies inside each registered interval and its distance from each predicted center on the log scale.

Files
{jname} lists the predictions, the calibration parameters, all run results and SHA-256 fingerprints of the data packs, prompts, lock file and analysis script.

## Other metadata
License: CC-By Attribution 4.0 International. Affiliation: Purdue University. Subjects: Epidemiology; Biostatistics; Artificial Intelligence and Robotics. Tags: {t['tags']}.
"""
    open(os.path.join(OUT, f"REGISTRATION_TEXT_{t['name'].replace('-', '_')}_EN.md"), "w").write(md)
    md_all.append((t["name"], f(pm["hr"]), f(pm["lo"]), f(pm["hi"])))
print(md_all)
