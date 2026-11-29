# SPIRRIT-HFpEF registration text (OSF Open-Ended Registration)

## Title
Prediction of the SPIRRIT-HFpEF all-cause mortality hazard ratio from AI agent analyses of NHANES

## Description
We register a numerical prediction of the hazard ratio for death from any cause that the SPIRRIT-HFpEF trial (NCT02901184; spironolactone versus standard care in heart failure with an ejection fraction of 40% or higher) will report. An AI agent analyzed NHANES 1999–2018 data with linked mortality 20 times, half with the exposure masked. Its estimates were adjusted with a bias calibration learned from 10 questions that randomized trials have already answered. The primary prediction is a hazard ratio of 1.654 (95% prediction interval 1.161 to 2.355). The trial had not reported results when this prediction was made.

## Summary
Purpose
This registration records a numerical prediction of a randomized trial result before the trial reports. The target is the hazard ratio for death from any cause, spironolactone versus standard care, in the intention-to-treat analysis of the SPIRRIT-HFpEF trial (a registered secondary outcome). SPIRRIT-HFpEF (NCT02901184) enrolls adults aged 50 or older with heart failure and a left ventricular ejection fraction of 40% or higher in Sweden and the United States. No results from the trial had been reported when this prediction was made on November 28, 2026. If the trial does not report death from any cause, we will score the prediction against its hazard ratio for cardiovascular death and label the comparison as secondary.

Data
We used public NHANES 1999–2018 files linked to the National Death Index (public-use linked mortality file, follow-up through December 31, 2019). The analysis population comprised participants aged 50 or older at interview who reported a diagnosis of congestive heart failure (NHANES does not record ejection fraction). This gave 1,719 participants (141 current spironolactone or eplerenone users) and 1,035 deaths. The exposure was current use of spironolactone or eplerenone recorded in the prescription medication interview. Covariates were demographic, socioeconomic, behavioral and clinical variables from the same survey.

Agent analyses
An AI agent (OpenAI gpt-6.2-astra, high reasoning effort, run through the Codex command-line tool version 0.171 with default settings) analyzed the data 20 times. In 10 runs the exposure was masked as "exposure E". These runs described the population only as a subgroup of NHANES participants. In the other 10 runs the exposure was named as use of spironolactone or eplerenone. Each run received the data, a codebook and the research question. It chose its own analysis, wrote and ran code, and reported a hazard ratio with a 95% confidence interval. All 20 runs completed between 15:33 and 16:00 EST on November 28, 2026. A second agent (Anthropic claude-opus-5-5, high effort, run through Claude Code) analyzed the masked data 5 times for comparison.

Agent results
The masked runs gave a median hazard ratio of 1.429 (range 1.385 to 1.456). The named runs gave a median of 1.431 (range 1.409 to 1.444). All 20 confidence intervals excluded 1. The second agent's masked runs gave a median of 1.406 (range 1.369 to 1.422). Our own survey-weighted Cox analysis of the same population gave 1.43 (95% CI 1.123 to 1.821).

Calibration
In our earlier analyses, observational estimates in these data were biased toward benefit for many preventive exposures. We estimated this bias from 10 questions with randomized trial answers that the same agent configuration analyzed in masked runs on November 25 and 26, 2026. On the log hazard ratio scale, the mean agent error was −0.146. The between-question variance, after removing sampling variance, was 0.0087 (9 degrees of freedom). The calibrated center is the median agent log hazard ratio minus the mean error. The 95% prediction interval adds the between-question variance, the between-run variance and the median within-run sampling variance, with a t quantile on 9 degrees of freedom. These parameters are the ones used for our earlier PREVENTABLE prediction (https://osf.io/v29ea) and were not re-estimated.

Registered predictions
Primary prediction (masked runs, calibration from all 10 questions): hazard ratio 1.654, 95% prediction interval 1.161 to 2.355.
Secondary prediction (named runs, same calibration): 1.656 (1.171 to 2.343).
Exploratory prediction (masked runs, calibration from the 4 prescription-drug questions, 3 degrees of freedom): 1.494 (0.997 to 2.239).
Uncalibrated agent estimate (masked runs): 1.429.
Second agent, descriptive (masked runs, calibration from all 10 questions): 1.627 (1.111 to 2.383).

Evaluation
When SPIRRIT-HFpEF reports the target hazard ratio, we will record whether it lies inside each registered interval and its distance from each predicted center on the log scale.

Files
SPIRRIT_HFpEF_prediction_20261128.json lists the predictions, the calibration parameters, all run results and SHA-256 fingerprints of the data packs, prompts, lock file and analysis script.

## Other metadata
License: CC-By Attribution 4.0 International. Affiliation: Purdue University. Subjects: Epidemiology; Biostatistics; Artificial Intelligence and Robotics. Tags: AI agents, NHANES, spironolactone, heart failure, prediction, calibration, randomized trials.
