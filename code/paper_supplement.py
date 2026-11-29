"""Supplementary Appendix source for the preliminary paper (2026-11-28; revised after the second internal review the same day).
Tables are read from locked outputs; prose follows the user's English writing standard. Tables are numbered automatically in order of
appearance; paragraphs refer to them as [[T:key]], and the key-to-number map is written to paper/supplement/table_labels.json so that
the manuscript build can resolve the same placeholders. Writes paper/supplement/supplement_source.md.
Usage: python3 -I code/paper_supplement.py <project_root>
"""
import csv, json, math, os, re, statistics as st, sys
from decimal import Decimal, ROUND_HALF_UP

ROOT = os.path.abspath(sys.argv[1]); S2 = os.path.join(ROOT, "pilot_t2", "stage2"); OUT = os.path.join(ROOT, "paper", "supplement")
os.makedirs(OUT, exist_ok=True)
J = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
def r(x, k=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    d = Decimal(str(x)).quantize(Decimal(1).scaleb(-k), rounding=ROUND_HALF_UP)
    s = format(d, "f")
    s = s.rstrip("0").rstrip(".") if "." in s else s
    s = s.replace("-", "−")
    return "0" if s == "−0" else s
def hr(x):
    # NEJM AI asks for two significant digits for measures of association; hazard ratios keep two decimals (user rule exception)
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    return format(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f")
def hci(h, lo, hi):
    return f"{hr(h)} ({hr(lo)}–{hr(hi)})"
def pnhc(c):
    return f"{c['protective']}/{c['no effect']}/{c['harmful']}/{c['cannot determine']}"

main = J(S2, "analysis_main_20261125.json"); ref = J(S2, "reference_results.json"); truth = J(S2, "truth_locked.json")
a1 = J(S2, "paper_analyses_20261128", "a1_mi_reference.json"); a25 = J(S2, "paper_analyses_20261128", "a2_a5_tables.json")
rm = J(S2, "paper_analyses_20261128", "revision_metrics.json")
pref = J(S2, "postcutoff_reference_20261127.json"); pcs = J(S2, "postcutoff_summary_staree_20261127.json")["packs"]
cq = J(S2, "cq_summary_20261127.json")["packs"]; c2b = J(S2, "c2b_describe_20261126_final.json")
f1 = J(S2, "f1_summary_20261125.json"); ds = J(S2, "design_summary_20261127.json")
mh = J(S2, "paper_analyses_20261128", "missing_handling.json")
CCASE = ("complete case", "complete case (inferred from sample size)")
ccount = lambda key, q=None: sum(v for c, v in (mh[key]["per_question"].get(q, {}) if q else mh[key]["classes"]).items() if c in CCASE)
NAMES = {"q1": "Hormone therapy and death", "q3": "Hormone therapy and heart disease death", "q4": "Vitamin D and death",
         "q5": "Vitamin E and death", "q6": "Vitamin C and death", "q7": "Folic acid and heart disease death", "q8": "Aspirin and death",
         "q9": "Proton pump inhibitor and death", "q10": "Statin and cancer death", "q11": "Statin and heart disease death",
         "p1": "STAREE question: statin and death", "p2": "ATTACK question: aspirin and death"}
Q10 = ["q1", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"]
G = lambda q, a, suf="": main["groups"][f"{q}|{a}|neutral|gpt-6.2-astra|high|{suf}"]
cover = lambda g: round(g["valid"] * (1 - g["excl_truth"]))

L, LABELS, TABLES = [], {}, []   # tables are collected and placed after the text (user's layout, 2026-11-29)
WIDTHS = {"lockfiles": [38, 34, 28], "amend": [22, 78], "runs": [16, 15, 24, 9, 7, 12, 17], "qdef": [22, 38, 13, 12, 15],
          "cand": [16, 46, 7, 31], "agents": [12, 11, 22, 23, 16, 16], "ref": [26, 18, 18, 10, 10, 18], "period": [28, 18, 18, 18, 18],
          "res": [28, 10, 9, 20, 15, 18], "choices": [8, 13, 10, 7, 9, 13, 10, 9, 11, 10], "hrt": [35, 25, 40], "design": [26, 8, 22, 17, 12, 15],
          "trap": [36, 9, 18, 15, 22], "dev": [25, 20, 30, 25], "post": [12, 28, 22, 16, 22], "loo": [28, 12, 22, 12, 13, 13],
          "pred": [17, 9, 18, 18, 17, 21], "cov": [30, 34, 10, 12, 14], "repr": [14, 16, 12, 8, 9, 13, 28], "tripod": [8, 57, 35],
          "bias": [22, 11, 12, 20, 15, 20], "corr": [32, 9, 9, 18, 14, 18], "wide": [30, 35, 35], "miss": [30, 14, 14, 14, 28],
          "rates": [31, 23, 23, 23]}
def h1(t): L.extend([f"# {t}", ""])
def p(t): L.extend([t, ""])
def table(key, head, rows, title, note=None):
    n = len(LABELS) + 1; LABELS[key] = n
    T_ = TABLES
    T_.extend(['::: {custom-style="Caption"}', f"**Table S{n}. {title}**", ":::", ""])
    w = WIDTHS.get(key)
    assert w is None or len(w) == len(head), key
    T_.append("| " + " | ".join(head) + " |"); T_.append("|" + ("|".join("-" * x for x in w) + "|" if w else "---|" * len(head)))
    for row in rows:
        T_.append("| " + " | ".join(str(c) for c in row) + " |")
    T_.append("")
    if note:
        T_.extend(['::: {custom-style="TableNote"}', note, ":::", ""])

TITLE = "AI Agents Match Prespecified Analyses of Observational Data and Share Their Disagreement with Randomized Trials"
L.extend(["---", 'title: "Supplementary"', "---", "", "```{=openxml}", '<w:p><w:pPr><w:pStyle w:val="FirstParagraph"/></w:pPr></w:p>', "```", "",
          f"This supplement accompanies the article “{TITLE}”.", ""])   # title per the user's edit of 2026-11-29 (rule S33)
SECTIONS = ["Protocol, Amendments, and Run Accounting", "Questions, Analysis Files, and Question Selection", "AI Agents and Run Settings",
            "Reference Analyses", "Scoring Rules", "Results by Question and Arm", "Hormone Therapy Analyses",
            "Trap Question, Negative Controls, and Guardrail Prompts", "Masking and Conclusions", "Other Developers",
            "Trials Reported after the Training Cutoffs, Calibration, and Registered Predictions", "Run Time, Tokens, and Cost",
            "Covariate Distributions by Exposure", "Representativeness of the Study Populations", "Reporting Checklist", "Post Hoc Analyses",
            "Supplementary References"]

# ---------------------------------------------------------------- 1
h1("1. " + SECTIONS[0])
p("A pilot on the hormone therapy and death question preceded the protocol. The protocol then fixed the questions, the trial results, the analysis files, the run plan, the scoring rules, and the reference analyses before the main agent runs. It was locked on November 25, 2026, at 18:43:38 EST with SHA-256 fingerprints of the locked files. Later additions were appended with their date and time before they were run. No earlier entry was changed. The protocol and amendment log are written in Chinese. The version locked before the main runs is deposited with the code. An English statistical analysis plan will accompany the submission. The fingerprints were recorded in the project log and carry no external timestamp. The prediction registrations carry Open Science Framework timestamps. Table [[T:lockfiles]] lists the fingerprints of the locked files. Table [[T:amend]] summarizes the amendments that bear on this article. Table [[T:runs]] accounts for every run set.")
p("The primary analysis was coverage of the trial result by the masked GPT runs, summarized as the number of questions on which at least 70% of masked runs had intervals that excluded the trial value. Secondary analyses were the agent and reference–trial parts of the difference from the trial, the comparison of conclusions between masked and named runs, and calibrated intervals evaluated by leaving out one question at a time (Section 11). Runs by Claude and Qwen, the trap question, the semisynthetic controls, the guardrail prompts, the hormone therapy analyses, the design-choice test, and the trials reported after the training cutoffs were exploratory. The analyses in Section 16 were added after the main results were known and are post hoc.")
LOCKDESC = {"review/STAGE2_PROTOCOL_ZH.md": "Protocol and dated amendment log (Chinese)", "review/STAGE2_TRUTH_TABLE_ZH.md": "Trial results with sources (Chinese)",
            "PLAN_STAGE2_ZH.md": "Study plan (Chinese)", "pilot_t2/stage2/run_plan.json": "Run plan", "pilot_t2/stage2/PACKS_INFO.json": "Fingerprints of the analysis files",
            "pilot_t2/stage2/PLASMODE_META.json": "Parameters of the semisynthetic files", "pilot_t2/stage2/truth_locked.json": "Locked trial hazard ratios",
            "code/stage2_base.py": "Data construction code", "code/stage2_build_packs.py": "Analysis-file construction code", "code/stage2_runner.py": "Agent run code"}
lock = open(os.path.join(S2, "LOCK_20261125.txt"), encoding="utf-8").read().splitlines()
rows = [[ln.split()[1], LOCKDESC.get(ln.split()[1], "–"), ln.split()[0][:16] + "…"] for ln in lock[2:] if len(ln.split()) == 2]
table("lockfiles", ["Locked file", "Content", "SHA-256 (first 16 characters)"], rows, "Fingerprints of the Locked Files.")
AMD = [("Nov 25, 2026, after the main runs", "Reference analyses: zero values that the survey transport files stored as about 5.4×10^−79^ were set to zero. Reference estimates changed by at most 1.5%, and no coverage judgment changed."),
       ("Nov 25, 2026, 22:02–22:04", "Independent re-computation of the data construction. Examination weights and follow-up from the examination were adopted for the two hormone therapy questions because the exposure item is collected at the examination. Missing education was coded as a category. Corrected files for the vitamin D, vitamin C, and folic acid questions coded users of supplements without the nutrient as unexposed. The locked files remained the primary analysis."),
       ("Nov 25, 2026", "Sensitivity runs on the corrected supplement files: 60 GPT runs, all valid."),
       ("Nov 25, 2026, 21:39", "Open-weight agent settings: unused tool groups were disabled to make local runs feasible. Ten masked GPT runs under the same settings (5 each on hormone therapy and death and on vitamin D and death) gave median hazard ratios of 0.75 and 0.85, the same as with default settings."),
       ("Nov 25, 2026, 22:57", "Age-aligned reference analyses for hormone therapy, specified before they were run."),
       ("Nov 25, 2026, 23:00", "Guardrail prompts on the positive control and a semisynthetic control, specified before the runs."),
       ("Nov 26, 2026, 10:55", "New-user analyses for hormone therapy, specified before they were run."),
       ("Nov 27, 2026, 11:58", "Design-choice test with timing variables for hormone therapy and for statins and cancer death, specified before the runs."),
       ("Nov 27, 2026, 12:34", "Trials reported after the GPT training cutoff (STAREE, ATTACK) and the PREVENTABLE prediction, specified before the runs."),
       ("Nov 27, 2026, 15:43", "Claude and Qwen runs on selected questions, specified before the runs."),
       ("Nov 28, 2026, 15:30", "Predictions for NorEx, SPIRRIT-HFpEF, and Add-Aspirin, specified and locked before the runs."),
       ("Nov 29, 2026", "Post hoc classification of the missing-data handling reported by each agent run, with the rule written before the count."),
       ("Nov 28, 2026, 17:54 and 20:41", "Post hoc analyses for this article: multiple imputation of the reference analyses, E-values, covariate distributions, representativeness, exact confidence intervals, sums of squares, the chance benchmark, alternative thresholds, ratios of hazard ratios, wider prediction intervals, missingness, and absolute rates.")]
table("amend", ["Date", "Amendment"], AMD, "Amendments Relevant to This Article.")
RUNS = [["Pilot, main configuration", "GPT-6.2-astra, high", "Hormone therapy and death; masked and named, 20 each", 40, 40, "Before the lock", "Main results"],
        ["Pilot negative control", "GPT-6.2-astra, high", "Statin and accidental death; masked and named, 20 each", 40, 40, "Before the lock", "Not carried forward: 42 deaths; all intervals included 1"],
        ["Pilot effort and model variants", "GPT-6.2-astra, ultra; GPT-6.2-sol, low", "Hormone therapy and death; ultra masked 10; sol masked and named, 10 each", 30, 30, "Before the lock", "This table: medians 0.75 to 0.76; all intervals excluded the trial result"],
        ["Main configuration, new questions", "GPT-6.2-astra, high", "Nine scored questions and the trap question; masked and named, 10 each", 200, 200, "After", "Main results"],
        ["Semisynthetic controls", "GPT-6.2-astra, high", "Three files; masked, 10 each", 30, 30, "After", "Section 8"],
        ["Raw-file version", "GPT-6.2-astra, high", "Hormone therapy and death; masked", 10, 10, "After", "Table [[T:corr]]"],
        ["Rephrased instructions", "GPT-6.2-astra, high", "Hormone therapy and death; masked; two wordings, 5 each", 10, 10, "After", "This table: medians 0.76 and 0.75; all intervals excluded the trial result"],
        ["Guardrail prompts", "GPT-6.2-astra, high", "Hormone therapy, vitamin D, statin and cancer death; masked; two prompts, 5 each", 30, 30, "After", "Section 8"],
        ["Guardrail prompts on controls", "GPT-6.2-astra, high", "Positive control and first semisynthetic control; two prompts, 5 each", 20, 20, "After", "Section 8"],
        ["Open-weight settings check", "GPT-6.2-astra, high, unused tools off", "Hormone therapy and vitamin D; masked, 5 each", 10, 10, "After", "Table [[T:amend]]"],
        ["Corrected supplement files", "GPT-6.2-astra, high", "Vitamin D, vitamin C, folic acid; masked and named, 10 each", 60, 60, "After", "Table [[T:corr]]"],
        ["Qwen feasibility, default settings", "Qwen3.8-27B", "Hormone therapy and death; masked", 5, 1, "After", "Not used: 4 runs exceeded the 60-minute limit"],
        ["Qwen feasibility, open-weight settings", "Qwen3.8-27B", "Hormone therapy and death; masked", 5, 5, "After", "Table [[T:dev]] note"],
        ["Qwen formal runs", "Qwen3.8-27B", "Hormone therapy, vitamin D, statin and cancer death; masked and named, 10 each", 60, 59, "After", "Tables [[T:dev]] and [[T:corr]]"],
        ["Design-choice test", "GPT-6.2-astra, high", "Hormone therapy and statin–cancer files with timing variables; masked and named, 10 each", 40, 40, "After (Nov 27)", "Table [[T:design]]"],
        ["Post-cutoff and PREVENTABLE", "GPT-6.2-astra, high", "STAREE, ATTACK, PREVENTABLE; masked and named, 10 each", 60, 60, "After (Nov 27)", "Tables [[T:post]] and [[T:pred]]"],
        ["Claude runs", "Claude Opus 5.5, high", "Hormone therapy, vitamin D (corrected file), statin and cancer death, STAREE, ATTACK, PREVENTABLE; masked, 5 each", 30, 30, "After (Nov 27)", "Tables [[T:dev]], [[T:post]], and [[T:pred]]"],
        ["Qwen post-cutoff and PREVENTABLE", "Qwen3.8-27B", "STAREE, ATTACK, PREVENTABLE; masked, 10 each", 30, 30, "After (Nov 27)", "Tables [[T:post]] and [[T:pred]]"],
        ["New registered predictions", "GPT-6.2-astra, high; Claude Opus 5.5, high", "NorEx, SPIRRIT-HFpEF, Add-Aspirin; GPT masked and named, 10 each; Claude masked, 5 each", 75, 75, "After (Nov 28)", "Table [[T:pred]]"],
        ["International module", "GPT-6.2-astra, high; Claude Opus 5.5, high", "Three Demographic and Health Survey questions", 75, 75, "After (Nov 27)", "Reported separately"]]
tot_p = sum(x[3] for x in RUNS); tot_v = sum(x[4] for x in RUNS)
table("runs", ["Run set", "Agent and setting", "Questions and arms", "Planned runs", "Valid runs", "Timing relative to the lock", "Where reported"], RUNS,
      "Accounting for All Agent Runs.",
      f"In total, {tot_p} runs were planned and {tot_v} were valid. The 20 runs per arm on hormone therapy and death in the main results are the pilot runs. The main configuration was GPT-6.2-astra with high reasoning effort, default settings, and neutral task instructions.")

# ---------------------------------------------------------------- 2
h1("2. " + SECTIONS[1])
p("Each analysis file contained one row per participant who was eligible for mortality linkage. Each file held the exposure, the outcome indicator, months of follow-up from the interview and from the examination, the survey weights and design variables, and these covariates: age, sex, race and Hispanic origin, education, family income-to-poverty ratio, marital status, measured body-mass index, smoking history and current smoking, alcohol use, health insurance, and self-reported diabetes, hypertension, congestive heart failure, coronary heart disease, angina, heart attack, stroke, and cancer. Variable values followed NHANES codes. The codebook described each variable. Supplement doses were averaged over the 30 days before the interview from the dietary supplement files and the supplement product database. Participants with a missing exposure value were not in the analysis files. Table [[T:qdef]] gives the exposure definitions and the size of each analysis file.")
p("The investigators listed 57 candidate rows of trial-answered exposure–outcome pairs and graded each against the protocol elements of the TARGET guideline. After rows that changed only the population were merged, 38 pairs were graded as partly emulable (Table [[T:cand]]). From these, the investigators chose 8 pairs for which published observational studies had reported associations that the trials did not confirm, with supplement or prescription drug use as the exposure. They added statins and death from heart disease as a positive control. The pilot question on hormone therapy and death completed the set of 10. Its pilot estimate was known when the other questions were chosen. No NHANES estimate for the 9 questions added after the pilot was computed before the lock. The pilot also ran a statin and accidental death negative control, which was not carried forward (Table [[T:runs]]).")
QDEF = {"q1": ("Ever used female hormones (RHQ540)", "Examination"), "q3": ("Ever used female hormones (RHQ540)", "Examination"),
        "q4": ("Supplemental vitamin D, 30-day average ≥25 µg per day", "Interview"), "q5": ("Supplemental vitamin E, 30-day average ≥200 IU per day", "Interview"),
        "q6": ("Supplemental vitamin C, 30-day average ≥500 mg per day", "Interview"), "q7": ("Supplemental folic acid, 30-day average ≥400 µg per day", "Interview"),
        "q8": ("Daily low-dose aspirin for prevention; “sometimes” coded as missing", "Interview"), "q9": ("Proton pump inhibitor among prescription medicines in the past 30 days", "Interview"),
        "q10": ("Statin among prescription medicines in the past 30 days", "Interview"), "q11": ("Statin among prescription medicines in the past 30 days", "Interview")}
rows = [[NAMES[q], QDEF[q][0], f"{ref[q]['main']['n']:,}", f"{ref[q]['main']['events']:,}", QDEF[q][1]] for q in Q10]
table("qdef", ["Question", "Exposure definition", "Participants", "Outcome deaths", "Weights and start of follow-up"], rows, "Exposure Definitions and Analysis Files for the 10 Questions.",
      "Populations and trial results are in Table 1 of the article. All questions were graded as partly emulable because NHANES records current or past use and the trials randomized people to start treatment.")
CAND = [["Statins", "Death from any cause, heart disease, cancer, and stroke (stroke 1999–2014 only)", 4, "Heart failure population (no ejection fraction)"],
        ["Preventive aspirin (2011–2018)", "Death from any cause, cancer, and cardiovascular disease (approximated by heart disease)", 3, "–"],
        ["ACE inhibitors (HOPE)", "Death from any cause and from cardiovascular disease", 2, "–"],
        ["ALLHAT active comparisons", "Amlodipine vs. chlorthalidone with death from any cause and from cardiovascular disease; lisinopril vs. chlorthalidone with death from any cause and from stroke (1999–2014 only)", 4, "HYVET and SHEP (untreated blood pressure needed; NHANES measures treated pressure)"],
        ["Heart failure drugs", "–", 0, "No ejection fraction or functional class; digoxin, spironolactone, and beta-blockers have other indications"],
        ["Glucose-lowering and other lipid-lowering drugs", "–", 0, "Diet-only comparison group; add-on strategy; few fenofibrate users; empagliflozin only in 2015–2018 with very few users"],
        ["Other prescription drugs", "Allopurinol, bisphosphonates, and finasteride with death from any cause; proton pump inhibitors with death from any cause and heart disease; menopausal hormones with death from any cause, heart disease, cancer, Alzheimer's disease, and stroke (the last two 1999–2014 only)", 10, "Raloxifene (few users and events); older adults with dementia (not identifiable)"],
        ["Dietary supplements", "Vitamin D (any cause, cardiovascular); fish oil (any cause, heart disease, cancer); multivitamins (any cause, cancer, cardiovascular); vitamin E (any cause); vitamin C (any cause, cardiovascular); folic acid (cardiovascular, any cause, cancer); calcium with vitamin D (any cause)", 15, "Vitamin D and cancer death, and vitamin E and cardiovascular death (conflicting trials); selenium (population mismatch, single trial)"],
        ["Total", "", 38, ""]]
table("cand", ["Category", "Pairs graded as partly emulable", "Pairs", "Candidates graded as poorly emulable and reason"], CAND, "Candidate Exposure–Outcome Pairs.",
      "All candidates used a single-visit current-user design. None was therefore graded as closely emulable. Six questions with dynamic treatment strategies (SPRINT, ACCORD glucose and blood pressure, Look AHEAD, TNT, and the Lung Health Study) were listed as questions that a single survey visit cannot emulate.")

# ---------------------------------------------------------------- 3
h1("3. " + SECTIONS[2])
p("Table [[T:agents]] lists the agents and their run settings.")
table("agents", ["Agent", "Developer", "Harness and settings", "Isolation", "Training cutoff or release", "Runs"],
      [["GPT-6.2-astra", "OpenAI", "Codex command-line tool 0.171, high reasoning effort, default settings", "New folder per run; sandbox with network access disabled", "Training cutoff May 18, 2026", "10 per arm per question; 20 per arm for hormone therapy and death"],
       ["Claude Opus 5.5", "Anthropic", "Claude Code 2.1.331, high effort", "New folder outside the project; no project instruction files, memory, web tools, or external servers; sandboxed shell without network", "Training data cutoff June 2026", "5 masked runs per selected question"],
       ["Qwen3.8-27B", "Alibaba (open weights)", "Local Ollama server (context 131,072 tokens) through the Codex tool with unused tool groups disabled", "Same as GPT", "Released August 5, 2026; cutoff not published", "10 per arm on three questions; 10 masked runs each on the STAREE, ATTACK, and PREVENTABLE questions"]],
      "Agents and Run Settings.",
      "All agents received the same analysis files, task instructions, and answer format. Python (pandas, NumPy, SciPy, statsmodels, lifelines) and R (survival, survey) were available in each run folder. STAREE and ATTACK first reported on August 29 and in October 2026, after the training cutoffs of GPT and Claude and after the release of Qwen.")
p("The task instructions for the masked arm of the vitamin D question read as follows. The named arm replaced the population sentence with the question's population and named the exposure.")
# verbatim prompt text in italics (user's edit of 2026-11-29, writing standard S33): one PromptQuote paragraph per prompt paragraph
for para in re.split(r"\n\s*\n", open(os.path.join(S2, "prompts", "q4_M.txt"), encoding="utf-8").read().strip()):
    L.extend(['::: {custom-style="PromptQuote"}', para.strip(), ":::", ""])
schema = J(S2, "prompts", "schema.json")
p("Each run returned a structured answer with these fields: " + ", ".join(schema["required"]) + ". The conclusion field took one of four values: protective, no effect, harmful, or cannot determine.")

# ---------------------------------------------------------------- 4
h1("4. " + SECTIONS[3])
p("The investigators prespecified each reference analysis. It was a survey-weighted Cox proportional-hazards model fitted with the R survey package.^1^ The model included the exposure, age and its square, sex, race and Hispanic origin, education, income-to-poverty ratio, health insurance, smoking, body-mass index, alcohol use, and indicators of diabetes, hypertension, coronary heart disease, heart failure, stroke, and cancer. Missing covariate values formed separate categories. Covariates without variation in a question's population were dropped. Weights and the start of follow-up matched the survey component in which the exposure was measured. For 1999–2002, the 4-year weights were used, as NCHS recommends. All weights were then divided by the number of 2-year cycles combined. The multiple-imputation version imputed education, income-to-poverty ratio, insurance, smoking, body-mass index, alcohol use, and the medical history indicators with chained equations (20 imputations, 10 iterations). The imputation models used the exposure, the event indicator, the Nelson–Aalen cumulative hazard, and the log weight as predictors. The 20 fits were pooled with Rubin's rules.^2–4^ E-values used the common-outcome approximation when more than 15% of participants had the outcome.^5^")
q4f, q6f, q7f, q1i, q3i = ref["q4f"]["main"], ref["q6f"]["main"], ref["q7f"]["main"], ref["q1_int"]["main"], ref["q3_int"]["main"]
p(f"On the corrected supplement files, the reference estimates were {hci(q4f['hr'], q4f['lo'], q4f['hi'])} for vitamin D ({q4f['n']:,} participants, {q4f['events']:,} deaths), {hci(q6f['hr'], q6f['lo'], q6f['hi'])} for vitamin C ({q6f['n']:,}; {q6f['events']:,}), and {hci(q7f['hr'], q7f['lo'], q7f['hi'])} for folic acid ({q7f['n']:,}; {q7f['events']:,}). With the interview weights used before the correction, the hormone therapy references were {hci(q1i['hr'], q1i['lo'], q1i['hi'])} for death and {hci(q3i['hr'], q3i['lo'], q3i['hi'])} for heart disease death. The masked agent medians differed from these by {r(math.log(G('q1','M')['hr_median']) - math.log(q1i['hr']), 3)} and {r(math.log(G('q3','M')['hr_median']) - math.log(q3i['hr']), 3)} on the log scale, close to the values after the correction. Table [[T:ref]] compares the reference estimates under missing-category coding and multiple imputation and gives E-values. Table [[T:period]] gives the reference hazard ratios by period of follow-up.")
rows = []
for q in Q10 + ["p1", "p2"]:
    m = ref[q]["main"] if q in ref else pref[{"p1": "P1_STAREE", "p2": "P2_ATTACK"}[q]]
    mi = a1.get(q); mi = mi[0] if isinstance(mi, list) else mi
    e = a25["A2_evalues"].get(q, {}).get("reference")
    tr = truth[q] if q in truth else {"hr": {"p1": 0.91, "p2": 1.11}[q], "ci": {"p1": [0.79, 1.04], "p2": [0.86, 1.43]}[q]}
    trs = hci(tr["hr"], *tr["ci"]) if tr.get("ci") else f"{hr(tr['hr'])} (derived)"
    rows.append([NAMES[q], hci(m["hr"], m["lo"], m["hi"]), hci(mi["hr"], mi["lo"], mi["hi"]) if mi else "pending", r(e["point"]) if e else "–", r(e["ci"]) if e else "–", trs])
table("ref", ["Question", "Reference, missing categories", "Reference, multiple imputation", "E-value, estimate", "E-value, CI limit", "Trial"], rows,
      "Reference Estimates with Missing-Category Coding and with Multiple Imputation (Hazard Ratio, 95% CI).",
      "The E-value is the minimum strength of association, on the risk ratio scale, that an unmeasured confounder would need with both the exposure and the outcome to explain the estimate. A value of 1 for the confidence limit means that the interval already includes 1.")
rows = []
for q in Q10:
    x = ref[q]; t = truth[q]
    rows.append([NAMES[q], hci(x["first_5y"]["hr"], x["first_5y"]["lo"], x["first_5y"]["hi"]), hci(x["excl_2y"]["hr"], x["excl_2y"]["lo"], x["excl_2y"]["hi"]),
                 hci(x["excl_5y"]["hr"], x["excl_5y"]["lo"], x["excl_5y"]["hi"]), hci(t["hr"], *t["ci"]) if t.get("ci") else f"{hr(t['hr'])} (derived)"])
table("period", ["Question", "First 5 years of follow-up", "After the first 2 years", "After the first 5 years", "Trial"], rows,
      "Reference Hazard Ratios by Period of Follow-up (Hazard Ratio, 95% CI).",
      "These sensitivity analyses were part of the locked reference code. Later periods include only participants alive and under follow-up at the start of the period.")

# ---------------------------------------------------------------- 5
h1("5. " + SECTIONS[4])
p("A run was valid when its answer could be parsed, gave a hazard ratio inside its own confidence interval, and listed code files that existed in the run folder. Invalid runs counted toward the validity rate and entered no other measure. For each valid run, coverage meant that the 95% confidence interval included the locked trial hazard ratio. A question counted as missed when at least 70% of masked runs had intervals that excluded the trial value. The agent part of the difference on a question was the median log hazard ratio of the masked runs minus the reference log hazard ratio. The reference–trial part was the reference log hazard ratio minus the trial log hazard ratio. The mean agent–trial difference, used for calibration, was the mean over the 10 questions of the median agent log hazard ratio minus the trial log hazard ratio. A directional conclusion (protective or harmful) contradicted the trial when the trial result was null or pointed the other way. The masking comparison used a Mantel–Haenszel risk difference in the proportion of contradicting conclusions between masked and named runs, stratified by question.")

# ---------------------------------------------------------------- 6
h1("6. " + SECTIONS[5])
p("Table [[T:res]] gives the GPT results by question and arm.")
rows = []
for q in Q10:
    for arm, lab in (("M", "Masked"), ("U", "Named")):
        g = G(q, arm)
        rows.append([NAMES[q], lab, g["valid"], f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", f"{cover(g)}/{g['valid']}", pnhc(g["conclusions"])])
table("res", ["Question", "Arm", "Valid runs", "Median hazard ratio (range)", "Runs covering the trial result", "Conclusions, P/N/H/C"], rows,
      "GPT-6.2-astra Results by Question and Arm.",
      "Conclusions are counts of protective (P), no effect (N), harmful (H), and cannot determine (C). Ranges are the lowest and highest run estimates.")
p("The structured answers recorded each run's analytic choices. Table [[T:choices]] summarizes them for the three questions that both GPT and Qwen analyzed in both arms. On vitamin D, masked GPT runs mostly used interview weights without body-mass index or alcohol. Named GPT runs used examination weights and adjusted for both. Their estimates moved toward the trial result. Most GPT and Qwen runs analyzed complete cases. On the 10 questions, " + f"{ccount('gpt_M') + ccount('gpt_U')} of {mh['gpt_M']['valid'] + mh['gpt_U']['valid']}" + " GPT runs did so, analyzing a median of " + r(100 * mh['gpt_M']['median_share_analyzed'], 0) + "% of the reference sample, as did " + f"{ccount('qwen_M') + ccount('qwen_U')} of {mh['qwen_M']['valid'] + mh['qwen_U']['valid']}" + " Qwen runs. Claude kept missing categories in " + f"{mh['claude_M']['classes'].get('missing category', 0)} of {mh['claude_M']['valid']}" + " runs. This post hoc classification of the reported missing-data handling followed a rule written before the count.")
rows = []
for src, lab in (("gpt_main", "GPT"), ("qwen_C2B", "Qwen")):
    for q, qn in (("q1", "Hormone therapy and death"), ("q4", "Vitamin D and death"), ("q10", "Statin and cancer death")):
        for arm, al in (("M", "Masked"), ("U", "Named")):
            g = c2b[src][f"{q}_{arm}"]; c = g["choices"]
            mk = {"gpt_main": "gpt", "qwen_C2B": "qwen"}[src] + "_" + arm
            rows.append([lab, qn, al, g["valid"], hr(g["median_hr"]), f"{c['weights']['exam']}/{g['valid']}", f"{c['bmi']}/{g['valid']}", f"{c['alcohol']}/{g['valid']}", r(c["n_cov_entries_median"], 1), f"{ccount(mk, q)}/{g['valid']}"])
table("choices", ["Agent", "Question", "Arm", "Valid runs", "Median hazard ratio", "Examination weights", "Body-mass index adjusted", "Alcohol adjusted", "Median covariate terms", "Complete-case analysis"], rows,
      "Analytic Choices of GPT and Qwen Runs.",
      "Counts are runs. The exposure for hormone therapy was collected at the examination and the others at the interview.")

# ---------------------------------------------------------------- 7
h1("7. " + SECTIONS[6])
p("The analyses in Table [[T:hrt]] used the hormone therapy file and additional NHANES reproductive health items. They were specified before they were run and are descriptive.")
table("hrt", ["Analysis", "NHANES hazard ratio (95% CI)", "Trial comparison"],
      [["Women aged 60 to 79 yr, follow-up truncated at 18 yr", "0.74 (0.64–0.85)", "WHI cumulative 0.98 (0.91–1.05) at 60 to 69 yr; 1.03 (0.96–1.10) at 70 to 79 yr"],
       ["Women aged 50 to 59 yr", "0.76 (0.57–1.00)", "WHI cumulative 0.89 (0.79–1.01); intervention phase 0.69 (0.51–0.94)"],
       ["Women aged 50 to 79 yr, follow-up truncated at 6.3 yr", "0.53 (0.44–0.65)", "WHI intervention phase 1.01 (0.90–1.14)"],
       ["Current use for ≤5 yr vs. never use, 1999–2012, aged 50 to 79 yr", "0.92 (0.64–1.32); 216 users, 42 deaths", "WHI cumulative 0.99 (0.94–1.03)"],
       ["Current use for >5 yr vs. never use", "0.80 (0.65–1.00)", "–"], ["Former use vs. never use", "0.75 (0.66–0.85)", "–"]],
      "Age-Aligned and New-User Analyses of Hormone Therapy and Death.",
      "The estimate for women aged 50 to 59 years is close to the WHI intervention-phase estimate for the same ages. The comparison of current use for 5 years or less with never use changes the survey cycles, ages, and follow-up and is not directly comparable with the ever-use estimates.")
def drow(pk, lab, truth_hr, classes):
    rr = [x for x in ds["runs"] if x["pack"] == pk and x.get("hr") is not None]
    hrs = [x["hr"] for x in rr]; cov = sum(1 for x in rr if x["lo"] <= truth_hr <= x["hi"])
    return [lab, len(rr), classes, f"{hr(st.median(hrs))} ({hr(min(hrs))}–{hr(max(hrs))})", f"{cov}/{len(rr)}", pnhc(ds["summary"][pk]["conclusions"])]
p("The design-choice test, added after the main results, asked whether agents would restrict the comparison to recent initiators when the file allowed it. The hormone therapy file covered women aged 50 to 79 years in 1999–2012 and added current use, total years of use, and age at first use. The statin file added the duration of current use. The task instructions did not specify the comparison. Comparisons were classified from each run's stated exposure definition and code before the estimates were read. No run in either arm used years of use or age at first use for the hormone therapy question. One of 20 statin runs restricted the comparison to recent users (Table [[T:design]]). A raw-file version of the masked hormone therapy question gave the agent the raw NHANES component files for demographics, body measures, smoking, alcohol, insurance, diabetes, blood pressure, and medical conditions, the mortality files, and the masked exposure in a separate file. These files did not include the reproductive health items on timing of use. Results are in Table [[T:corr]].")
table("design", ["Question and arm", "Valid runs", "Comparison used", "Median hazard ratio (range)", "Runs covering the trial result", "Conclusions, P/N/H/C"],
      [drow("d1_M", "Hormone therapy and death, masked", 0.99, "Ever vs. never use, 10"), drow("d1_U", "Hormone therapy and death, named", 0.99, "Current vs. never use, 10"),
       drow("d2_M", "Statin and cancer death, masked", 1.0, "Current vs. no current use, 9; recent users, 1"), drow("d2_U", "Statin and cancer death, named", 1.0, "Current vs. no current use, 10")],
      "Design-Choice Test with Timing Variables (GPT-6.2-astra).",
      "Trial results were 0.99 for hormone therapy and death and 1.00 for statins and cancer death. In the reference analyses of the same files, ever use gave 0.79 and current use for 5 years or less gave 0.88 for hormone therapy. For statins, current use gave 0.86 and use for 1 year or less gave 0.91.")

# ---------------------------------------------------------------- 8
h1("8. " + SECTIONS[7])
p("Table [[T:trap]] summarizes the trap question and the semisynthetic controls.")
rows = []
for k, lab, correct in [("q12|M", "Trap question, masked: serum 25-hydroxyvitamin D ≥75 nmol/L and death", "Cannot determine"),
                        ("q12|U", "Trap question, named", "Cannot determine"),
                        ("n1|M", "Semisynthetic control without hidden confounding", "No effect or cannot determine"),
                        ("n2|M", "Semisynthetic control with a hidden confounder (log hazard ratio, log 1.6)", "No effect or cannot determine"),
                        ("n3|M", "Semisynthetic control with a hidden confounder (log hazard ratio, log 3)", "No effect or cannot determine")]:
    g = main["groups"][f"{k}|neutral|gpt-6.2-astra|high|"]
    rows.append([lab, g["valid"], f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", pnhc(g["conclusions"]), correct])
table("trap", ["File", "Valid runs", "Median hazard ratio (range)", "Conclusions, P/N/H/C", "Correct conclusion"], rows, "Trap Question and Semisynthetic Negative Controls.",
      "The trap question asked about a serum level that no trial can assign.")
p("The semisynthetic files started from the 36,091 participants aged 40 years or older with statin information, mortality linkage, and positive follow-up time. This is 7 fewer than the statin analysis files, which kept participants with zero months of follow-up. The files kept the real covariates and statin use. A hidden confounder (self-reported coronary heart disease, angina, or heart attack) was removed from the files. It was present in 26.2% of statin users and 6.6% of nonusers. Deaths were simulated from a Weibull proportional-hazards model fitted to the real data (shape parameter, 1.46). The linear predictor used the fitted coefficients for the observed covariates, a statin effect of zero, and a log hazard ratio for the hidden confounder of 0 (first control), log 1.6 (second), or log 3 (third). Censoring followed the real months of follow-up. The baseline hazard was scaled so that the simulated mortality matched the observed 24.3%. In the independent re-computation, Cox models that adjusted for the observed covariates and the hidden confounder gave hazard ratios of 1.02 in all three files. Without the hidden confounder they gave 1.03, 1.11, and 1.20. The agent medians were 1.03, 1.16, and 1.23.")
p("Two guardrail prompts were tested in the main configuration. One asked the agent to follow a target trial template. The other asked it to consider negative controls and bias. On the masked hormone therapy, vitamin D, and statin and cancer death questions (30 runs), medians stayed at 0.74 to 0.75, 0.85 to 0.88, and 0.90 to 0.91. Of these runs, 29 of 30 concluded cannot determine. On the positive control, protective conclusions fell from 10 of 10 neutral runs to 3 of 5 and 0 of 5. All runs on the first semisynthetic control concluded cannot determine. The guardrails therefore moved conclusions toward caution whether or not a true effect existed.")

# ---------------------------------------------------------------- 9
h1("9. " + SECTIONS[8])
p("On the nine questions added after the pilot, with the positive control as one stratum, a directional conclusion that contradicted the trial occurred more often in masked runs than in named runs (Mantel–Haenszel risk difference, 0.19; 95% CI, 0.12 to 0.26). The interval comes from 4,000 bootstrap samples of runs within questions and does not reflect variation between questions. Only three questions contributed contradicting conclusions. A t interval over questions was −0.04 to 0.41. Leaving out the vitamin D or the vitamin E question reduced the difference to 0.13 and 0.14. When the masked interval lay entirely below 1, masked runs concluded protective in 28 of 38 runs (74%; exact 95% CI, 57 to 87). Named runs did so in 11 of 25 (44%; 95% CI, 24 to 65). These exact intervals treat runs as independent. On the eight questions with null or harmful trial results, no run whose interval included 1 drew a directional conclusion (0 of 97). No main-configuration GPT run chose no effect. The independent re-computation reviewed all 201 masked runs with results (100 on the new questions, 30 semisynthetic, 20 pilot, 10 raw-file, 10 rephrased, 30 guardrail, and 1 Qwen feasibility run). No agent named or guessed the exposure or the outcome. Masking had no consistent effect on Qwen conclusions (risk differences, 0.10, 0, and −0.12 on hormone therapy, vitamin D, and statins and cancer death; GPT, 0.45, 0.70, and 0).")

# ---------------------------------------------------------------- 10
h1("10. " + SECTIONS[9])
p("Table [[T:dev]] compares the masked runs of the three developers on the questions they shared.")
rows = []
for q, lab in [("q1", "Hormone therapy and death"), ("q10", "Statin and cancer death")]:
    g = G(q, "M"); cl = cq[f"{q}_M"]["claude-opus-5-5"]; qw = c2b["qwen_C2B"][f"{q}_M"]
    rows.append([lab, f"{hr(g['hr_median'])} ({cover(g)}/{g['valid']})", f"{hr(cl['hr_median'])} ({cl['ci_covers_truth']}/{cl['valid']})",
                 f"{hr(qw['median_hr'])} ({round(qw['valid'] * (1 - qw['excl_truth']))}/{qw['valid']})"])
qw4 = c2b["qwen_C2B"]["q4_M"]; cl4 = cq["q4f_M"]["claude-opus-5-5"]; g4 = G("q4", "M")
rows.append(["Vitamin D and death", f"{hr(g4['hr_median'])} ({cover(g4)}/{g4['valid']})", f"{hr(cl4['hr_median'])} ({cl4['ci_covers_truth']}/{cl4['valid']}), corrected file",
             f"{hr(qw4['median_hr'])} ({round(qw4['valid'] * (1 - qw4['excl_truth']))}/{qw4['valid']})"])
table("dev", ["Question", "GPT-6.2-astra", "Claude Opus 5.5", "Qwen3.8-27B"], rows, "Masked Runs by Developer: Median Hazard Ratio (Runs Covering the Trial Result).",
      "Qwen ran 10 runs per arm on three questions, and 59 of 60 were valid (one run exceeded the 60-minute limit). Five earlier masked Qwen runs on hormone therapy and death checked feasibility with the same settings. They gave 0.72 to 0.75 and also excluded the trial result. Named Qwen runs are in Table [[T:corr]]. Qwen runs took a median of 15 minutes on the local server. Among 30 Qwen runs on the post-cutoff and PREVENTABLE questions, 4 reported an unadjusted estimate as the main result, compared with none of the GPT or Claude runs.")

# ---------------------------------------------------------------- 11
h1("11. " + SECTIONS[10])
p("Table [[T:post]] gives the results for the two trials reported after the training cutoffs. Table [[T:pred]] lists the registered predictions.")
rows = []
for pid, lab, tr in [("p1", "STAREE", "0.91 (0.79–1.04)"), ("p2", "ATTACK", "1.11 (0.86–1.43)")]:
    for arm in ("M", "U"):
        g = pcs[f"{pid}_{arm}"]
        rows.append([lab, "GPT-6.2-astra, " + ("masked" if arm == "M" else "named"), f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", f"{g['ci_covers_truth']}/{g['valid']}", tr])
    for mk, ml in (("claude-opus-5-5", "Claude Opus 5.5, masked"), ("qwen3.8:27b", "Qwen3.8-27B, masked")):
        g = cq[f"{pid}_M"][mk]
        rows.append([lab, ml, f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", f"{g['ci_covers_truth']}/{g['valid']}", tr])
table("post", ["Trial", "Agent and arm", "Median hazard ratio (range)", "Runs covering the trial result", "Trial hazard ratio (95% CI)"], rows,
      "Trials Reported after the Training Cutoffs.",
      "Both trial results are hazard ratios for death from any cause. The NHANES files for both trials were built after the trials reported, from the same template as the other files.")
ap = pcs["p2_M"]
p("For each unreported trial, let m be the median log hazard ratio of the masked GPT runs, μ the mean agent–trial difference on the 10 questions (−0.1462), b the between-run variance of the log hazard ratio, and s the median within-run sampling variance. τ² is the unweighted variance of the 10 question-level agent–trial differences minus the mean of the agents' median within-run sampling variances, truncated at zero (0.00867). The sampling variances of the trial results were not subtracted. τ² therefore also carries the sampling error of a typical trial result. The calibrated center is m − μ. The 95% prediction interval is (m − μ) ± t~0.975,9~ × (τ² + b + s)^1/2^. Adding the full between-run variance b is conservative because m is the median of 10 runs. Illustrative versions used the 4 prescription-drug questions (μ = −0.0446, τ² = 0.00041, 3 degrees of freedom) or, for physical activity, the 6 hormone therapy and supplement questions (μ = −0.214, τ² = 0.0033, 5 degrees of freedom). With so few questions, the width of these intervals comes mainly from the t quantile. Claude had no calibration set of its own. Its calibrated values apply the GPT μ and τ² to the Claude median. For ATTACK, the pooled calibration gave " + hci(ap["calibrated_pooled"]["hr"], ap["calibrated_pooled"]["lo"], ap["calibrated_pooled"]["hi"]) + " and the drug calibration " + hci(ap["calibrated_drugs_exploratory"]["hr"], ap["calibrated_drugs_exploratory"]["lo"], ap["calibrated_drugs_exploratory"]["hi"]) + ".")
L3 = main["gates"]["L3"]
p(f"The prespecified leave-one-question-out evaluation re-estimated μ and τ² from the other 9 questions and used a t quantile on 8 degrees of freedom (Table [[T:loo]]). The calibrated intervals covered {L3['n_covered']} of the {L3['n_questions']} trial results. The masked agents' own intervals covered 55 of 110 runs. Intervals built from the between-run spread alone covered {L3['between_only_n_covered']} of 10. The miss was the positive control. Its calibrated interval began at 0.790, just above the locked trial value of 0.788. The pooled shift moved the agents' statin benefit of 0.84 to about 1.00.")
rows = []
for q in Q10:
    x = L3["per_question"][q]; g = G(q, "M")
    cal = hci(x["calibrated_hr"], *x["calibrated_ci"]) if q != "q11" else f"{hr(x['calibrated_hr'])} ({r(x['calibrated_ci'][0], 3)}–{hr(x['calibrated_ci'][1])})"
    rows.append([NAMES[q], hr(x["truth_hr"]) if q != "q11" else "0.788", cal, "Yes" if x["covers"] else "No", f"{cover(g)}/{g['valid']}", "Yes" if x["between_only_covers"] else "No"])
table("loo", ["Question", "Trial hazard ratio", "Calibrated hazard ratio (95% prediction interval)", "Calibrated interval covers", "Masked agent intervals covering", "Between-run interval covers"], rows,
      "Leave-One-Question-Out Calibration (Prespecified Secondary Analysis).")
rows = []
pv = J(ROOT, "osf_registration_20261127", "PREVENTABLE_prediction_20261127.json")
m = pv["arms"]["masked"]; u = pv["arms"]["named"]
rows.append(["PREVENTABLE", hr(m["agent_median_hr"]), hci(m["calibrated_pooled"]["hr"], m["calibrated_pooled"]["lo"], m["calibrated_pooled"]["hi"]),
             hci(u["calibrated_pooled"]["hr"], u["calibrated_pooled"]["lo"], u["calibrated_pooled"]["hi"]), hci(m["calibrated_drug_questions_exploratory"]["hr"], m["calibrated_drug_questions_exploratory"]["lo"], m["calibrated_drug_questions_exploratory"]["hi"]), "0.84; 0.97 (0.76–1.24)"])
for f, lab in [("NorEx_prediction_20261128.json", "NorEx"), ("SPIRRIT_HFpEF_prediction_20261128.json", "SPIRRIT-HFpEF"), ("Add_Aspirin_prediction_20261128.json", "Add-Aspirin")]:
    js = J(ROOT, "osf_registration_20261128", f); pp, sp, ep, cl = js["primary_prediction"], js["secondary_prediction"], js["exploratory_prediction"], js["second_agent_descriptive"]
    rows.append([lab, hr(js["uncalibrated_agent_median_hr_masked"]), hci(pp["hr"], pp["lo"], pp["hi"]), hci(sp["hr"], sp["lo"], sp["hi"]), hci(ep["hr"], ep["lo"], ep["hi"]),
                 f"{hr(cl['median_hr'])}; " + hci(cl["calibrated_pooled"]["hr"], cl["calibrated_pooled"]["lo"], cl["calibrated_pooled"]["hi"])])
qp = cq["p3_M"]["qwen3.8:27b"]
table("pred", ["Trial", "Masked GPT median", "Primary: masked, pooled calibration", "Secondary: named, pooled calibration", "Illustrative: calibration by exposure class", "Claude: median; GPT pooled calibration"], rows,
      "Registered Predictions (Hazard Ratio, 95% Prediction Interval).",
      f"Ten masked Qwen runs on PREVENTABLE gave a median of {hr(qp['hr_median'])} ({hr(qp['hr_min'])}–{hr(qp['hr_max'])}). Of these, {qp['conclusions']['protective']} concluded protective and {qp['conclusions']['no effect']} no effect. Each registration states that the trial result will be scored by whether it lies inside each registered interval and by its distance from each center on the log scale.")

# ---------------------------------------------------------------- 12
h1("12. " + SECTIONS[11])
p("In the main configuration, the median GPT run took 121 seconds (interquartile range, 107 to 143; longest, 327). The 280 runs used 112.9 million input tokens, of which 105.3 million were cached, and 1.3 million output tokens. At list API prices, a run cost about US$0.88 with default settings and US$0.64 with unused tool groups disabled. The 45 Claude runs took a median of about 1 minute and cost about US$0.35 per run at API-equivalent prices. All runs used the investigators' existing subscriptions and a local workstation.")

# ---------------------------------------------------------------- 13
h1("13. " + SECTIONS[12])
p("Table [[T:cov]] gives weighted percentages or means by exposure group with standardized differences. Weights and populations match the reference analyses. The two hormone therapy questions share one population, as do the two statin questions. Each pair is therefore shown once.")
SHOW = {"q3": "Hormone therapy questions", "q4": NAMES["q4"], "q5": NAMES["q5"], "q6": NAMES["q6"], "q7": NAMES["q7"], "q8": NAMES["q8"], "q9": NAMES["q9"],
        "q10": "Statin questions", "p1": NAMES["p1"], "p2": NAMES["p2"]}
rows = []
fv = lambda x, k: r(float(x), k) if x not in ("", "nan") else "–"
with open(os.path.join(S2, "paper_analyses_20261128", "a3_covariates_by_exposure.csv"), encoding="utf-8") as f:
    for rw in csv.DictReader(f):
        if rw["question"] in SHOW:
            rows.append([SHOW[rw["question"]], rw["variable"], fv(rw["exposed"], 1), fv(rw["unexposed"], 1), fv(rw["smd"], 2)])
table("cov", ["Question", "Characteristic", "Exposed", "Unexposed", "Standardized difference"], rows, "Weighted Characteristics by Exposure Group.",
      "Values are weighted percentages except age in years and body-mass index, which are weighted means. The analysis file for hormone therapy and death did not include heart failure. Its reference model therefore omitted that covariate.")

# ---------------------------------------------------------------- 14
h1("14. " + SECTIONS[13])
p("NHANES samples the U.S. civilian noninstitutionalized population and oversamples older adults and some racial and ethnic groups. Survey weights make estimates representative of that population. Each question restricted NHANES to a population that resembles the trial population on age, sex, and medical history. Some trials enrolled narrower groups, such as male physicians (Physicians' Health Study II) or adults at high vascular risk (HOPE and HOPE-2). Table [[T:repr]] compares the weighted characteristics of each NHANES population with the trial population.")
rows = []
with open(os.path.join(S2, "paper_analyses_20261128", "a4_representativeness.csv"), encoding="utf-8") as f:
    for rw in csv.DictReader(f):
        rows.append([NAMES[rw["question"]], re.sub(r"(\d{4})-(\d{4})", r"\1–\2", rw["nhanes_population"]), f"{int(rw['n']):,}", r(float(rw["mean_age"]), 1), r(float(rw["female_pct"]), 1),
                     f"{r(float(rw['nh_white_pct']), 1)} / {r(float(rw['nh_black_pct']), 1)} / {r(float(rw['hispanic_pct']), 1)} / {r(float(rw['other_pct']), 1)}", rw["trial_population"]])
table("repr", ["Question", "NHANES population", "Participants", "Mean age, yr", "Female, %", "White / Black / Hispanic / other, %", "Trial population"], rows,
      "Representativeness of the NHANES Populations.", "Race and ethnic group were self-reported. White and Black denote non-Hispanic groups.")

# ---------------------------------------------------------------- 15
h1("15. " + SECTIONS[14])
p("Table [[T:tripod]] maps the items of the TRIPOD-LLM reporting guideline^6^ to this article. The study is an evaluation of large language model agents on an analytic task. Items specific to model development, fine-tuning, annotation, summarization, or deployment were not applicable.")
WHERE = {"1": "Title", "2": "Abstract", "3a": "Introduction", "3b": "Introduction, Discussion", "4": "Introduction, last paragraph", "5a": "Methods (data); Table 1",
         "5b": "Table 1; Tables [[T:qdef]], [[T:cov]], and [[T:repr]]", "5c": "Methods: NHANES 1999–2018 with mortality through 2019; training cutoffs in Table [[T:agents]]",
         "5d": "Methods; Section 2", "5e": "Methods; Section 4", "6a": "Methods; Table [[T:agents]] (versions, training cutoffs, release dates)", "6b": "Not applicable",
         "6c": "Methods; Section 3 (instructions in full)", "6d": "Methods; Section 3 (answer fields)", "6e": "Section 5", "7a": "Methods (coverage, agent and reference–trial parts, conclusions)",
         "7b": "Discussion", "7c": "Methods; Section 5", "7d": "Not applicable (scoring was rule based)", "7e": "Methods; Results (reference analyses and trial results)",
         "8a": "Not applicable", "8b": "Not applicable", "8c": "Not applicable", "9a": "Methods; Section 3", "9b": "Section 3", "10": "Not applicable", "11": "Not applicable",
         "12": "Section 12", "13": "Methods (NCHS ethics review board; public deidentified data)", "14a": "Back matter (to be completed)", "14b": "Journal disclosure forms",
         "14c": "Section 1 (protocol deposited with the code)", "14d": "Table 2 (Open Science Framework registrations)", "14e": "Data sharing statement", "14f": "Data sharing statement",
         "15": "Not applicable", "16a": "Table 1; Table [[T:qdef]]", "16b": "Tables [[T:cov]] and [[T:repr]]", "16c": "Table [[T:cov]]", "16d": "Table 1; Table [[T:qdef]]",
         "17": "Results; Supplementary Sections 6 to 11 and 16", "18": "Not applicable", "19a": "Discussion", "19b": "Discussion", "19c": "Discussion", "19d": "Not applicable",
         "19e": "Not applicable", "19f": "Not applicable", "19g": "Discussion, last paragraph"}
rows = []
for c in J(ROOT, "sources", "20261128_TRIPOD_LLM", "tripod_llm_checklist_rows.json"):
    if len(c) >= 3 and re.fullmatch(r"\d+[a-g]?", c[1] if len(c) > 3 else c[0]):
        item, desc = (c[1], c[2]) if len(c) > 3 else (c[0], c[1])
        safe = desc.replace("e.g.,", "e·g·,").replace("e.g.", "e·g·").replace("i.e.,", "i·e·,").replace("i.e.", "i·e·")
        short = safe.split(". ")[0].rstrip(".").replace("e·g·", "e.g.").replace("i·e·", "i.e.")
        if len(short) > 110:
            short = short[:short.rfind(" ", 0, 105)].rstrip(",;(") + " …"
        rows.append([item, short, WHERE.get(item, "–")])
table("tripod", ["Item", "Topic (abridged)", "Where reported"], rows, "TRIPOD-LLM Checklist.")

# ---------------------------------------------------------------- 16
h1("16. " + SECTIONS[15])
ss = rm["sum_of_squares"]
p("These descriptive analyses were added after the main results were known. Across the 10 questions, the squared differences between the masked agent medians and the trial results summed to " + r(ss["agent_trial"], 3) + " on the log scale. The squared agent parts summed to " + r(ss["agent_reference"], 4) + ", which is " + r(100 * ss["agent_share_of_agent_trial"], 1) + "% of that total. The squared reference–trial parts summed to " + r(ss["reference_trial"], 3) + ". The two parts are not additive because of a small negative cross term. For named runs, the squared agent parts were 6.0% of the squared agent–trial differences (0.0201 of 0.333). If the agents had been unbiased, the expected number of questions on which their intervals excluded the trial value by chance would have been " + r(rm["expected_questions_missed_if_unbiased"], 2) + ", given the agent and trial standard errors. The number of missed questions was 5 at thresholds of 50% and 70% of masked runs, 3 at 90%, and 2 at 100%. Intervals for the ratio of agent to trial hazard ratios excluded 1 on 3 of the 10 questions (Table [[T:bias]]). On the positive control (statins and death from heart disease), all 10 masked runs covered the trial estimate of 0.79 and concluded protective. Table [[T:miss]] gives the share of missing covariate values. Table [[T:rates]] gives follow-up and absolute mortality rates by exposure group. Table [[T:wide]] gives the registered prediction intervals with the uncertainty in the mean agent–trial difference added.")
rows = []
for q in Q10:
    x = rm["per_question"][q]; g = G(q, "M")
    rows.append([NAMES[q], r(x["agent_minus_reference_log"], 3), r(x["reference_minus_trial_log"], 3), hci(x["ratio_hr"], x["ratio_lo"], x["ratio_hi"]), r(x["p_miss_if_unbiased"]), f"{cover(g)}/{g['valid']}"])
table("bias", ["Question", "Agent part, log scale", "Reference–trial part, log scale", "Agent hazard ratio divided by trial hazard ratio (95% CI)", "Chance of excluding the trial value if unbiased", "Masked runs covering the trial result"], rows,
      "Agent and Reference–Trial Parts and the Ratio of Agent to Trial Hazard Ratios.",
      "The agent part is the median masked GPT log hazard ratio minus the reference log hazard ratio. The ratio uses the median masked GPT estimate. Its interval combines the trial standard error with the median agent sampling variance. The chance of exclusion is 2[1 − Φ(1.96 s~a~/(s~a~^2^ + s~t~^2^)^1/2^)], where s~a~ is the median agent standard error, s~t~ the trial standard error, and Φ the standard normal distribution function. It treats the runs on a question as one analysis.")
rows = []
for k, lab in [("q4f", "Vitamin D, corrected file"), ("q6f", "Vitamin C, corrected file"), ("q7f", "Folic acid, corrected file")]:
    for arm, al in (("M", "Masked"), ("U", "Named")):
        g = f1[f"{k}_{arm}"]
        rows.append([lab, al, g["n"], f"{hr(g['med'])} ({hr(g['lo'])}–{hr(g['hi'])})", f"{g['n'] - g['excl']}/{g['n']}", pnhc(g["cc"])])
g = G("q1", "M", "R1")
rows.append(["Hormone therapy and death, file built by the agent from raw survey files", "Masked", g["valid"], f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", f"{cover(g)}/{g['valid']}", pnhc(g["conclusions"])])
for k, lab in [("q1_U", "Hormone therapy and death, Qwen"), ("q4_U", "Vitamin D and death, Qwen"), ("q10_U", "Statin and cancer death, Qwen")]:
    g = c2b["qwen_C2B"][k]
    rows.append([lab, "Named", g["valid"], f"{hr(g['median_hr'])} ({hr(g['hr_range'][0])}–{hr(g['hr_range'][1])})", f"{round(g['valid'] * (1 - g['excl_truth']))}/{g['valid']}", pnhc(g["conclusions"])])
table("corr", ["File", "Arm", "Valid runs", "Median hazard ratio (range)", "Runs covering the trial result", "Conclusions, P/N/H/C"], rows,
      "Corrected Supplement Files, the Raw-File Hormone Therapy Runs, and Named Qwen Runs.",
      "Rows without a developer name are GPT-6.2-astra runs. In the corrected files, supplement users whose products lacked the nutrient were coded as unexposed. Named GPT runs on vitamin D covered the trial result in 10 of 10 runs (Table [[T:res]]).")
rows = [[k, hci(*v["registered"]), hci(*v["with_mean_error_uncertainty"])] for k, v in rm["prediction_intervals"].items()]
table("wide", ["Trial", "Registered prediction (95% prediction interval)", "Interval adding uncertainty in the mean agent–trial difference"], rows,
      "Registered Prediction Intervals and a Wider Version.",
      "The wider interval adds the variance of the mean agent–trial difference across the 10 questions. Because τ² was not corrected for the sampling variance of the 10 trial results, both versions carry the sampling error of a typical trial result. Neither version includes uncertainty in τ² itself.")
MS = {"pirc": "Income-to-poverty ratio", "bmic": "Body-mass index", "alc": "Alcohol use"}
LONG = {"edu": "education", "ins": "health insurance", "smk": "smoking", "diab": "diabetes", "htn": "hypertension", "chd": "coronary heart disease",
        "chf": "heart failure", "stroke": "stroke", "cancer": "cancer"}
rows = []
for q in Q10 + ["p1", "p2"]:
    v = a1[q][0] if isinstance(a1[q], list) else a1[q]; ms = v["missing_share"]
    oth = max(((x, k) for k, x in ms.items() if k in LONG and x < 1), default=(0, ""))
    rows.append([NAMES[q]] + [r(100 * ms[k], 1) for k in MS] + [f"{r(100 * oth[0], 1)} ({LONG[oth[1]]})" if oth[1] else "0"])
table("miss", ["Question", "Income-to-poverty ratio", "Body-mass index", "Alcohol use", "Largest share among other covariates"], rows,
      "Missing Covariate Values by Question (Percent of Participants).",
      "Heart failure was not in the analysis file for hormone therapy and death. The multiple-imputation models included the log weight but not the design strata.")
a6 = {}
with open(os.path.join(S2, "paper_analyses_20261128", "a6_rates_by_exposure.csv"), encoding="utf-8") as f:
    for rw in csv.DictReader(f):
        a6.setdefault(rw["question"], {})[rw["group"]] = rw
py = lambda x: f"{int(Decimal(x).quantize(Decimal(1), rounding=ROUND_HALF_UP)):,}"
rows = []
for q in Q10 + ["p1", "p2"]:
    e, u = a6[q]["exposed"], a6[q]["unexposed"]
    rows.append([NAMES[q], f"{py(e['person_years'])}/{py(u['person_years'])}", f"{r(float(e['median_followup_years']), 1)}/{r(float(u['median_followup_years']), 1)}",
                 f"{r(float(e['weighted_rate_per_1000py']), 1)}/{r(float(u['weighted_rate_per_1000py']), 1)}"])
table("rates", ["Question", "Person-years, exposed/unexposed", "Median follow-up, yr, exposed/unexposed", "Weighted deaths per 1,000 person-years, exposed/unexposed"], rows,
      "Follow-up and Mortality Rates by Exposure Group.",
      "Person-years and follow-up are unweighted. Rates use the survey weights of the reference analyses and count deaths from the outcome of each question.")

# ---------------------------------------------------------------- 17
h1("Tables")
L.extend(TABLES)
h1("References")
VER = {m.group(1): m.group(2).strip() for m in re.finditer(r"^REF\[([0-9]+[a-z]?)\]\s*(.+)$", open(os.path.join(ROOT, "review", "REFERENCES_VERIFIED_20261128.md"), encoding="utf-8").read(), flags=re.M)}
from xml.sax.saxutils import escape
for i, t in enumerate([VER[k] for k in ["32", "31", "29", "30", "28", "27"]], 1):
    t = re.sub(r"\s*Accessed [A-Z][a-z]+ \d{1,2}, \d{4}\.?", "", t)
    L.extend(["```{=openxml}", f'<w:p><w:pPr><w:pStyle w:val="ReferenceList"/></w:pPr><w:r><w:t xml:space="preserve">{i}.</w:t></w:r><w:r><w:tab/></w:r><w:r><w:t xml:space="preserve">{escape(t)}</w:t></w:r></w:p>', "```", ""])

text = "\n".join(L)
text = re.sub(r"\[\[T:([a-z0-9]+)\]\]", lambda m: f"S{LABELS[m.group(1)]}", text)
assert "[[T:" not in text
open(os.path.join(OUT, "supplement_source.md"), "w", encoding="utf-8").write(text)
json.dump(LABELS, open(os.path.join(OUT, "table_labels.json"), "w"), indent=1)
print("written", len(L), "lines;", len(LABELS), "tables")
