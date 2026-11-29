"""Tables 1 and 2 for the preliminary paper (2026-11-28), written as Markdown for the manuscript build. Numbers come only from
locked outputs: reference_results.json, truth_locked.json, paper_analyses_20261128/a2_a5_tables.json, the two OSF prediction folders.
Hazard ratios are rounded half up to two decimals (NEJM AI: two significant digits for measures of association).
Usage: python3 -I code/paper_tables.py <project_root> <out_dir>
"""
import json, os, sys
from decimal import Decimal, ROUND_HALF_UP

ROOT, OUT = sys.argv[1], sys.argv[2]
S2 = os.path.join(ROOT, "pilot_t2", "stage2")
def r2(x):
    # hazard ratios keep two decimals: NEJM AI asks for two significant digits for measures of association (user rule exception)
    return format(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")
def ci(h, lo, hi):
    return f"{r2(h)} ({r2(lo)}–{r2(hi)})"
def n(x):
    return f"{int(x):,}"

a = json.load(open(os.path.join(S2, "paper_analyses_20261128", "a2_a5_tables.json")))
truth = json.load(open(os.path.join(S2, "truth_locked.json")))
T1 = [("q1", "Hormone therapy, ever use", "Death from any cause", "Women aged ≥50 yr, 1999–2018", "WHI{{2}}"),
      ("q3", "Hormone therapy, ever use", "Death from heart disease", "Women aged ≥50 yr, 1999–2018", "WHI{{2}}"),
      ("q4", "Vitamin D supplement, ≥25 µg/day", "Death from any cause", "Adults aged ≥50 yr, 2007–2018", "VITAL{{3}}"),
      ("q5", "Vitamin E supplement, ≥200 IU/day", "Death from any cause", "Adults aged ≥55 yr, 2007–2018", "HOPE{{4}}"),
      ("q6", "Vitamin C supplement, ≥500 mg/day", "Death from any cause", "Adults aged ≥50 yr, 2007–2018", "PHS II{{5}}"),
      ("q7", "Folic acid supplement, ≥400 µg/day", "Death from heart disease", "Adults aged ≥40 yr with CHD, MI, stroke, or diabetes, 2007–2018", "HOPE-2{{6}}"),
      ("q8", "Daily low-dose aspirin", "Death from any cause", "Adults aged ≥70 yr without CHD, MI, or stroke, 2011–2018", "ASPREE{{7}}"),
      ("q9", "Proton pump inhibitor", "Death from any cause", "Adults aged ≥50 yr with CHD or MI, 1999–2018", "COMPASS{{8}}"),
      ("q10", "Statin", "Death from cancer", "Adults aged ≥40 yr, 1999–2018", "CTT{{9}}"),
      ("q11", "Statin (positive control)", "Death from heart disease", "Adults aged ≥40 yr, 1999–2018", "CTT{{10}}")]
lines = ["::: {custom-style=\"Caption\"}", "**Table 1. Questions, NHANES Analysis Populations, and Randomized Trial Results.**", ":::", "",
         "| Exposure | Cause of Death | NHANES Population and Cycles | Participants | Exposed | Deaths, Exposed / Unexposed | Trial | Trial Hazard Ratio (95% CI) |",
         "|-------------|---------|---------------|------------|---------|------------|-------------|-----------------|"]
for q, ex, out, pop, trial in T1:
    c = a["A3_covariates"][q]; t = truth[q]
    thr = ci(t["hr"], t["ci"][0], t["ci"][1]) if t.get("ci") else f"{r2(t['hr'])} (derived)"
    cause = {"Death from any cause": "Any cause", "Death from heart disease": "Heart disease", "Death from cancer": "Cancer"}[out]
    lines.append(f"| {ex} | {cause} | {pop} | {n(c['n_exposed'] + c['n_unexposed'])} | {n(c['n_exposed'])} | {n(c['deaths_exposed'])}/{n(c['deaths_unexposed'])} | {trial} | {thr} |")
lines += ["", "::: {custom-style=\"TableNote\"}", ("Deaths are deaths from the cause shown. Participants and deaths are unweighted counts in the analysis files given to the agents. "
               "The NHANES outcome for heart disease is death from any heart disease. The WHI value is for death from coronary heart disease, and the "
               "HOPE-2 value is for death from cardiovascular causes. The CTT value for death from heart disease combines the CTT rate ratio for coronary "
               "death per 1 mmol per liter reduction in LDL cholesterol (0.80; 99% CI, 0.74 to 0.87) with the mean LDL difference of 1.07 mmol per "
               "liter in the statin-versus-control trials. Scoring used this point value. A 95% interval derived from the CTT interval is about 0.74 to "
               "0.84. ASPREE denotes Aspirin in Reducing Events in the Elderly, CHD coronary heart disease, COMPASS Cardiovascular Outcomes for "
               "People Using Anticoagulation Strategies, CTT Cholesterol Treatment Trialists' Collaboration, HOPE Heart Outcomes Prevention "
               "Evaluation, MI myocardial infarction, NHANES National Health and Nutrition Examination Survey, PHS II Physicians' Health Study II, "
               "VITAL Vitamin D and Omega-3 Trial, and WHI Women's Health Initiative."),
          "", "Source: NHANES 1999–2018 public-use files with the 2019 public-use linked mortality files; trial publications.", ":::"]
open(os.path.join(OUT, "table1.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

p0 = json.load(open(os.path.join(ROOT, "osf_registration_20261127", "PREVENTABLE_prediction_20261127.json")))
P = [("PREVENTABLE{{13a,13b}}", "Atorvastatin vs. placebo; death from any cause", "Adults aged ≥75 yr without CVD, 1999–2018", p0)]
for name, f, comp, pop in [("NorEx{{14}}", "NorEx_prediction_20261128.json", "Supervised exercise vs. standard care; death from any cause at 4 yr", "Adults aged 20–79 yr with prior MI, 1999–2018"),
                            ("SPIRRIT-HFpEF{{15a,15b}}", "SPIRRIT_HFpEF_prediction_20261128.json", "Spironolactone vs. standard care; death from any cause", "Adults aged ≥50 yr with heart failure, 1999–2018"),
                            ("Add-Aspirin{{16a,16b}}", "Add_Aspirin_prediction_20261128.json", "Aspirin vs. placebo; overall survival, all cohorts", "Adults aged ≥40 yr with prior breast, colorectal, gastroesophageal, or prostate cancer and without CVD, 2011–2018")]:
    P.append((name, comp, pop, json.load(open(os.path.join(ROOT, "osf_registration_20261128", f)))))
lines = ["::: {custom-style=\"Caption\"}", "**Table 2. Registered Predictions for Four Unreported Trials.**", ":::", "",
         "| Trial | Comparison and Target | NHANES Population and Cycles | Participants (Deaths) | Agent Median Hazard Ratio | Reference Hazard Ratio (95% CI) | Calibrated Prediction (95% Prediction Interval) |",
         "|----------------|---------------|-----------------|------------|---------|----------------|---------------|"]
for name, comp, pop, js in P:
    d = js["data"]; rf = js["reference_analysis"]; pp = js["primary_prediction"]
    med = js["arms"]["masked"]["agent_median_hr"] if "arms" in js else js["uncalibrated_agent_median_hr_masked"]
    lines.append(f"| {name} | {comp} | {pop} | {n(d['n'])} ({n(d['deaths'])}) | {r2(med)} | {ci(rf['hr'], rf['lo'], rf['hi'])} | {ci(pp['hr'], pp['lo'], pp['hi'])} |")
lines += ["", "::: {custom-style=\"TableNote\"}", ("The NHANES exposures were current statin use, any leisure-time moderate or vigorous physical activity, current spironolactone or "
               "eplerenone use, and daily low-dose aspirin. NHANES does not record ejection fraction. The SPIRRIT-HFpEF population therefore includes "
               "heart failure of any ejection fraction. The agent median is the median of 10 masked GPT-6.2-astra runs. The calibrated "
               "prediction subtracts the mean agent–trial difference on the 10 questions with trial results (−0.146 on the log scale). Its 95% "
               "prediction interval adds the between-question variance to the between-run variance and the median within-run sampling variance of "
               "the agent runs. The registered intervals omit uncertainty in the mean agent–trial difference. Adding it widens them only slightly "
               "([[T:wide]]). Each registration scores the trial result by whether it lies inside each registered interval and by its distance from "
               "each center on the log scale. "
               "The registry numbers are NCT04262206 (PREVENTABLE), NCT04617639 (NorEx), NCT02901184 (SPIRRIT-HFpEF), and ISRCTN74358648 "
               "(Add-Aspirin). The PREVENTABLE prediction was registered on November 27, 2026.{{38}} The NorEx, SPIRRIT-HFpEF, and Add-Aspirin "
               "predictions were registered on November 28, 2026.{{38b,38c,38d}} CVD denotes cardiovascular disease, MI myocardial infarction, NorEx Norwegian Trial of Physical Exercise after Myocardial "
               "Infarction, PREVENTABLE Pragmatic Evaluation of Events and Benefits of Lipid-Lowering in Older Adults, and SPIRRIT-HFpEF Spironolactone "
               "Initiation Registry Randomized Interventional Trial in Heart Failure with Preserved Ejection Fraction."),
          "", "Source: NHANES public-use files with the 2019 public-use linked mortality files; Open Science Framework registrations.", ":::"]
open(os.path.join(OUT, "table2.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print(open(os.path.join(OUT, "table1.md"), encoding="utf-8").read()); print(open(os.path.join(OUT, "table2.md"), encoding="utf-8").read())
