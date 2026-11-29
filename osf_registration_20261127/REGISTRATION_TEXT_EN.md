# OSF registration text (draft 6b09da77193be4635beabf5f, Open-Ended Registration)

## Title
Prediction of the PREVENTABLE all-cause mortality hazard ratio from AI agent analyses of NHANES

## Description
We register a numerical prediction of the hazard ratio for death from any cause that the PREVENTABLE trial (NCT04262206; atorvastatin 40 mg versus placebo in adults aged 75 or older without cardiovascular disease) will report. An AI agent analyzed NHANES 1999–2018 data with linked mortality 20 times, half with the exposure masked. Its estimates were adjusted with a bias calibration learned from 10 questions that randomized trials have already answered. The primary prediction is a hazard ratio of 0.978 (95% prediction interval 0.765 to 1.251). The trial had not reported results when this prediction was made.

## Summary
Purpose
This registration records a numerical prediction of a randomized trial result before the trial reports. The target is the hazard ratio for death from any cause, atorvastatin versus placebo, in the intention-to-treat analysis of the PREVENTABLE trial (NCT04262206). PREVENTABLE enrolls community-dwelling adults aged 75 or older without cardiovascular disease, dementia or disability. No results from the trial had been reported when this prediction was made on November 27, 2026.

Data
We used public NHANES 1999–2018 files linked to the National Death Index (public-use linked mortality file, follow-up through December 31, 2019). The analysis population comprised participants aged 75 or older at interview who reported no coronary heart disease, angina, heart attack, heart failure or stroke. This gave 4,410 participants, 1,320 current statin users and 2,604 deaths. The exposure was current statin use recorded in the prescription medication interview. Covariates were demographic, socioeconomic, behavioral and clinical variables from the same survey.

Agent analyses
An AI agent (OpenAI gpt-6.2-astra, high reasoning effort, run through the Codex command-line tool version 0.171 with default settings) analyzed the data 20 times. In 10 runs the exposure was masked as "exposure E". These runs described the population only as a subgroup of NHANES participants. In the other 10 runs the exposure was named as statin use. Each run received the data, a codebook and the research question. It chose its own analysis, wrote and ran code, and reported a hazard ratio with a 95% confidence interval. All 20 runs completed between 12:37 and 13:08 EST on November 27, 2026.

Agent results
The masked runs gave a median hazard ratio of 0.845 (range 0.841 to 0.874). The named runs gave a median of 0.845 (range 0.841 to 0.858). All 20 confidence intervals excluded 1. Our own survey-weighted Cox analysis of the same population gave 0.866 (95% CI 0.773 to 0.970).

Calibration
In our earlier analyses, observational estimates in these data were biased toward benefit for many preventive exposures. We estimated this bias from 10 questions with randomized trial answers that the same agent configuration analyzed in masked runs on November 25 and 26, 2026. On the log hazard ratio scale, the mean agent error was −0.146. The between-question variance, after removing sampling variance, was 0.0087 (9 degrees of freedom). The calibrated center is the median agent log hazard ratio minus the mean error. The 95% prediction interval adds the between-question variance, the between-run variance and the median within-run sampling variance, with a t quantile on 9 degrees of freedom.

Registered predictions
Primary prediction (masked runs, calibration from all 10 questions): hazard ratio 0.978, 95% prediction interval 0.765 to 1.251.
Secondary prediction (named runs, same calibration): 0.978 (0.768 to 1.246).
Exploratory prediction (masked runs, calibration from the 4 prescription-drug questions, 3 degrees of freedom): 0.884 (0.731 to 1.068).
Uncalibrated agent estimate (masked runs): 0.845.

Evaluation
When PREVENTABLE reports the hazard ratio for death from any cause, we will record whether it lies inside each registered interval and its distance from each predicted center on the log scale.

Files
PREVENTABLE_prediction_20261127.json lists the predictions, the calibration parameters, all 20 run results and SHA-256 fingerprints of the data packs, prompts, lock file and analysis script.

## Other metadata
License: CC-By Attribution 4.0 International. Affiliation: Purdue University. Subjects: Epidemiology; Biostatistics; Artificial Intelligence and Robotics. Tags: AI agents, NHANES, statins, older adults, prediction, calibration, randomized trials.
