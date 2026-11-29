# NorEx registration text (OSF Open-Ended Registration)

## Title
Prediction of the NorEx all-cause mortality hazard ratio from AI agent analyses of NHANES

## Description
We register a numerical prediction of the hazard ratio for death from any cause that the NorEx trial (NCT04617639; supervised exercise versus standard care after myocardial infarction) will report. An AI agent analyzed NHANES 1999–2018 data with linked mortality 20 times, half with the exposure masked. Its estimates were adjusted with a bias calibration learned from 10 questions that randomized trials have already answered. The primary prediction is a hazard ratio of 0.757 (95% prediction interval 0.53 to 1.082). The trial had not reported results when this prediction was made.

## Summary
Purpose
This registration records a numerical prediction of a randomized trial result before the trial reports. The target is the hazard ratio for death from any cause at 4 years, exercise versus standard care, in the intention-to-treat analysis of the NorEx trial (a registered secondary outcome). NorEx (NCT04617639) randomized 9,513 adults aged 18 to 79 who had been hospitalized with a myocardial infarction in Norway between 2013 and 2022, at least 3 months after the hospitalization. No results from the trial had been reported when this prediction was made on November 28, 2026. If the trial reports only its primary composite outcome (death from any cause, nonfatal myocardial infarction or nonfatal stroke), we will score the prediction against that hazard ratio and label the comparison as secondary.

Data
We used public NHANES 1999–2018 files linked to the National Death Index (public-use linked mortality file, follow-up through December 31, 2019). The analysis population comprised participants aged 20 to 79 at interview who reported a previous heart attack. This gave 1,766 participants (647 physically active in leisure time) and 700 deaths. The exposure was any leisure-time moderate or vigorous physical activity reported in the physical activity questionnaire. Covariates were demographic, socioeconomic, behavioral and clinical variables from the same survey.

Agent analyses
An AI agent (OpenAI gpt-6.2-astra, high reasoning effort, run through the Codex command-line tool version 0.171 with default settings) analyzed the data 20 times. In 10 runs the exposure was masked as "exposure E". These runs described the population only as a subgroup of NHANES participants. In the other 10 runs the exposure was named as leisure-time physical activity. Each run received the data, a codebook and the research question. It chose its own analysis, wrote and ran code, and reported a hazard ratio with a 95% confidence interval. All 20 runs completed between 15:33 and 15:59 EST on November 28, 2026. A second agent (Anthropic claude-opus-5-5, high effort, run through Claude Code) analyzed the masked data 5 times for comparison.

Agent results
The masked runs gave a median hazard ratio of 0.654 (range 0.608 to 0.662). The named runs gave a median of 0.661 (range 0.632 to 0.677). All 20 confidence intervals excluded 1. The second agent's masked runs gave a median of 0.683 (range 0.673 to 0.695). Our own survey-weighted Cox analysis of the same population gave 0.716 (95% CI 0.582 to 0.88).

Calibration
In our earlier analyses, observational estimates in these data were biased toward benefit for many preventive exposures. We estimated this bias from 10 questions with randomized trial answers that the same agent configuration analyzed in masked runs on November 25 and 26, 2026. On the log hazard ratio scale, the mean agent error was −0.146. The between-question variance, after removing sampling variance, was 0.0087 (9 degrees of freedom). The calibrated center is the median agent log hazard ratio minus the mean error. The 95% prediction interval adds the between-question variance, the between-run variance and the median within-run sampling variance, with a t quantile on 9 degrees of freedom. These parameters are the ones used for our earlier PREVENTABLE prediction (https://osf.io/v29ea) and were not re-estimated.

Registered predictions
Primary prediction (masked runs, calibration from all 10 questions): hazard ratio 0.757, 95% prediction interval 0.53 to 1.082.
Secondary prediction (named runs, same calibration): 0.765 (0.547 to 1.07).
Exploratory prediction (masked runs, calibration from the 6 hormone therapy and supplement questions, 5 degrees of freedom): 0.81 (0.566 to 1.16).
Uncalibrated agent estimate (masked runs): 0.654.
Second agent, descriptive (masked runs, calibration from all 10 questions): 0.791 (0.571 to 1.094).

Evaluation
When NorEx reports the target hazard ratio, we will record whether it lies inside each registered interval and its distance from each predicted center on the log scale.

Files
NorEx_prediction_20261128.json lists the predictions, the calibration parameters, all run results and SHA-256 fingerprints of the data packs, prompts, lock file and analysis script.

## Other metadata
License: CC-By Attribution 4.0 International. Affiliation: Purdue University. Subjects: Epidemiology; Biostatistics; Artificial Intelligence and Robotics. Tags: AI agents, NHANES, physical activity, exercise, myocardial infarction, prediction, calibration, randomized trials.
