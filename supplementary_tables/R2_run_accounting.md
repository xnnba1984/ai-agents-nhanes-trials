# Table R2. Accounting for All Agent Runs.

| Run set | Agent and setting | Questions and arms | Planned runs | Valid runs | Timing relative to the lock | Where reported |
|---|---|---|---|---|---|---|
| Pilot, main configuration | GPT-6.2-astra, high | Hormone therapy and death; masked and named, 20 each | 40 | 40 | Before the lock | Main results |
| Pilot negative control | GPT-6.2-astra, high | Statin and accidental death; masked and named, 20 each | 40 | 40 | Before the lock | Not carried forward: 42 deaths; all intervals included 1 |
| Pilot effort and model variants | GPT-6.2-astra, ultra; GPT-6.2-sol, low | Hormone therapy and death; ultra masked 10; sol masked and named, 10 each | 30 | 30 | Before the lock | This table: medians 0.75 to 0.76; all intervals excluded the trial result |
| Main configuration, new questions | GPT-6.2-astra, high | Nine scored questions and the trap question; masked and named, 10 each | 200 | 200 | After | Main results |
| Semisynthetic controls | GPT-6.2-astra, high | Three files; masked, 10 each | 30 | 30 | After | Supplementary Section 8 |
| Raw-file version | GPT-6.2-astra, high | Hormone therapy and death; masked | 10 | 10 | After | Table S18 |
| Rephrased instructions | GPT-6.2-astra, high | Hormone therapy and death; masked; two wordings, 5 each | 10 | 10 | After | This table: medians 0.76 and 0.75; all intervals excluded the trial result |
| Guardrail prompts | GPT-6.2-astra, high | Hormone therapy, vitamin D, statin and cancer death; masked; two prompts, 5 each | 30 | 30 | After | Supplementary Section 8 |
| Guardrail prompts on controls | GPT-6.2-astra, high | Positive control and first semisynthetic control; two prompts, 5 each | 20 | 20 | After | Supplementary Section 8 |
| Open-weight settings check | GPT-6.2-astra, high, unused tools off | Hormone therapy and vitamin D; masked, 5 each | 10 | 10 | After | Table S1 |
| Corrected supplement files | GPT-6.2-astra, high | Vitamin D, vitamin C, folic acid; masked and named, 10 each | 60 | 60 | After | Table S18 |
| Qwen feasibility, default settings | Qwen3.8-27B | Hormone therapy and death; masked | 5 | 1 | After | Not used: 4 runs exceeded the 60-minute limit |
| Qwen feasibility, open-weight settings | Qwen3.8-27B | Hormone therapy and death; masked | 5 | 5 | After | Supplementary Section 10 |
| Qwen formal runs | Qwen3.8-27B | Hormone therapy, vitamin D, statin and cancer death; masked and named, 10 each | 60 | 59 | After | Tables S12 and S18 |
| Design-choice test | GPT-6.2-astra, high | Hormone therapy and statin–cancer files with timing variables; masked and named, 10 each | 40 | 40 | After (Nov 27) | Table S10 |
| Post-cutoff and PREVENTABLE | GPT-6.2-astra, high | STAREE, ATTACK, PREVENTABLE; masked and named, 10 each | 60 | 60 | After (Nov 27) | Tables S13 and S15 |
| Claude runs | Claude Opus 5.5, high | Hormone therapy, vitamin D (corrected file), statin and cancer death, STAREE, ATTACK, PREVENTABLE; masked, 5 each | 30 | 30 | After (Nov 27) | Tables S12, S13, and S15 |
| Qwen post-cutoff and PREVENTABLE | Qwen3.8-27B | STAREE, ATTACK, PREVENTABLE; masked, 10 each | 30 | 30 | After (Nov 27) | Tables S13 and S15 |
| New registered predictions | GPT-6.2-astra, high; Claude Opus 5.5, high | NorEx, SPIRRIT-HFpEF, Add-Aspirin; GPT masked and named, 10 each; Claude masked, 5 each | 75 | 75 | After (Nov 28) | Table S15 |
| International module | GPT-6.2-astra, high; Claude Opus 5.5, high | Three Demographic and Health Survey questions | 75 | 75 | After (Nov 27) | Reported separately |
| Total |  |  | 860 | 855 |  |  |

The 20 runs per arm on hormone therapy and death in the main results are the pilot runs. The main configuration was GPT-6.2-astra with high reasoning effort, default settings, and neutral task instructions.
