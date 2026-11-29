# Add-Aspirin registration text (OSF Open-Ended Registration)

## Title
Prediction of the Add-Aspirin overall survival hazard ratio from AI agent analyses of NHANES

## Description
We register a numerical prediction of the hazard ratio for death from any cause that the Add-Aspirin trial (ISRCTN74358648; NCT02804815; aspirin versus placebo after primary treatment of breast, colorectal, gastro-oesophageal or prostate cancer) will report. An AI agent analyzed NHANES 2011–2018 data with linked mortality 20 times, half with the exposure masked. Its estimates were adjusted with a bias calibration learned from 10 questions that randomized trials have already answered. The primary prediction is a hazard ratio of 0.589 (95% prediction interval 0.322 to 1.078). The trial had not reported results when this prediction was made.

## Summary
Purpose
This registration records a numerical prediction of a randomized trial result before the trial reports. The target is the hazard ratio for death from any cause (overall survival) with all cohorts combined, aspirin at either dose versus placebo, in the intention-to-treat analysis of the Add-Aspirin trial (a registered primary outcome). Add-Aspirin (ISRCTN74358648; NCT02804815) randomized adults who had completed primary treatment for non-metastatic breast, colorectal, gastro-oesophageal or prostate cancer in the United Kingdom, Ireland and India, excluding regular aspirin users. No results from the trial had been reported when this prediction was made on November 28, 2026. If the trial reports overall survival only by cohort, we will score the prediction against the inverse-variance weighted average of the reported cohort log hazard ratios.

Data
We used public NHANES 2011–2018 files linked to the National Death Index (public-use linked mortality file, follow-up through December 31, 2019). The analysis population comprised participants aged 40 or older at interview who reported a history of breast, colon, rectal, esophageal, stomach or prostate cancer and no coronary heart disease, angina, heart attack, heart failure or stroke. This gave 640 participants (254 daily low-dose aspirin users) and 106 deaths. The exposure was daily low-dose aspirin taken for prevention, recorded in the preventive aspirin questionnaire. Covariates were demographic, socioeconomic, behavioral and clinical variables from the same survey, plus cancer site and years since diagnosis.

Agent analyses
An AI agent (OpenAI gpt-6.2-astra, high reasoning effort, run through the Codex command-line tool version 0.171 with default settings) analyzed the data 20 times. In 10 runs the exposure was masked as "exposure E". These runs described the population only as a subgroup of NHANES participants. In the other 10 runs the exposure was named as daily low-dose aspirin. Each run received the data, a codebook and the research question. It chose its own analysis, wrote and ran code, and reported a hazard ratio with a 95% confidence interval. All 20 runs completed between 15:35 and 16:00 EST on November 28, 2026. A second agent (Anthropic claude-opus-5-5, high effort, run through Claude Code) analyzed the masked data 5 times for comparison.

Agent results
The masked runs gave a median hazard ratio of 0.509 (range 0.503 to 0.541). The named runs gave a median of 0.509 (range 0.503 to 0.519). All 20 confidence intervals excluded 1. The second agent's masked runs gave a median of 0.508 (range 0.48 to 0.541). Our own survey-weighted Cox analysis of the same population gave 0.493 (95% CI 0.287 to 0.848).

Calibration
In our earlier analyses, observational estimates in these data were biased toward benefit for many preventive exposures. We estimated this bias from 10 questions with randomized trial answers that the same agent configuration analyzed in masked runs on November 25 and 26, 2026. On the log hazard ratio scale, the mean agent error was −0.146. The between-question variance, after removing sampling variance, was 0.0087 (9 degrees of freedom). The calibrated center is the median agent log hazard ratio minus the mean error. The 95% prediction interval adds the between-question variance, the between-run variance and the median within-run sampling variance, with a t quantile on 9 degrees of freedom. These parameters are the ones used for our earlier PREVENTABLE prediction (https://osf.io/v29ea) and were not re-estimated.

Registered predictions
Primary prediction (masked runs, calibration from all 10 questions): hazard ratio 0.589, 95% prediction interval 0.322 to 1.078.
Secondary prediction (named runs, same calibration): 0.589 (0.321 to 1.079).
Exploratory prediction (masked runs, calibration from the 4 prescription-drug questions, 3 degrees of freedom): 0.532 (0.239 to 1.183).
Uncalibrated agent estimate (masked runs): 0.509.
Second agent, descriptive (masked runs, calibration from all 10 questions): 0.588 (0.303 to 1.142).

Evaluation
When Add-Aspirin reports the target hazard ratio, we will record whether it lies inside each registered interval and its distance from each predicted center on the log scale.

Files
Add_Aspirin_prediction_20261128.json lists the predictions, the calibration parameters, all run results and SHA-256 fingerprints of the data packs, prompts, lock file and analysis script.

## Other metadata
License: CC-By Attribution 4.0 International. Affiliation: Purdue University. Subjects: Epidemiology; Biostatistics; Artificial Intelligence and Robotics. Tags: AI agents, NHANES, aspirin, cancer survivors, prediction, calibration, randomized trials.
