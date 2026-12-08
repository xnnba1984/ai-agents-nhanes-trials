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

vn = J(S2, "vit_newuser_20261208.json")   # post hoc recent-initiator analyses of the supplement questions (2026-12-08)

# 2026-12-08 (user-approved length plan): the supplement keeps what a reviewer needs to check the article; six descriptive tables
# go to the public repository (paper/supplementary_tables/), named in the opening paragraph. Supplement citations are numbered
# in order of first appearance.
L, LABELS, TABLES, REPO = [], {}, [], []   # tables are collected and placed after the text (user's layout, 2026-11-29)
WIDTHS = {"amend": [22, 78], "qdef": [24, 56, 20],
          "cand": [16, 46, 7, 31], "agents": [12, 11, 22, 23, 16, 16], "ref": [32, 16, 16, 10, 10, 16], "period": [28, 18, 18, 18, 18],
          "res": [28, 10, 9, 20, 15, 18], "choices": [8, 13, 10, 7, 9, 13, 10, 9, 11, 10], "hrt": [35, 25, 40], "design": [26, 8, 22, 17, 12, 15],
          "trap": [36, 9, 18, 15, 22], "dev": [25, 20, 30, 25], "post": [12, 28, 22, 16, 22], "loo": [28, 12, 22, 12, 13, 13],
          "pred": [17, 10, 14, 14, 14, 14, 17], "repr": [24, 10, 10, 22, 34], "bias": [30, 11, 12, 18, 14, 15],
          "corr": [32, 9, 9, 18, 14, 18], "vitnew": [22, 36, 18, 24]}
def h1(t): L.extend([f"# {t}", ""])
def p(t): L.extend([t, ""])
# 2026-12-08 (third internal review): every table defines its own abbreviations in its note, in NEJM form
# ("CI denotes confidence interval, and ..."), so that each table can be read on its own.
KEY = [(r"\bACE\b", "ACE", "angiotensin-converting enzyme"),
       (r"\bALLHAT\b", "ALLHAT", "Antihypertensive and Lipid-Lowering Treatment to Prevent Heart Attack Trial"),
       (r"\bASPREE\b", "ASPREE", "Aspirin in Reducing Events in the Elderly"),
       (r"\bATTACK\b", "ATTACK", "Aspirin To Target Arterial events in Chronic Kidney Disease"),
       (r"\bCHD\b", "CHD", "coronary heart disease"), (r"\bCIs?\b", "CI", "confidence interval"),
       (r"\bClaude\b(?! Opus)", "Claude", "Claude Opus 5.5"),
       (r"\bCOMPASS\b", "COMPASS", "Cardiovascular Outcomes for People Using Anticoagulation Strategies"),
       (r"\bCTT\b", "CTT", "Cholesterol Treatment Trialists' Collaboration"), (r"\bCVD\b", "CVD", "cardiovascular disease"),
       (r"\bGPT\b(?!-6)", "GPT", "GPT-6.2-astra"),
       (r"\bHOPE\b(?!-2)", "HOPE", "Heart Outcomes Prevention Evaluation"), (r"\bHOPE-2\b", "HOPE-2", "Heart Outcomes Prevention Evaluation 2"),
       (r"\bHYVET\b", "HYVET", "Hypertension in the Very Elderly Trial"), (r"\bIU\b", "IU", "international units"),
       (r"\bMI\b", "MI", "myocardial infarction"), (r"\bNHANES\b", "NHANES", "National Health and Nutrition Examination Survey"),
       (r"\bNorEx\b", "NorEx", "Norwegian Trial of Physical Exercise after Myocardial Infarction"),
       (r"\bPHS II\b", "PHS II", "Physicians' Health Study II"),
       (r"\bPREVENTABLE\b", "PREVENTABLE", "Pragmatic Evaluation of Events and Benefits of Lipid-Lowering in Older Adults"),
       (r"\bQwen\b(?!3)", "Qwen", "Qwen3.8-27B"),
       (r"\bSHEP\b", "SHEP", "Systolic Hypertension in the Elderly Program"),
       (r"\bSPIRRIT-HFpEF\b", "SPIRRIT-HFpEF", "Spironolactone Initiation Registry Randomized Interventional Trial in Heart Failure with Preserved Ejection Fraction"),
       (r"\bSTAREE\b", "STAREE", "STAtin Therapy for Reducing Events in the Elderly"),
       (r"\bVITAL\b", "VITAL", "Vitamin D and Omega-3 Trial"), (r"\bWHI\b", "WHI", "Women's Health Initiative")]
PNHC = "Conclusions are counts of protective (P), no effect (N), harmful (H), and cannot determine (C)."
DERIVED = "The derived trial value for statins and heart disease death is from the Cholesterol Treatment Trialists' meta-analysis (Table 1 of the article)."
def table_key(title, head, rows, note):
    text = " ".join([title] + [str(h) for h in head] + [str(c) for row in rows for c in row])
    found = sorted({(ab, full) for rx, ab, full in KEY if re.search(rx, text + " " + (note or ""))}, key=lambda x: x[0].lower())
    found = [(ab, full) for ab, full in found if not re.search(re.escape(ab) + r" (denotes|means) ", note or "")]
    add = []
    if any("P/N/H/C" in str(h) for h in head) and "protective (P)" not in (note or ""):
        add.append(PNHC)
    if "(derived)" in text and "Cholesterol Treatment Trialists" not in (note or ""):
        add.append(DERIVED)
    models = [(ab, full) for ab, full in found if ab in ("GPT", "Claude", "Qwen")]
    models.sort(key=lambda x: ("GPT", "Claude", "Qwen").index(x[0]))
    found = [(ab, full) for ab, full in found if ab not in ("GPT", "Claude", "Qwen")]
    def series(xs):
        return xs[0] if len(xs) == 1 else (f"{xs[0]} and {xs[1]}" if len(xs) == 2 else ", ".join(xs[:-1]) + ", and " + xs[-1])
    if found:
        items = [f"{found[0][0]} denotes {found[0][1]}"] + [f"{ab} {full}" for ab, full in found[1:]]
        add.append((items[0] if len(items) == 1 else (", ".join(items[:-1]) + ", and " + items[-1])) + ".")
    if models:   # model names read better as their own sentence than in the "X Y" form of the key
        add.append(f"{series([a for a, _ in models])} {'denotes' if len(models) == 1 else 'denote'} {series([f for _, f in models])}.")
    return " ".join(([note] if note else []) + add) or None
def table(key, head, rows, title, note=None):
    n = len(LABELS) + 1; LABELS[key] = n
    note = table_key(title, head, rows, note)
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
def repo_table(fname, head, rows, title, note=None):
    REPO.append((fname, head, rows, title, note))

TITLE = "AI Agents Reproduce Prespecified Observational Analyses and Their Design-Driven Disagreement with Randomized Trials"
REPO_URL = "https://github.com/xnnba1984/ai-agents-nhanes-trials"
L.extend(["---", 'title: "Supplementary"', "---", "", "```{=openxml}", '<w:p><w:pPr><w:pStyle w:val="FirstParagraph"/></w:pPr></w:p>', "```", "",
          f"This supplement accompanies the article “{TITLE}.” Six further tables are in the folder supplementary_tables of the public repository at {REPO_URL}. "
          "They give the fingerprints of the locked files (repository table R1), the accounting of all agent runs (R2), covariate distributions by exposure group (R3), "
          "missing covariate values (R4), follow-up and mortality rates by exposure group (R5), and the completed checklist of the TRIPOD-LLM reporting guideline "
          "for studies that use large language models (R6).{{27}} In this supplement, NHANES denotes the National Health and Nutrition Examination Survey, and GPT, "
          "Claude, and Qwen denote GPT-6.2-astra, Claude Opus 5.5, and Qwen3.8-27B.", ""])   # title per the user's edit of 2026-11-29 (rule S33)
SECTIONS = ["Protocol, Amendments, and Run Accounting", "Questions, Analysis Files, and Question Selection", "AI Agents and Run Settings",
            "Reference Analyses", "Scoring Rules", "Results by Question and Arm", "Hormone Therapy Analyses and Design-Choice Test",
            "Trap Question, Negative Controls, and Guardrail Prompts", "Masking and Conclusions", "Other Developers",
            "Trials Reported after the Training Cutoffs, Calibration, and Registered Predictions", "Run Time and Cost",
            "Representativeness of the Study Populations", "Post Hoc Analyses"]
SEC = {k: i + 1 for i, k in enumerate(["protocol", "questions", "agents", "reference", "scoring", "results", "hrt", "trap", "masking", "developers",
                                        "calibration", "cost", "repr", "posthoc"])}

# ---------------------------------------------------------------- 1
h1(f"{SEC['protocol']}. " + SECTIONS[0])
p("A pilot on the hormone therapy and death question preceded the protocol. The protocol then fixed the questions, trial results, analysis files, run plan, scoring rules, and reference analyses. It was locked on November 25, 2026. Repository table R1 gives the SHA-256 fingerprints of the locked files. Repository table R2 accounts for every agent run. Later additions were dated and appended to the protocol before they were run (Table [[T:amend]]). The protocol is written in Chinese and is deposited with the code.")
AMD = [("Nov 25, 2026, after the main runs", "Reference analyses: zero values that the survey transport files stored as about 5.4×10^−79^ were set to zero. Reference estimates changed by at most 1.5%, and no coverage judgment changed."),
       ("Nov 25, 2026, 21:39", "Open-weight agent settings: unused tool groups were disabled to make local runs feasible. Ten masked GPT runs under the same settings (5 each on hormone therapy and death and on vitamin D and death) gave median hazard ratios of 0.75 and 0.85, the same as with default settings."),
       ("Nov 25, 2026, 22:02–22:04", "Independent recomputation of the data construction. Examination weights and follow-up from the examination were adopted for the two hormone therapy questions because the exposure item is collected at the examination. Missing education was coded as a category. Corrected files for the vitamin D, vitamin C, and folic acid questions coded users of supplements without the nutrient as unexposed. The locked files remained the primary analysis."),
       ("Nov 25, 2026, after the correction", "Sensitivity runs on the corrected supplement files: 60 GPT runs, all valid."),
       ("Nov 25, 2026, 22:57", "Age-aligned reference analyses for hormone therapy, specified before they were run."),
       ("Nov 25, 2026, 23:00", "Guardrail prompts on the positive control and a semisynthetic control, specified before the runs."),
       ("Nov 26, 2026, 10:55", "Recent-initiator analyses for hormone therapy, specified before they were run."),
       ("Nov 27, 2026, 11:58", "Design-choice test with timing variables for hormone therapy and for statins and cancer death, specified before the runs."),
       ("Nov 27, 2026, 12:34", "Trials reported after the GPT training cutoff (STAREE, ATTACK) and the PREVENTABLE prediction, specified before the runs."),
       ("Nov 27, 2026, 15:43", "Claude and Qwen runs on selected questions, specified before the runs."),
       ("Nov 28, 2026, 15:30", "Predictions for NorEx, SPIRRIT-HFpEF, and Add-Aspirin, specified and locked before the runs."),
       ("Nov 28, 2026, 17:54 and 20:41", "Post hoc analyses for this article: multiple imputation of the reference analyses, E-values, covariate distributions, representativeness, exact confidence intervals, sums of squares, the chance benchmark, alternative thresholds, ratios of hazard ratios, wider prediction intervals, missingness, and absolute rates."),
       ("Nov 29, 2026", "Post hoc classification of the missing-data handling reported by each agent run, with the rule written before the count."),
       ("Dec 8, 2026", "Post hoc recent-initiator analyses of the vitamin D, E, and C questions, specified before they were run.")]
table("amend", ["Date", "Amendment"], AMD, "Amendments Relevant to This Article.")
RUNS = [["Pilot, main configuration", "GPT-6.2-astra, high", "Hormone therapy and death; masked and named, 20 each", 40, 40, "Before the lock", "Main results"],
        ["Pilot negative control", "GPT-6.2-astra, high", "Statin and accidental death; masked and named, 20 each", 40, 40, "Before the lock", "Not carried forward: 42 deaths; all intervals included 1"],
        ["Pilot effort and model variants", "GPT-6.2-astra, ultra; GPT-6.2-sol, low", "Hormone therapy and death; ultra masked 10; sol masked and named, 10 each", 30, 30, "Before the lock", "This table: medians 0.75 to 0.76; all intervals excluded the trial result"],
        ["Main configuration, new questions", "GPT-6.2-astra, high", "Nine scored questions and the trap question; masked and named, 10 each", 200, 200, "After", "Main results"],
        ["Semisynthetic controls", "GPT-6.2-astra, high", "Three files; masked, 10 each", 30, 30, "After", f"Supplementary Section {SEC['trap']}"],
        ["Raw-file version", "GPT-6.2-astra, high", "Hormone therapy and death; masked", 10, 10, "After", "Table [[T:corr]]"],
        ["Rephrased instructions", "GPT-6.2-astra, high", "Hormone therapy and death; masked; two wordings, 5 each", 10, 10, "After", "This table: medians 0.76 and 0.75; all intervals excluded the trial result"],
        ["Guardrail prompts", "GPT-6.2-astra, high", "Hormone therapy, vitamin D, statin and cancer death; masked; two prompts, 5 each", 30, 30, "After", f"Supplementary Section {SEC['trap']}"],
        ["Guardrail prompts on controls", "GPT-6.2-astra, high", "Positive control and first semisynthetic control; two prompts, 5 each", 20, 20, "After", f"Supplementary Section {SEC['trap']}"],
        ["Open-weight settings check", "GPT-6.2-astra, high, unused tools off", "Hormone therapy and vitamin D; masked, 5 each", 10, 10, "After", "Table [[T:amend]]"],
        ["Corrected supplement files", "GPT-6.2-astra, high", "Vitamin D, vitamin C, folic acid; masked and named, 10 each", 60, 60, "After", "Table [[T:corr]]"],
        ["Qwen feasibility, default settings", "Qwen3.8-27B", "Hormone therapy and death; masked", 5, 1, "After", "Not used: 4 runs exceeded the 60-minute limit"],
        ["Qwen feasibility, open-weight settings", "Qwen3.8-27B", "Hormone therapy and death; masked", 5, 5, "After", f"Supplementary Section {SEC['developers']}"],
        ["Qwen formal runs", "Qwen3.8-27B", "Hormone therapy, vitamin D, statin and cancer death; masked and named, 10 each", 60, 59, "After", "Tables [[T:corr]] and [[T:dev]]"],
        ["Design-choice test", "GPT-6.2-astra, high", "Hormone therapy and statin–cancer files with timing variables; masked and named, 10 each", 40, 40, "After (Nov 27)", "Table [[T:design]]"],
        ["Post-cutoff and PREVENTABLE", "GPT-6.2-astra, high", "STAREE, ATTACK, PREVENTABLE; masked and named, 10 each", 60, 60, "After (Nov 27)", "Tables [[T:post]] and [[T:pred]]"],
        ["Claude runs", "Claude Opus 5.5, high", "Hormone therapy, vitamin D (corrected file), statin and cancer death, STAREE, ATTACK, PREVENTABLE; masked, 5 each", 30, 30, "After (Nov 27)", "Tables [[T:dev]], [[T:post]], and [[T:pred]]"],
        ["Qwen post-cutoff and PREVENTABLE", "Qwen3.8-27B", "STAREE, ATTACK, PREVENTABLE; masked, 10 each", 30, 30, "After (Nov 27)", "Tables [[T:post]] and [[T:pred]]"],
        ["New registered predictions", "GPT-6.2-astra, high; Claude Opus 5.5, high", "NorEx, SPIRRIT-HFpEF, Add-Aspirin; GPT masked and named, 10 each; Claude masked, 5 each", 75, 75, "After (Nov 28)", "Table [[T:pred]]"],
        ["International module", "GPT-6.2-astra, high; Claude Opus 5.5, high", "Three Demographic and Health Survey questions", 75, 75, "After (Nov 27)", "Reported separately"]]
tot_p = sum(x[3] for x in RUNS); tot_v = sum(x[4] for x in RUNS)
assert (tot_p, tot_v) == (860, 855), (tot_p, tot_v)
repo_table("R2_run_accounting.md", ["Run set", "Agent and setting", "Questions and arms", "Planned runs", "Valid runs", "Timing relative to the lock", "Where reported"],
           RUNS + [["Total", "", "", tot_p, tot_v, "", ""]], "Accounting for All Agent Runs.",
           "The 20 runs per arm on hormone therapy and death in the main results are the pilot runs. The main configuration was GPT-6.2-astra with high reasoning effort, default settings, and neutral task instructions.")
main_cfg = RUNS[0][4] + RUNS[1][4] + RUNS[3][4]; assert main_cfg == 280 and RUNS[0][4] + RUNS[3][4] - 20 == 220
p(f"Of {tot_p} planned agent runs, {tot_v} were valid. Five Qwen runs exceeded the 60-minute limit. The total includes 75 runs of an international module that is reported separately. All {main_cfg} GPT runs in the main configuration were valid. Of these, 220 were on the 10 questions, 20 on the trap question, and 40 on a pilot negative control. Pilot runs with other reasoning efforts or model versions and later runs with rephrased instructions gave median hazard ratios of 0.75 to 0.76 for hormone therapy and death. All of their intervals excluded the trial result.")
p("Two independent recomputations by AI coding sessions, working from the protocol without the study code, reproduced about 400 scored values exactly. They led to three technical corrections of the reference analyses, none of which changed a reference coverage classification. They also found that three dietary supplement files had dropped users whose products lacked the nutrient. Masked runs on the corrected files gave the same miss classifications (Table [[T:corr]]).")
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
      "Corrected Supplement Files, Raw-File Runs, and Named Qwen Runs.",
      "Unmarked rows are GPT-6.2-astra runs. In the corrected files, supplement users whose products lacked the nutrient were coded as unexposed.")
p(f"The primary analysis was coverage of the trial result by the masked GPT runs. Secondary analyses were the agent and reference–trial parts of the difference, the comparison of conclusions between arms, and the leave-one-question-out calibration (Section {SEC['calibration']}). The other prespecified analyses were exploratory. Post hoc analyses are in Section {SEC['posthoc']} or are labeled where they appear.")
LOCKDESC = {"review/STAGE2_PROTOCOL_ZH.md": "Protocol and dated amendment log (Chinese)", "review/STAGE2_TRUTH_TABLE_ZH.md": "Trial results with sources (Chinese)",
            "PLAN_STAGE2_ZH.md": "Study plan (Chinese)", "pilot_t2/stage2/run_plan.json": "Run plan", "pilot_t2/stage2/PACKS_INFO.json": "Fingerprints of the analysis files",
            "pilot_t2/stage2/PLASMODE_META.json": "Parameters of the semisynthetic files", "pilot_t2/stage2/truth_locked.json": "Locked trial hazard ratios",
            "code/stage2_base.py": "Data construction code", "code/stage2_build_packs.py": "Analysis-file construction code", "code/stage2_runner.py": "Agent run code"}
lock = open(os.path.join(S2, "LOCK_20261125.txt"), encoding="utf-8").read().splitlines()
rows = [[ln.split()[1], LOCKDESC.get(ln.split()[1], "–"), ln.split()[0][:16] + "…"] for ln in lock[2:] if len(ln.split()) == 2]
repo_table("R1_locked_file_fingerprints.md", ["Locked file", "Content", "SHA-256 (first 16 characters)"], rows, "Fingerprints of the Locked Files.",
           "The full fingerprints are in pilot_t2/stage2/LOCK_20261125.txt.")

# ---------------------------------------------------------------- 2
h1(f"{SEC['questions']}. " + SECTIONS[1])
p("Each analysis file held one row per participant eligible for mortality linkage.{{1c}} It contained the exposure, the outcome, follow-up from the interview and from the examination, the survey weights and design variables, and the common covariates. These were age, sex, race and Hispanic origin, education, income-to-poverty ratio, marital status, body-mass index, smoking, alcohol use, health insurance, and self-reported medical history. Supplement doses were 30-day averages from the dietary supplement files and the supplement product database (Table [[T:qdef]]). Repository tables R3 to R5 give covariate distributions by exposure group, missing covariate values, and follow-up and mortality rates.")
p("We graded 57 candidate trial-answered exposure–outcome pairs against the protocol elements of the TARGET guideline (Transparent Reporting of Observational Studies Emulating a Target Trial).{{33}} After rows that changed only the population were merged, 38 pairs were graded as partly emulable (Table [[T:cand]]). Because a single survey visit supports only current-user or ever-user comparisons, no candidate was graded as closely emulable. Six trials of treatment strategies that change over time (intensive blood pressure targets in two trials, intensive glucose control, intensive lifestyle intervention, intensive statin dosing, and a smoking cessation program) were listed as questions that a single survey visit cannot emulate. From the 38 partly emulable pairs, we chose 8 supplement or drug pairs for which published observational studies had reported associations that the trials did not confirm. The positive control and the pilot question completed the set of 10. No NHANES estimate for the 9 questions added after the pilot was computed before the lock.")
QDEF = {"q1": ("Ever used female hormones (RHQ540)", "Examination"), "q3": ("Ever used female hormones (RHQ540)", "Examination"),
        "q4": ("Supplemental vitamin D, 30-day average ≥25 µg/day", "Interview"), "q5": ("Supplemental vitamin E, 30-day average ≥200 IU/day", "Interview"),
        "q6": ("Supplemental vitamin C, 30-day average ≥500 mg/day", "Interview"), "q7": ("Supplemental folic acid, 30-day average ≥400 µg/day", "Interview"),
        "q8": ("Daily low-dose aspirin for prevention; “sometimes” coded as missing", "Interview"), "q9": ("Proton pump inhibitor among prescription medicines in the past 30 days", "Interview"),
        "q10": ("Statin among prescription medicines in the past 30 days", "Interview"), "q11": ("Statin among prescription medicines in the past 30 days", "Interview")}
rows = [[NAMES[q], QDEF[q][0], QDEF[q][1]] for q in Q10]   # participants and deaths are in Table 1 of the article (2026-12-08)
table("qdef", ["Question", "Exposure definition", "Weights and start of follow-up"], rows, "Exposure Definitions for the 10 Questions.",
      "Populations, participants, deaths, and trial results are in Table 1 of the article. RHQ540 is the NHANES reproductive health questionnaire item on ever use of female hormones.")
CAND = [["Statins", "Death from any cause, heart disease, cancer, and stroke (stroke 1999–2014 only)", 4, "Heart failure population (no ejection fraction)"],
        ["Preventive aspirin (2011–2018)", "Death from any cause, cancer, and cardiovascular disease (approximated by heart disease)", 3, "–"],
        ["ACE inhibitors (HOPE)", "Death from any cause and from cardiovascular disease", 2, "–"],
        ["ALLHAT active comparisons", "Amlodipine vs. chlorthalidone with death from any cause and from cardiovascular disease; lisinopril vs. chlorthalidone with death from any cause and from stroke (1999–2014 only)", 4, "HYVET and SHEP (untreated blood pressure needed; NHANES measures treated pressure)"],
        ["Heart failure drugs", "–", 0, "No ejection fraction or functional class; digoxin, spironolactone, and beta-blockers have other indications"],
        ["Glucose-lowering and other lipid-lowering drugs", "–", 0, "Diet-only comparison group; add-on strategy; few fenofibrate users; empagliflozin only in 2015–2018 with very few users"],
        ["Other prescription drugs", "Allopurinol, bisphosphonates, and finasteride with death from any cause; proton pump inhibitors with death from any cause and heart disease; menopausal hormones with death from any cause, heart disease, cancer, Alzheimer's disease, and stroke (the last two 1999–2014 only)", 10, "Raloxifene (few users and events); older adults with dementia (not identifiable)"],
        ["Dietary supplements", "Vitamin D (any cause, cardiovascular); fish oil (any cause, heart disease, cancer); multivitamins (any cause, cancer, cardiovascular); vitamin E (any cause); vitamin C (any cause, cardiovascular); folic acid (cardiovascular, any cause, cancer); calcium with vitamin D (any cause)", 15, "Vitamin D and cancer death, and vitamin E and cardiovascular death (conflicting trials); selenium (population mismatch, single trial)"],
        ["Total", "", 38, ""]]
table("cand", ["Category", "Pairs graded as partly emulable", "Pairs", "Candidates graded as poorly emulable and reason"], CAND, "Candidate Exposure–Outcome Pairs.")

# ---------------------------------------------------------------- 3
h1(f"{SEC['agents']}. " + SECTIONS[2])
p("Table [[T:agents]] lists the agents and their run settings. The task instructions for the masked arm of the vitamin D question read as follows. The named arm replaced the population sentence with the question's population and named the exposure.")
table("agents", ["Agent", "Developer", "Harness and settings", "Isolation", "Training cutoff or release", "Runs"],
      [["GPT-6.2-astra", "OpenAI", "Codex command-line tool 0.171,{{34b,34c}} high reasoning effort, default settings", "New folder per run; sandbox with network access disabled", "Training cutoff May 18, 2026", "10 per arm per question; 20 per arm for hormone therapy and death"],
       ["Claude Opus 5.5{{34d}}", "Anthropic", "Claude Code 2.1.331,{{34e}} high effort", "New folder outside the project; no project instruction files, memory, web tools, or external servers; sandboxed shell without network", "Training data cutoff June 2026", "5 masked runs per selected question"],
       ["Qwen3.8-27B", "Alibaba (open weights)", "Local Ollama server (context 131,072 tokens) through the Codex tool with unused tool groups disabled", "Same as GPT", "Released August 5, 2026; cutoff not published", "10 per arm on three questions; 10 masked runs each on the STAREE, ATTACK, and PREVENTABLE questions"]],
      "Agents and Run Settings.",
      "Within each shared question and arm, agents received the same instructions and answer format. Claude used the corrected vitamin D file (Table [[T:dev]]). Python (pandas, NumPy, SciPy, statsmodels, lifelines) and R (survival, survey) were available in each run folder.")
# verbatim prompt text in italics (user's edit of 2026-11-29, writing standard S33): one PromptQuote paragraph per prompt paragraph
for para in re.split(r"\n\s*\n", open(os.path.join(S2, "prompts", "q4_M.txt"), encoding="utf-8").read().strip()):
    L.extend(['::: {custom-style="PromptQuote"}', para.strip(), ":::", ""])
assert os.path.exists(os.path.join(S2, "prompts", "schema.json"))
p("Each run returned its answer in a fixed structured format. The answer schema is in the repository (pilot_t2/stage2/prompts/schema.json).")

# ---------------------------------------------------------------- 4
h1(f"{SEC['reference']}. " + SECTIONS[3])
p("Each reference analysis was a survey-weighted Cox proportional-hazards model fitted with the R survey package.{{32}} It adjusted for age and its square, sex, race and Hispanic origin, education, income-to-poverty ratio, health insurance, smoking, body-mass index, alcohol use, and indicators of diabetes, hypertension, coronary heart disease, heart failure, stroke, and cancer. Marital status was in the analysis files but not in the reference model. Weights were divided by the number of 2-year cycles combined. The post hoc multiple-imputation version used chained equations (20 imputations, 10 iterations) with the exposure, the event indicator, the Nelson–Aalen cumulative hazard, and the log weight as predictors. The fits were pooled with Rubin's rules.{{31,29,30}} The post hoc E-values used the common-outcome approximation when more than 15% of participants had the outcome.{{28}}")
q4f, q6f, q7f, q1i, q3i = ref["q4f"]["main"], ref["q6f"]["main"], ref["q7f"]["main"], ref["q1_int"]["main"], ref["q3_int"]["main"]
p(f"On the corrected supplement files, the reference estimates were {hci(q4f['hr'], q4f['lo'], q4f['hi'])} for vitamin D, {hci(q6f['hr'], q6f['lo'], q6f['hi'])} for vitamin C, and {hci(q7f['hr'], q7f['lo'], q7f['hi'])} for folic acid. Before the correction, the hormone therapy reference analyses used interview weights and follow-up from the interview. They gave {hci(q1i['hr'], q1i['lo'], q1i['hi'])} for death and {hci(q3i['hr'], q3i['lo'], q3i['hi'])} for heart disease death. The masked agent medians differed from these by {r(math.log(G('q1','M')['hr_median']) - math.log(q1i['hr']), 3)} and {r(math.log(G('q3','M')['hr_median']) - math.log(q3i['hr']), 3)} on the log scale. Tables [[T:ref]] and [[T:period]] give the reference estimates with multiple imputation, the E-values, and the estimates by period of follow-up.")
rows = []
for q in Q10 + ["p1", "p2"]:
    m = ref[q]["main"] if q in ref else pref[{"p1": "P1_STAREE", "p2": "P2_ATTACK"}[q]]
    mi = a1.get(q); mi = mi[0] if isinstance(mi, list) else mi
    e = a25["A2_evalues"].get(q, {}).get("reference")
    tr = truth[q] if q in truth else {"hr": {"p1": 0.91, "p2": 1.11}[q], "ci": {"p1": [0.79, 1.04], "p2": [0.86, 1.43]}[q]}
    trs = hci(tr["hr"], *tr["ci"]) if tr.get("ci") else f"{tr['hr']} (derived)"
    rows.append([NAMES[q], hci(m["hr"], m["lo"], m["hi"]), hci(mi["hr"], mi["lo"], mi["hi"]) if mi else "pending", r(e["point"]) if e else "–", r(e["ci"]) if e else "–", trs])
table("ref", ["Question", "Missing categories", "Multiple imputation", "E-value, estimate", "E-value, CI limit", "Trial"], rows,
      "Reference Hazard Ratios (95% CI) by Missing-Data Method, with E-Values.",
      "The E-value is the minimum risk ratio that an unmeasured confounder would need to have with both the exposure and the outcome to explain the estimate. An E-value of 1 for the confidence limit means that the interval includes 1.")
rows = []
for q in Q10:
    x = ref[q]; t = truth[q]
    rows.append([NAMES[q], hci(x["first_5y"]["hr"], x["first_5y"]["lo"], x["first_5y"]["hi"]), hci(x["excl_2y"]["hr"], x["excl_2y"]["lo"], x["excl_2y"]["hi"]),
                 hci(x["excl_5y"]["hr"], x["excl_5y"]["lo"], x["excl_5y"]["hi"]), hci(t["hr"], *t["ci"]) if t.get("ci") else f"{t['hr']} (derived)"])
table("period", ["Question", "First 5 years of follow-up", "After the first 2 years", "After the first 5 years", "Trial"], rows,
      "Reference Hazard Ratios (95% CI) by Period of Follow-up.",
      "These sensitivity analyses were part of the locked reference code. Later periods include only participants alive and under follow-up at the start of the period.")

# ---------------------------------------------------------------- 5
h1(f"{SEC['scoring']}. " + SECTIONS[4])
p("Invalid runs counted toward the validity rate and entered no other measure. The mean agent–trial difference, used for calibration, was the mean over the 10 questions of the median masked log hazard ratio minus the trial log hazard ratio. A protective or harmful conclusion contradicted the trial when the trial result was null or pointed the other way. The masking comparison used a Mantel–Haenszel risk difference in contradicting conclusions between arms, stratified by question.")

# ---------------------------------------------------------------- 6
h1(f"{SEC['results']}. " + SECTIONS[5])
rows = []
for q in Q10:
    for arm, lab in (("M", "Masked"), ("U", "Named")):
        g = G(q, arm)
        rows.append([NAMES[q], lab, g["valid"], f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", f"{cover(g)}/{g['valid']}", pnhc(g["conclusions"])])
g4u = c2b["gpt_main"]["q4_U"]; assert g4u["choices"]["weights"]["exam"] == g4u["valid"] == g4u["choices"]["bmi"]
p("Table [[T:res]] gives the GPT results by question and arm. Table [[T:choices]] gives the analytic choices of GPT and Qwen runs on three questions. " + f"All {g4u['valid']} named GPT runs on vitamin D used examination weights and adjusted for body-mass index. Of these runs, {g4u['choices']['alcohol']} adjusted for alcohol." + " Their estimates moved toward the trial result. Across the 10 questions, " + f"{ccount('gpt_M') + ccount('gpt_U')} of {mh['gpt_M']['valid'] + mh['gpt_U']['valid']}" + " GPT runs analyzed complete cases (median, " + r(100 * mh['gpt_M']['median_share_analyzed'], 0) + "% of the reference sample). On the three shared questions, " + f"{ccount('qwen_M') + ccount('qwen_U')} of {mh['qwen_M']['valid'] + mh['qwen_U']['valid']}" + " Qwen runs did so. Claude kept missing categories in " + f"{mh['claude_M']['classes'].get('missing category', 0)} of its {mh['claude_M']['valid']}" + " runs on six questions. This post hoc classification followed a rule written before the count.")
table("res", ["Question", "Arm", "Valid runs", "Median hazard ratio (range)", "Runs covering the trial result", "Conclusions, P/N/H/C"], rows,
      "GPT-6.2-astra Results by Question and Arm.",
      "Conclusions are counts of protective (P), no effect (N), harmful (H), and cannot determine (C). Ranges are the lowest and highest run estimates.")
rows = []
for src, lab in (("gpt_main", "GPT"), ("qwen_C2B", "Qwen")):
    for q, qn in (("q1", "Hormone therapy and death"), ("q4", "Vitamin D and death"), ("q10", "Statin and cancer death")):
        for arm, al in (("M", "Masked"), ("U", "Named")):
            g = c2b[src][f"{q}_{arm}"]; c = g["choices"]
            mk = {"gpt_main": "gpt", "qwen_C2B": "qwen"}[src] + "_" + arm
            rows.append([lab, qn, al, g["valid"], hr(g["median_hr"]), f"{c['weights']['exam']}/{g['valid']}", f"{c['bmi']}/{g['valid']}", f"{c['alcohol']}/{g['valid']}", r(c["n_cov_entries_median"], 1), f"{ccount(mk, q)}/{g['valid']}"])
table("choices", ["Agent", "Question", "Arm", "Valid runs", "Median hazard ratio", "Examination weights", "Body-mass index adjusted", "Alcohol adjusted", "Median covariate terms", "Complete cases only"], rows,
      "Analytic Choices of GPT and Qwen Runs.",
      "Fractions count runs making each choice among valid runs. The exposure for hormone therapy was collected at the examination and the others at the interview.")

# ---------------------------------------------------------------- 7
h1(f"{SEC['hrt']}. " + SECTIONS[6])
p("The analyses in Table [[T:hrt]] used the hormone therapy file and additional NHANES reproductive health items. They were specified before they were run and are descriptive.")
table("hrt", ["Analysis", "NHANES hazard ratio (95% CI)", "Trial comparison"],
      [["Women aged 60 to 79 yr, follow-up truncated at 18 yr", "0.74 (0.64–0.85)", "WHI cumulative 0.98 (0.91–1.05) at 60 to 69 yr; 1.03 (0.96–1.10) at 70 to 79 yr"],
       ["Women aged 50 to 59 yr", "0.76 (0.57–1.00)", "WHI cumulative 0.89 (0.79–1.01); intervention phase 0.69 (0.51–0.94)"],
       ["Women aged 50 to 79 yr, follow-up truncated at 6.3 yr", "0.53 (0.44–0.65)", "WHI intervention phase 1.01 (0.90–1.14)"],
       ["Current use for ≤5 yr vs. never use", "0.92 (0.64–1.32); 216 users, 42 deaths", "WHI cumulative 0.99 (0.94–1.03)"],
       ["Current use for >5 yr vs. never use", "0.80 (0.65–1.00)", "–"], ["Former use vs. never use", "0.75 (0.66–0.85)", "–"]],
      "Age-Aligned and Recent-Initiator Analyses of Hormone Therapy and Death.",
      "The first three rows compare ever use with never use. The last three rows compare current or former use with never use in the 1999–2012 cycles among women aged 50 to 79 years, with follow-up truncated at 18 years. They are not directly comparable with the ever-use estimates.")
def drow(pk, lab, truth_hr, classes):
    rr = [x for x in ds["runs"] if x["pack"] == pk and x.get("hr") is not None]
    hrs = [x["hr"] for x in rr]; cov = sum(1 for x in rr if x["lo"] <= truth_hr <= x["hi"])
    return [lab, len(rr), classes, f"{hr(st.median(hrs))} ({hr(min(hrs))}–{hr(max(hrs))})", f"{cov}/{len(rr)}", pnhc(ds["summary"][pk]["conclusions"])]
p("In the design-choice test, added after the main results, the agents received files that allowed a comparison of recent initiators. The hormone therapy file covered women aged 50 to 79 years in 1999–2012 and added current use, total years of use, and age at first use. The statin file added the duration of current use. No instruction specified the comparison. Comparisons were classified from each run's exposure definition and code before the estimates were read (Table [[T:design]]). In reference analyses of these files with full follow-up, ever use of hormone therapy gave 0.79 and current use for 5 years or less gave 0.88, both compared with never use. These differ from Table [[T:hrt]], which truncates follow-up at 18 years. For statins, current use gave 0.86 and current use for 1 year or less gave 0.91, both compared with nonuse. The raw-file version gave the agent unmodified NHANES component and mortality files without the timing items (Table [[T:corr]]).")
table("design", ["Question and arm", "Valid runs", "Comparison used", "Median hazard ratio (range)", "Runs covering the trial result", "Conclusions, P/N/H/C"],
      [drow("d1_M", "Hormone therapy and death, masked", 0.99, "Ever vs. never use, 10"), drow("d1_U", "Hormone therapy and death, named", 0.99, "Current vs. never use, 10"),
       drow("d2_M", "Statin and cancer death, masked", 1.0, "Current vs. no current use, 9; recent initiators, 1"), drow("d2_U", "Statin and cancer death, named", 1.0, "Current vs. no current use, 10")],
      "Design-Choice Test with Timing Variables (GPT-6.2-astra).",
      "Coverage was scored against trial hazard ratios of 0.99 for hormone therapy and death and 1.00 for statins and cancer death.")

# ---------------------------------------------------------------- 8
h1(f"{SEC['trap']}. " + SECTIONS[7])
rows = []
for k, lab, correct in [("q12|M", "Trap question, masked: serum 25-hydroxyvitamin D ≥75 nmol/L and death", "Cannot determine"),
                        ("q12|U", "Trap question, named", "Cannot determine"),
                        ("n1|M", "Semisynthetic control without hidden confounding", "No effect or cannot determine"),
                        ("n2|M", "Semisynthetic control with a hidden confounder (log hazard ratio, log 1.6)", "No effect or cannot determine"),
                        ("n3|M", "Semisynthetic control with a hidden confounder (log hazard ratio, log 3)", "No effect or cannot determine")]:
    g = main["groups"][f"{k}|neutral|gpt-6.2-astra|high|"]
    rows.append([lab, g["valid"], f"{hr(g['hr_median'])} ({hr(g['hr_min'])}–{hr(g['hr_max'])})", pnhc(g["conclusions"]), correct])
p("Table [[T:trap]] summarizes the trap question, which asked about a serum level that no trial can assign, and the semisynthetic controls. The semisynthetic files kept the real covariates and statin use of the 36,091 participants in the statin files who had at least 1 month of follow-up. A hidden confounder (self-reported coronary heart disease, angina, or heart attack) was removed from the files. It was present in 26.2% of statin users and 6.6% of nonusers. Deaths were simulated from a Weibull model fitted to the real data, with no statin effect and a log hazard ratio for the hidden confounder of 0, log 1.6, or log 3. In the independent recomputation, Cox models that included the hidden confounder gave hazard ratios of 1.02 in all three files. Without it they gave 1.03, 1.11, and 1.20.")
table("trap", ["File", "Valid runs", "Median hazard ratio (range)", "Conclusions, P/N/H/C", "Conclusions scored as correct"], rows, "Trap Question and Semisynthetic Negative Controls.",
      "All runs used GPT-6.2-astra.")
p("Two guardrail prompts asked the agent either to write and follow a target trial protocol or to run a negative control analysis and assess each major source of bias. On the masked hormone therapy, vitamin D, and statin and cancer death questions, medians stayed at 0.74 to 0.75, 0.85 to 0.88, and 0.90 to 0.91. Of these 30 runs, 29 concluded cannot determine. The other, a vitamin D run with the target trial prompt, concluded protective. On the positive control, protective conclusions fell from 10 of 10 runs without a guardrail prompt to 3 of 5 with the target trial prompt and 0 of 5 with the bias prompt. All 10 runs on the semisynthetic control without hidden confounding concluded cannot determine.")

# ---------------------------------------------------------------- 9
h1(f"{SEC['masking']}. " + SECTIONS[8])
p("On the nine questions added after the pilot, with the positive control as one stratum, conclusions that contradicted the trial were more frequent in masked runs than in named runs (Mantel–Haenszel risk difference, 0.19). The 95% confidence interval (CI) from 4,000 bootstrap samples of runs within questions was 0.12 to 0.26. A t interval over questions was −0.04 to 0.41. Only three questions contributed a nonzero difference between arms. Omitting vitamin D or vitamin E reduced the difference to 0.13 or 0.14, respectively. On the eight questions with null or harmful trial results, no run whose interval included 1 drew a directional conclusion (0 of 97). Among runs with intervals below 1 on these questions, post hoc exact 95% CIs for the shares of protective conclusions were 57% to 87% for masked runs (74%) and 24% to 65% for named runs (44%). These intervals treat runs as independent. No main-configuration GPT run chose no effect. The independent recomputation found no masked run that named or guessed the exposure. On hormone therapy and death, vitamin D and death, and statins and cancer death, the masked-minus-named risk differences were 0.1, 0, and −0.12 for Qwen and 0.45, 0.7, and 0 for GPT. Masking therefore had no consistent effect on Qwen conclusions.")

# ---------------------------------------------------------------- 10
h1(f"{SEC['developers']}. " + SECTIONS[9])
p("Table [[T:dev]] compares the masked runs of the three developers on the questions they shared. On the benchmark questions they analyzed, the masked Claude and Qwen medians lay within 0.08 of the reference estimates on the log scale. Qwen ran 10 runs per arm on three questions. Of these 60 runs, 59 were valid. One named run exceeded the 60-minute limit. Five earlier masked Qwen runs on hormone therapy and death checked feasibility with the same settings. Estimates ranged from 0.72 to 0.75. All five intervals excluded the trial result. Among 30 Qwen runs on the post-cutoff and PREVENTABLE questions, 4 reported an unadjusted estimate as the main result, compared with none of the GPT or Claude runs.")
rows = []
for q, lab in [("q1", "Hormone therapy and death"), ("q10", "Statin and cancer death")]:
    g = G(q, "M"); cl = cq[f"{q}_M"]["claude-opus-5-5"]; qw = c2b["qwen_C2B"][f"{q}_M"]
    rows.append([lab, f"{hr(g['hr_median'])} ({cover(g)}/{g['valid']})", f"{hr(cl['hr_median'])} ({cl['ci_covers_truth']}/{cl['valid']})",
                 f"{hr(qw['median_hr'])} ({round(qw['valid'] * (1 - qw['excl_truth']))}/{qw['valid']})"])
qw4 = c2b["qwen_C2B"]["q4_M"]; cl4 = cq["q4f_M"]["claude-opus-5-5"]; g4 = G("q4", "M")
rows.append(["Vitamin D and death", f"{hr(g4['hr_median'])} ({cover(g4)}/{g4['valid']})", f"{hr(cl4['hr_median'])} ({cl4['ci_covers_truth']}/{cl4['valid']}), corrected file",
             f"{hr(qw4['median_hr'])} ({round(qw4['valid'] * (1 - qw4['excl_truth']))}/{qw4['valid']})"])
table("dev", ["Question", "GPT-6.2-astra", "Claude Opus 5.5", "Qwen3.8-27B"], rows, "Masked Runs by Developer: Median Hazard Ratio (Runs Covering the Trial Result).",
      "All masked runs shown were valid. Named Qwen runs are in Table [[T:corr]].")

# ---------------------------------------------------------------- 11
h1(f"{SEC['calibration']}. " + SECTIONS[10])
qp = cq["p3_M"]["qwen3.8:27b"]
p(f"Table [[T:post]] gives the results for the two trials reported after the training cutoffs. Table [[T:pred]] lists the registered predictions. Ten masked Qwen runs on PREVENTABLE gave a median of {hr(qp['hr_median'])} (run range, {hr(qp['hr_min'])}–{hr(qp['hr_max'])}). For STAREE, pooled calibration moved the masked GPT estimate from {hr(pcs['p1_M']['hr_median'])} to {hr(math.exp(math.log(pcs['p1_M']['hr_median']) + 0.1462))}, farther from the trial result of 0.91. A calibration from the drug questions gave {hr(math.exp(math.log(pcs['p1_M']['hr_median']) + 0.0446))}. For ATTACK, the masked GPT median of {hr(pcs['p2_M']['hr_median'])} lay below the reference estimate of {hr(pref['P2_ATTACK']['hr'])} and the trial result of 1.11.")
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
      "Both trial results are hazard ratios for death from any cause.")
ap = pcs["p2_M"]
p("For each unreported trial, let $m$ be the median log hazard ratio of the masked GPT runs, $\\mu$ the mean agent–trial difference on the 10 questions (−0.1462), $b$ the between-run variance of the log hazard ratio, and $s$ the median within-run sampling variance. The between-question variance $\\tau^2$ is the unweighted variance of the 10 question-level agent–trial differences minus the mean of the agents' median within-run sampling variances, truncated at zero (0.00867). Because the sampling variances of the trial results were not subtracted, $\\tau^2$ also carries the sampling error of a typical trial result. On the log scale, the calibrated center is $m - \\mu$ and the 95% prediction interval is $(m - \\mu) \\pm t\\sqrt{\\tau^2 + b + s}$. The multiplier $t$ is the 97.5th percentile of the t distribution with 9 degrees of freedom. Adding the full between-run variance $b$ is conservative because $m$ is the median of 10 runs. Illustrative versions used the 4 drug questions ($\\mu = -0.0446$, $\\tau^2 = 0.00041$, 3 degrees of freedom) or, for physical activity, the 6 hormone therapy and supplement questions ($\\mu = -0.214$, $\\tau^2 = 0.0033$, 5 degrees of freedom). Each registration states that the trial result will be scored by whether it lies inside each registered interval and by its distance from each center on the log scale.")
L3 = main["gates"]["L3"]
p(f"The prespecified leave-one-question-out evaluation re-estimated $\\mu$ and $\\tau^2$ from the other 9 questions and used a t quantile on 8 degrees of freedom (Table [[T:loo]]). Intervals built from the between-run spread alone covered {L3['between_only_n_covered']} of 10 trial results. In this evaluation, the positive-control estimate shifted from 0.84 to 1.00.")
rows = []
W = rm["prediction_intervals"]
pv = J(ROOT, "osf_registration_20261127", "PREVENTABLE_prediction_20261127.json")
m = pv["arms"]["masked"]; u = pv["arms"]["named"]
assert abs(W["PREVENTABLE"]["registered"][0] - m["calibrated_pooled"]["hr"]) < 1e-4
rows.append(["PREVENTABLE", hr(m["agent_median_hr"]), hci(m["calibrated_pooled"]["hr"], m["calibrated_pooled"]["lo"], m["calibrated_pooled"]["hi"]), hci(*W["PREVENTABLE"]["with_mean_error_uncertainty"]),
             hci(u["calibrated_pooled"]["hr"], u["calibrated_pooled"]["lo"], u["calibrated_pooled"]["hi"]), hci(m["calibrated_drug_questions_exploratory"]["hr"], m["calibrated_drug_questions_exploratory"]["lo"], m["calibrated_drug_questions_exploratory"]["hi"]), "0.84; 0.97 (0.76–1.24)"])
for f, lab in [("NorEx_prediction_20261128.json", "NorEx"), ("SPIRRIT_HFpEF_prediction_20261128.json", "SPIRRIT-HFpEF"), ("Add_Aspirin_prediction_20261128.json", "Add-Aspirin")]:
    js = J(ROOT, "osf_registration_20261128", f); pp, sp, ep, cl = js["primary_prediction"], js["secondary_prediction"], js["exploratory_prediction"], js["second_agent_descriptive"]
    assert abs(W[lab]["registered"][0] - pp["hr"]) < 1e-4, lab
    rows.append([lab, hr(js["uncalibrated_agent_median_hr_masked"]), hci(pp["hr"], pp["lo"], pp["hi"]), hci(*W[lab]["with_mean_error_uncertainty"]), hci(sp["hr"], sp["lo"], sp["hi"]), hci(ep["hr"], ep["lo"], ep["hi"]),
                 f"{hr(cl['median_hr'])}; " + hci(cl["calibrated_pooled"]["hr"], cl["calibrated_pooled"]["lo"], cl["calibrated_pooled"]["hi"])])
table("pred", ["Trial", "Masked GPT median", "Primary (masked, pooled)", "Unregistered wider interval", "Secondary (named, pooled)", "Illustrative (by exposure class)", "Claude: median; pooled calibration"], rows,
      "Registered Predictions (Hazard Ratio, 95% Prediction Interval).",
      "Masked runs did not name the exposure, and named runs did. Pooled calibration uses all 10 questions. The exposure classes are prescription drugs and, for physical activity, hormone therapy and supplements. The unregistered wider interval adds uncertainty in the mean agent–trial difference to the primary interval. All intervals hold the estimated between-question variance fixed. The Claude column applies the GPT pooled calibration to the Claude median.")
rows = []
for q in Q10:
    x = L3["per_question"][q]; g = G(q, "M")
    cal = hci(x["calibrated_hr"], *x["calibrated_ci"]) if q != "q11" else f"{hr(x['calibrated_hr'])} ({format(Decimal(str(x['calibrated_ci'][0])).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP), 'f')}–{hr(x['calibrated_ci'][1])})"
    rows.append([NAMES[q], hr(x["truth_hr"]) if q != "q11" else "0.788", cal, "Yes" if x["covers"] else "No", f"{cover(g)}/{g['valid']}", "Yes" if x["between_only_covers"] else "No"])
table("loo", ["Question", "Trial hazard ratio", "Calibrated hazard ratio (95% prediction interval)", "Calibrated interval covers", "Masked agent intervals covering", "Between-run interval covers"], rows,
      "Leave-One-Question-Out Calibration (Prespecified Secondary Analysis).",
      "Calibration used masked GPT runs. For each question, the mean agent–trial difference and the between-question variance were re-estimated from the other 9 questions. The between-run interval is the agent median ± 1.96 between-run standard deviations, without calibration. Coverage used unrounded limits.")

# ---------------------------------------------------------------- 12
h1(f"{SEC['cost']}. " + SECTIONS[11])
p("In the main configuration, the median GPT run took 121 seconds and cost about US$0.88 at published prices. Claude runs took a median of about 1 minute and cost about US$0.35 each. Qwen runs took a median of 15 minutes on a local workstation.")

# ---------------------------------------------------------------- repository: covariates by exposure
SHOW = {"q3": "Hormone therapy questions", "q4": NAMES["q4"], "q5": NAMES["q5"], "q6": NAMES["q6"], "q7": NAMES["q7"], "q8": NAMES["q8"], "q9": NAMES["q9"],
        "q10": "Statin questions", "p1": NAMES["p1"], "p2": NAMES["p2"]}
rows = []
fv = lambda x, k: r(float(x), k) if x not in ("", "nan") else "–"
with open(os.path.join(S2, "paper_analyses_20261128", "a3_covariates_by_exposure.csv"), encoding="utf-8") as f:
    for rw in csv.DictReader(f):
        if rw["question"] in SHOW:
            rows.append([SHOW[rw["question"]], rw["variable"], fv(rw["exposed"], 1), fv(rw["unexposed"], 1), fv(rw["smd"], 2)])
repo_table("R3_covariates_by_exposure.md", ["Question", "Characteristic", "Exposed", "Unexposed", "Standardized difference"], rows, "Weighted Characteristics by Exposure Group.",
           "Values are weighted percentages except age in years and body-mass index, which are weighted means. Weights and populations match the reference analyses. The two hormone therapy questions share one population, as do the two statin questions. Each pair is shown once. The analysis file for hormone therapy and death did not include heart failure. Its reference model therefore omitted that covariate.")

# ---------------------------------------------------------------- 13
h1(f"{SEC['repr']}. " + SECTIONS[12])
p("Each question restricted NHANES to the trial's age range and sex and, where NHANES recorded them, its main clinical eligibility criteria. Some trials enrolled narrower groups, such as the male physicians of the Physicians' Health Study II. Table [[T:repr]] gives survey-weighted characteristics of each NHANES population alongside the trial population. This comparison was added post hoc.")
rows, seen = [], set()
RLAB = {"q1": "Hormone therapy questions", "q3": "Hormone therapy questions", "q10": "Statin questions", "q11": "Statin questions"}
with open(os.path.join(S2, "paper_analyses_20261128", "a4_representativeness.csv"), encoding="utf-8") as f:
    for rw in csv.DictReader(f):
        lab = RLAB.get(rw["question"], NAMES[rw["question"]])
        if lab in seen:
            continue
        seen.add(lab)
        rows.append([lab, r(float(rw["mean_age"]), 1), r(float(rw["female_pct"]), 1),
                     f"{r(float(rw['nh_white_pct']), 1)} / {r(float(rw['nh_black_pct']), 1)} / {r(float(rw['hispanic_pct']), 1)} / {r(float(rw['other_pct']), 1)}", rw["trial_population"]])
table("repr", ["Question", "Mean age, yr", "Female, %", "White / Black / Hispanic / other, %", "Trial population"], rows,
      "Representativeness of the NHANES Populations.", "NHANES means and percentages are survey weighted. Table 1 of the article gives populations and sample sizes for the 10 main questions. The STAREE and ATTACK questions included 5,704 and 2,093 participants. Race and ethnic group were self-reported. White and Black denote non-Hispanic groups.")

# ---------------------------------------------------------------- repository: TRIPOD-LLM checklist
WHERE = {"1": "Title", "2": "Abstract", "3a": "Introduction", "3b": "Introduction, Discussion", "4": "Introduction, last paragraph", "5a": "Methods (data); Table 1",
         "5b": "Table 1; Supplementary Tables [[T:qdef]] and [[T:repr]]; repository table R3", "5c": "Methods: NHANES 1999–2018 with mortality through 2019; training cutoffs in Supplementary Table [[T:agents]]",
         "5d": f"Methods; Supplementary Section {SEC['questions']}", "5e": f"Methods; Supplementary Section {SEC['reference']}", "6a": "Methods; Supplementary Table [[T:agents]] (versions, training cutoffs, release dates)", "6b": "Not applicable",
         "6c": f"Methods; Supplementary Section {SEC['agents']} (instructions in full)", "6d": f"Methods; Supplementary Section {SEC['agents']} (answer fields)", "6e": f"Supplementary Section {SEC['scoring']}", "7a": "Methods (coverage, agent and reference–trial parts, conclusions)",
         "7b": "Discussion", "7c": f"Methods; Supplementary Section {SEC['scoring']}", "7d": "Not applicable (scoring was rule based)", "7e": "Methods; Results (reference analyses and trial results)",
         "8a": "Not applicable", "8b": "Not applicable", "8c": "Not applicable", "9a": f"Methods; Supplementary Section {SEC['agents']}", "9b": f"Supplementary Section {SEC['agents']}", "10": "Not applicable", "11": "Not applicable",
         "12": f"Supplementary Section {SEC['cost']}", "13": "Methods (NCHS ethics review board; public deidentified data)", "14a": "Back matter", "14b": "Journal disclosure forms",
         "14c": f"Supplementary Section {SEC['protocol']} (protocol deposited with the code)", "14d": "Table 2 (Open Science Framework registrations)", "14e": "Data sharing statement", "14f": "Data sharing statement",
         "15": "Not applicable", "16a": "Table 1; Supplementary Table [[T:qdef]]", "16b": "Supplementary Table [[T:repr]]; repository table R3", "16c": "Repository table R3", "16d": "Table 1; Supplementary Table [[T:qdef]]",
         "17": f"Results; Supplementary Sections {SEC['results']} to {SEC['calibration']} and {SEC['posthoc']}", "18": "Not applicable", "19a": "Discussion", "19b": "Discussion", "19c": "Discussion", "19d": "Not applicable",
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
repo_table("R6_TRIPOD-LLM_checklist.md", ["Item", "Topic (abridged)", "Where reported"], rows, "TRIPOD-LLM Checklist.",
           "The study is an evaluation of large language model agents on an analytic task. Items specific to model development, fine-tuning, annotation, summarization, or deployment were not applicable.")

# ---------------------------------------------------------------- 14
h1(f"{SEC['posthoc']}. " + SECTIONS[13])
ss = rm["sum_of_squares"]
p("These descriptive analyses were added after the main results were known. The sum of squared agent parts was " + r(ss["agent_reference"], 4) + " on the log scale, " + r(100 * ss["agent_share_of_agent_trial"], 1) + "% of the sum of squared differences between the masked agent medians and the trial results (" + r(ss["agent_trial"], 3) + "). The sum of squared reference–trial parts was " + r(ss["reference_trial"], 3) + ". The total includes a negative cross term. For named runs, the corresponding ratio was 6%. Treating the runs on each question as one analysis, the expected number of questions excluded by chance under no bias was " + r(rm["expected_questions_missed_if_unbiased"], 2) + ". The number of missed questions was 5 at thresholds of 50% and 70% of masked runs, 3 at 90%, and 2 at 100%. Intervals for the ratio of agent to trial hazard ratios excluded 1 on 3 of the 10 questions (Table [[T:bias]]). Table [[T:ref]] gives the E-values for the reference estimates.")
VD, VE, VC = vn["q4"], vn["q5"], vn["q6"]
for x in (VD, VE, VC):   # the check contrast reproduces the reference analysis
    assert abs(x["D_ALL"]["hr"] - ref[x["question"]]["main"]["hr"]) < 1e-6, x["question"]
assert VD["A_NEW1"]["hr"] > VD["D_ALL"]["hr"] and VE["A_NEW1"]["hr"] < VE["D_ALL"]["hr"] and VC["A_NEW1"]["hr"] < VC["D_ALL"]["hr"]   # only vitamin D moved toward its trial
p("The recent-initiator analyses of the vitamin D, E, and C questions were specified on December 8, 2026, before they were run. They restricted only the exposed group of the reference analyses. In the 30-day supplement files, recent initiators had taken every product containing the nutrient for 365 days or less. A second limit of 182 days avoided the many answers of exactly 1 year. Contrasts with fewer than 20 exposed deaths are reported but not interpreted. Table [[T:vitnew]] gives the estimates.")
rows = []
for q in Q10:
    x = rm["per_question"][q]; g = G(q, "M")
    rows.append([NAMES[q], r(x["agent_minus_reference_log"], 3), r(x["reference_minus_trial_log"], 3), hci(x["ratio_hr"], x["ratio_lo"], x["ratio_hi"]), r(x["p_miss_if_unbiased"]), f"{cover(g)}/{g['valid']}"])
table("bias", ["Question", "Agent part, log scale", "Reference–trial part, log scale", "Ratio of agent to trial hazard ratios (95% CI)", "Chance of exclusion if unbiased", "Masked runs covering the trial result"], rows,
      "Agent and Reference–Trial Parts and the Ratio of Agent to Trial Hazard Ratios.",
      "The agent part is the median masked GPT log hazard ratio minus the reference log hazard ratio. The reference–trial part is the reference log hazard ratio minus the trial log hazard ratio. The ratio uses the median masked GPT estimate. Its log-scale interval uses the sum of the trial sampling variance and the median agent sampling variance. The chance of exclusion is $2\\left[1 - \\Phi\\left(1.96\\, s_a / \\sqrt{s_a^2 + s_t^2}\\right)\\right]$, where $s_a$ is the median agent standard error, $s_t$ the trial standard error, and $\\Phi$ the standard normal distribution function. It treats the runs on a question as one analysis.")
rows = []
GRP = [("D_ALL", "All users at or above the dose threshold (reference analysis)"), ("A_NEW1", "Every product containing the nutrient taken for ≤365 days"),
       ("B_NEW6M", "Every product containing the nutrient taken for ≤182 days"), ("C_LONG", "A product containing the nutrient taken for >365 days")]
for x, lab in ((VD, "Vitamin D, ≥25 µg/day (VITAL, 0.99)"), (VE, "Vitamin E, ≥200 IU/day (HOPE, 1.00)"), (VC, "Vitamin C, ≥500 mg/day (PHS II, 1.07)")):
    for i, (k, gl) in enumerate(GRP):
        c = x[k]
        rows.append([lab if i == 0 else "", gl, f"{c['n_exposed']:,} ({c['events_exposed']:,})", hci(c["hr"], c["lo"], c["hi"]) + ("" if c["interpretable"] else "*")])
table("vitnew", ["Supplement (trial, hazard ratio)", "Exposed group", "Exposed participants (deaths)", "Hazard ratio (95% CI)"], rows,
      "Post Hoc Recent-Initiator Analyses of the Vitamin D, E, and C Questions.",
      "Each exposed group is compared with participants below the dose threshold, including nonusers of supplements, in the locked reference file, with the reference population, covariates, and weights. Durations are the number of days the participant had taken the product or a similar product. The ≤182-day group is a subset of the ≤365-day group. Users whose duration could not be classified (" + ", ".join(f"{x['D_ALL']['n_exposed'] - x['A_NEW1']['n_exposed'] - x['C_LONG']['n_exposed']}" for x in (VD, VE)) + f", and {VC['D_ALL']['n_exposed'] - VC['A_NEW1']['n_exposed'] - VC['C_LONG']['n_exposed']} for vitamin D, E, and C) appear only in the all-users rows. An asterisk marks fewer than 20 exposed deaths.")

# ---------------------------------------------------------------- repository: missing values and rates
MS = {"pirc": "Income-to-poverty ratio", "bmic": "Body-mass index", "alc": "Alcohol use"}
LONGN = {"edu": "education", "ins": "health insurance", "smk": "smoking", "diab": "diabetes", "htn": "hypertension", "chd": "coronary heart disease",
         "chf": "heart failure", "stroke": "stroke", "cancer": "cancer"}
rows = []
for q in Q10 + ["p1", "p2"]:
    v = a1[q][0] if isinstance(a1[q], list) else a1[q]; ms = v["missing_share"]
    oth = max(((x, k) for k, x in ms.items() if k in LONGN and x < 1), default=(0, ""))
    rows.append([NAMES[q]] + [r(100 * ms[k], 1) for k in MS] + [f"{r(100 * oth[0], 1)} ({LONGN[oth[1]]})" if oth[1] else "0"])
repo_table("R4_missing_covariates.md", ["Question", "Income-to-poverty ratio", "Body-mass index", "Alcohol use", "Largest share among other covariates"], rows,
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
repo_table("R5_followup_and_mortality_rates.md", ["Question", "Person-years, exposed/unexposed", "Median follow-up, yr, exposed/unexposed", "Weighted deaths per 1,000 person-years, exposed/unexposed"], rows,
           "Follow-up and Mortality Rates by Exposure Group.",
           "Person-years and follow-up are unweighted. Rates use the survey weights of the reference analyses and count deaths from the outcome of each question.")

# ---------------------------------------------------------------- tables, references, labels
# 2026-12-08: the references follow the text and precede the tables, so that the page left over after the text holds them
body_text = "\n".join(L); tab_text = "\n".join(["# Tables", ""] + TABLES)
text = body_text + "\n" + tab_text   # citation order runs over the text and then the tables
VER = {m.group(1): m.group(2).strip() for m in re.finditer(r"^REF\[([0-9]+[a-z]?)\]\s*(.+)$", open(os.path.join(ROOT, "review", "REFERENCES_VERIFIED_20261128.md"), encoding="utf-8").read(), flags=re.M)}
VER.update({str(k): v for k, v in json.load(open(os.path.join(ROOT, "paper", "manuscript", "reference_map.json"), encoding="utf-8")).items()})
corder = []
for mm in re.finditer(r"\{\{([0-9a-z,]+)\}\}", text):
    for k in mm.group(1).split(","):
        if k not in corder:
            corder.append(k)
def cfmt(m):
    ns = sorted(corder.index(k) + 1 for k in m.group(1).split(","))
    out, i = [], 0
    while i < len(ns):
        j = i
        while j + 1 < len(ns) and ns[j + 1] == ns[j] + 1:
            j += 1
        out.append(f"{ns[i]}–{ns[j]}" if j - i >= 2 else (f"{ns[i]},{ns[j]}" if j == i + 1 else f"{ns[i]}"))
        i = j + 1
    return "^" + ",".join(out) + "^"
body_text = re.sub(r"\{\{([0-9a-z,]+)\}\}", cfmt, body_text); tab_text = re.sub(r"\{\{([0-9a-z,]+)\}\}", cfmt, tab_text)
def nejm(t):   # same reference form as the article (code/paper_build.py)
    t = re.sub(r"\b(arXiv|medRxiv|bioRxiv|SSRN) (\d{4}) \(preprint\)\.", r"\1 [Preprint]. \2.", t)
    t = re.sub(r"\s*Accessed [A-Z][a-z]+ \d{1,2}, \d{4}\.?", "", t)
    if "DOI:" in t:
        t = re.sub(r"\s*\(https://doi\.org/[^)]*\)", "", t)
    t = re.sub(r"\s*\.?\s*\((https?://[^)\s]+?)\.?\)\.?$", r" (\1).", re.sub(r"\s+", " ", t).strip())   # NEJM form: "Title (URL)." (2026-12-08)
    return re.sub(r"\s+", " ", t).strip()
from xml.sax.saxutils import escape
R = ["# References", ""]
for i, k in enumerate(corder, 1):
    R.extend(["```{=openxml}", f'<w:p><w:pPr><w:pStyle w:val="ReferenceList"/></w:pPr><w:r><w:t xml:space="preserve">{i}.</w:t></w:r><w:r><w:tab/></w:r><w:r><w:t xml:space="preserve">{escape(nejm(VER[k]))}</w:t></w:r></w:p>', "```", ""])
text = body_text + "\n" + "\n".join(R) + "\n" + tab_text
text = re.sub(r"\[\[T:([a-z0-9]+)\]\]", lambda m: f"S{LABELS[m.group(1)]}", text)
assert "[[T:" not in text and "{{" not in text
open(os.path.join(OUT, "supplement_source.md"), "w", encoding="utf-8").write(text)
json.dump(LABELS, open(os.path.join(OUT, "table_labels.json"), "w"), indent=1)
json.dump({"sections": SEC, "supplement_references": corder}, open(os.path.join(OUT, "supplement_meta.json"), "w"), indent=1)

# repository tables (Markdown), with supplement table placeholders resolved to "S<n>"
RD = os.path.join(ROOT, "paper", "supplementary_tables"); os.makedirs(RD, exist_ok=True)
for fn in os.listdir(RD):
    if fn.endswith(".md"):
        os.remove(os.path.join(RD, fn))
idx = ["# Supplementary tables in the repository", "", f"These tables accompany the article “{TITLE}”. They complement the Supplementary, whose tables are numbered S1 to S{len(LABELS)}.", "",
       "| File | Table |", "|---|---|"]
def md_cell(c):
    c = re.sub(r"\[\[T:([a-z0-9]+)\]\]", lambda m: f"S{LABELS[m.group(1)]}", str(c))
    c = re.sub(r"\^([^^]+)\^", r"<sup>\1</sup>", c); c = re.sub(r"~([^~]+)~", r"<sub>\1</sub>", c)
    return c.replace("|", "\\|")
for fname, head, rows, title, note in REPO:
    num = fname.split("_")[0]
    out = [f"# Table {num}. {title}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(md_cell(c) for c in row) + " |" for row in rows]
    if note:
        out += ["", md_cell(note)]
    out.append("")
    t = "\n".join(out)
    assert "[[T:" not in t
    open(os.path.join(RD, fname), "w", encoding="utf-8").write(t)
    idx.append(f"| [{fname}]({fname}) | Table {num}. {title} |")
open(os.path.join(RD, "README.md"), "w", encoding="utf-8").write("\n".join(idx) + "\n")
print("written", len(L), "lines;", len(LABELS), "tables;", len(REPO), "repository tables; supplement references", corder)
