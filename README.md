# Replication materials

These materials accompany the article "AI Agents Reproduce Prespecified Observational Analyses and Their Design-Driven Disagreement with Randomized Trials" by Lin Wang, Jingchuan Serena Guo, Jing Su, and Nan Miles Xi.

AI agents analyzed observational data from the National Health and Nutrition Examination Survey (NHANES) to answer questions that randomized trials had answered. Their estimates were compared with prespecified reference analyses of the same files and with the trial results. Predictions for four trials that had not yet reported were registered on the Open Science Framework. The registrations are at https://osf.io/v29ea (PREVENTABLE), https://osf.io/rk9sz (NorEx), https://osf.io/qy5th (SPIRRIT-HFpEF), and https://osf.io/gf8bm (Add-Aspirin). This repository holds the analysis files, the task instructions, the agent outputs, and the analysis code.

## Contents

| Path | Contents |
|---|---|
| `code/` | Scripts that download NHANES files, build the analysis files, run the agents and the reference analyses, score the runs, and make the tables and figures |
| `pilot_t2/prompts/` and `pilot_t2/stage2/prompts/` | Task instructions given to the agents in the pilot and in the main study |
| `pilot_t2/packs/` and `pilot_t2/stage2/packs/` | Codebooks of the analysis files |
| `analysis_files.tar.xz` | Analysis files given to the agents and the base file they were built from |
| `agent_runs.tar.xz` | One folder per agent run |
| `runs_index.csv` | One row per run with the model, question, arm, status, token use, and reported estimate |
| `pilot_t2/stage2/` | Trial results fixed before the runs, reference analysis results, run plans, lock files, run logs, scoring outputs, and the outputs of the post hoc analyses |
| `osf_registration_20261127/` and `osf_registration_20261128/` | Registration text and prediction files of the four registered predictions |
| `review/` | Study protocol as locked before the main runs and the trial results with their sources, both in Chinese |
| `paper/figures/` | Figures 1 to 3 of the article |
| `supplementary_tables/` | Six tables cited in the Supplementary: fingerprints of the locked files, the accounting of all agent runs, covariates and missing covariate values by exposure group, follow-up and mortality rates by exposure group, and the completed TRIPOD-LLM checklist |

## Analysis files and agent runs

Each analysis file is named by question and arm. In the masked arm (M) the question calls the exposure E and does not name it. In the named arm (U) the question names the exposure. Codebooks are stored as plain files. The data files and the run folders are compressed. Running the two commands below from the repository root restores them in place.

```
tar -xJf analysis_files.tar.xz
tar -xJf agent_runs.tar.xz
```

The original-file version of the first question (`q1_M_raw`) gave the agent unmodified public NHANES and linked mortality files. These files are not copied here. Their names, sizes, and SHA-256 checksums are in `pilot_t2/stage2/packs/q1_M_raw/SOURCE_FILES.sha256`. The scripts `code/download_nhanes*.py` download them from the National Center for Health Statistics.

The main runs used GPT-6.2-astra (OpenAI) with high reasoning effort through the Codex command-line tool. Claude Opus 5.5 (Anthropic) ran with high effort in Claude Code. The open-weight Qwen3.8-27B model (Alibaba) ran on a local server through the Codex tool. Each run folder holds the event log, the code the agent wrote, the structured result in `result.json`, and the run metadata in `meta.json`. The metadata give the model, settings, tool version, token use, and run time. The file `runs_index.csv` collects these fields with one row per run. Folders under `pilot_t2/stage2/rerun/` hold the reruns used to check reproducibility.

## Edits made for release

Absolute local paths in logs, scripts, and outputs were replaced with placeholders such as `<project>` and `<home>`. Files that match a lock fingerprint were left byte-identical. The copy of the input data that each run folder held was removed because it is identical to the analysis file. Runs on Demographic and Health Surveys (DHS) data are not included because the DHS terms of use do not allow redistribution of the microdata. The scripts for those analyses are in `code/` with the prefix `dhs_`.

## Lock files

The lock files (`pilot_t2/stage2/LOCK_*.txt`) record the SHA-256 fingerprints of the protocol, the trial results, the analysis files, and the code at each lock. Published files listed there match their fingerprints. Three files changed later under dated amendments. They are `code/stage2_runner.py`, `code/stage2_reference.R`, and `pilot_t2/stage2/run_plan_addendum.json`. The protocol was written in Chinese. The file `review/STAGE2_PROTOCOL_ZH.md` is the version locked on November 25, 2026, before the main runs. The file `review/STAGE2_TRUTH_TABLE_ZH.md` gives the trial results with their sources. Both match their lock fingerprints. The later amendments are summarized in Table S1 of the Supplementary.

## Software

The analyses used R 4.6.2 with survival 3.8-12, survey 4.5, and mice 3.19.0. The Python scripts used Python 3.12.7 with pandas 2.2.2 and numpy 1.26.4. Each script gives its arguments in its first lines.

## License

The code is released under the MIT License in `LICENSE`. The task instructions, analysis files, agent outputs, and figures are released under the Creative Commons Attribution 4.0 International License. NHANES source data are in the public domain.

## Citation

Please cite the article. The full reference will be added when the preprint is posted.
