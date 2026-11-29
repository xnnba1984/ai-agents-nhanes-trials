# Codebook

Public NHANES data, survey cycles 2011-2018, linked to the National Death Index (public-use linked mortality file, follow-up through 2019-12-31). One row per person. Values follow NHANES codes; blank means missing or not asked in that cycle. The file contains adults aged 40 or older at the interview who reported a history of breast, colon, rectal, esophageal, stomach, or prostate cancer and did not report coronary heart disease, angina, a heart attack, heart failure, or a stroke.

| Variable | Description and codes |
|---|---|
| SEQN | Respondent sequence number |
| SDDSRVYR | Survey cycle: 1 = 1999-2000, 2 = 2001-2002, ..., 10 = 2017-2018 |
| RIAGENDR | Sex: 1 male, 2 female |
| RIDAGEYR | Age in years at screening (top-coded: 85 in 1999-2006, 80 from 2007) |
| RIDRETH1 | Race/Hispanic origin: 1 Mexican American, 2 Other Hispanic, 3 Non-Hispanic White, 4 Non-Hispanic Black, 5 Other race including multiracial |
| DMDEDUC2 | Education (adults 20+): 1 less than 9th grade, 2 9-11th grade, 3 high school graduate/GED, 4 some college or AA degree, 5 college graduate or above, 7 refused, 9 don't know |
| INDFMPIR | Family income to poverty ratio (0 to 5; 5 means 5 or more) |
| DMDMARTL | Marital status: 1 married, 2 widowed, 3 divorced, 4 separated, 5 never married, 6 living with partner, 77 refused, 99 don't know |
| BMXBMI | Body mass index (kg/m2), measured at the exam |
| SMQ020 | Smoked at least 100 cigarettes in life: 1 yes, 2 no, 7 refused, 9 don't know |
| SMQ040 | Do you now smoke cigarettes: 1 every day, 2 some days, 3 not at all, 7 refused, 9 don't know |
| DIQ010 | Doctor told you have diabetes: 1 yes, 2 no, 3 borderline, 7 refused, 9 don't know |
| BPQ020 | Ever told you had high blood pressure: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160B | Ever told you had congestive heart failure: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160C | Ever told you had coronary heart disease: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160D | Ever told you had angina (angina pectoris): 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160E | Ever told you had a heart attack: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ160F | Ever told you had a stroke: 1 yes, 2 no, 7 refused, 9 don't know |
| MCQ220 | Ever told you had cancer or a malignancy: 1 yes, 2 no, 7 refused, 9 don't know |
| HIQ011 | Covered by health insurance (2005-2018 cycles): 1 yes, 2 no, 7 refused, 9 don't know |
| ALQ101 | Had at least 12 alcoholic drinks in any one year (2003-2016 cycles): 1 yes, 2 no, 7, 9 |
| ALQ110 | Had at least 12 alcoholic drinks in entire life (1999-2016 cycles): 1 yes, 2 no, 7, 9 |
| ALQ120Q | How often drank alcohol over past 12 months, number of times per unit (1999-2016 cycles; 777 refused, 999 don't know) |
| ALQ111 | Ever had a drink of any kind of alcohol (2017-2018 cycle): 1 yes, 2 no, 7, 9 |
| ALQ121 | Past 12 months, how often drank any alcoholic beverage (2017-2018 cycle): 0 never, 1 every day, 2 nearly every day, 3 3-4 times a week, 4 2 times a week, 5 once a week, 6 2-3 times a month, 7 once a month, 8 7-11 times a year, 9 3-6 times a year, 10 1-2 times a year, 77 refused, 99 don't know |
| SDMVPSU | Masked variance pseudo-PSU |
| SDMVSTRA | Masked variance pseudo-stratum |
| WTINT2YR | Two-year interview weight |
| WTMEC2YR | Two-year MEC exam weight |
| ELIGSTAT | Eligibility for mortality linkage: 1 eligible, 2 under age 18 (not released), 3 ineligible |
| MORTSTAT | Final mortality status through 2019-12-31: 0 assumed alive, 1 assumed deceased |
| PERMTH_INT | Person-months of follow-up from the interview date |
| PERMTH_EXM | Person-months of follow-up from the MEC exam date |
| CANCER_SITE | Site of the reported cancer history: 1 breast, 2 colon or rectum, 3 esophagus or stomach, 4 prostate, 5 more than one of these sites |
| YEARS_SINCE_DX | Years from diagnosis of the most recent of these cancers to the interview (age at interview minus age at diagnosis; ages are top-coded); blank if age at diagnosis was not reported |
| ASPIRIN | Now taking low-dose aspirin each day to prevent heart attack, stroke, or cancer (following a doctor's advice or on one's own): 1 yes, 0 no (including stopped because of side effects); blank if taken only 'sometimes' or not reported |
