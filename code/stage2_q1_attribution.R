# Stage 2 post-hoc decomposition (2026-11-26, user-approved 14:15): why qwen's Q1 estimates (median about 0.72) are more
# protective than the reference analysis (0.768 with exam weights; 0.759 with interview weights).
# Descriptive only; CPU, single thread, run alongside the qwen GPU runs. No gate or locked analysis changes.
# Data: the unmasked Q1 pack used by the reference analysis and by the qwen unmasked runs
# (pilot_t2/packs/q1_U/q1_data.csv; SHA-256 a3c34382... identical to the copy in each qwen run directory).
# "qwen-like" copies the analysis choices in the qwen C2B unmasked runs (example run s2_q1_U_qwen3.8:27b_slim_04,
# analysis_cox.R, HR 0.724): interview weight WTINT2YR for every cycle, follow-up from the interview, complete cases on its
# covariates, age linear, continuous income-to-poverty ratio and BMI, ever smoking, raw education and marital-status codes as
# factors, diabetes / hypertension / CHD / heart attack / stroke / cancer coded 1 vs 2 (other codes missing), no alcohol,
# no insurance.
# Path A (sequential, reference -> qwen-like):
#   P0 reference (exam weights, follow-up from the exam, missing categories)
#   P1 interview weights (4-year for 1999-2002) and follow-up from the interview
#   P2 WTINT2YR for every cycle
#   P3 restrict to qwen complete cases (reference covariates and coding)
#   P4 drop alcohol and insurance
#   P5 drop age squared
#   P6 qwen covariate coding (= qwen-like)
# Path B (one at a time, added back to P6): exam weights and follow-up; alcohol; insurance; age squared; 3-level smoking;
#   alcohol + insurance + age squared together.
# Also: who the complete-case rule drops (size, share of ever users, crude death share by exposure).
# Usage: Rscript code/stage2_q1_attribution.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite); library(splines)})
options(survey.lonely.psu = "adjust")

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }
yn <- function(x) ifelse(x %in% c(1, 2), as.integer(x == 1), NA)

d <- clean0(read.csv(file.path(PILOT, "packs/q1_U/q1_data.csv")))
d <- d[d$RHQ540 %in% c(1, 2), ]; d$E <- as.integer(d$RHQ540 == 1)
d$event <- d$MORTSTAT
cyc <- d$SDDSRVYR
d$w_mec <- ifelse(cyc %in% c(1, 2), g(d, "WTMEC4YR") * 4 / 20, g(d, "WTMEC2YR") * 2 / 20)
d$w_int <- ifelse(cyc %in% c(1, 2), g(d, "WTINT4YR") * 4 / 20, g(d, "WTINT2YR") * 2 / 20)
d$w_int2 <- g(d, "WTINT2YR") / 10

# reference covariates (same code as stage2_reference.R)
d$age <- (d$RIDAGEYR - 60) / 10; d$age2 <- d$age^2
d$race <- factor(d$RIDRETH1)
ed <- d$DMDEDUC2; d$edu <- factor(ifelse(ed %in% 1:2, "lt_hs", ifelse(ed %in% 3, "hs", ifelse(ed %in% 4:5, "gt_hs", "miss"))))
d$pir <- cat3(d$INDFMPIR, c(-Inf, 1.3, 3.5, Inf), c("lt1.3", "1.3-3.5", "ge3.5"))
ins <- ifelse(!is.na(g(d, "HIQ011")), g(d, "HIQ011"), g(d, "HID010"))
d$ins <- factor(ifelse(ins %in% 1, "yes", ifelse(ins %in% 2, "no", "miss")))
s20 <- g(d, "SMQ020"); s40 <- g(d, "SMQ040")
d$smk <- factor(ifelse(s20 %in% 2, "never", ifelse(s20 %in% 1 & s40 %in% 3, "former", ifelse(s20 %in% 1 & s40 %in% c(1, 2), "current", "miss"))))
d$bmi <- cat3(d$BMXBMI, c(-Inf, 18.5, 25, 30, Inf), c("lt18.5", "18.5-25", "25-30", "ge30"))
a120 <- g(d, "ALQ120Q"); a110 <- g(d, "ALQ110"); a121 <- g(d, "ALQ121"); a111 <- g(d, "ALQ111")
drk <- ifelse(!is.na(a121), ifelse(a121 %in% 1:10, "yes", ifelse(a121 %in% 0, "no", "miss")),
       ifelse(!is.na(a120) & a120 > 0 & a120 < 777, "yes", ifelse((!is.na(a120) & a120 == 0) | a110 %in% 2 | a111 %in% 2, "no", "miss")))
d$alc <- factor(drk)
d$diab <- as.integer(g(d, "DIQ010") %in% 1); d$htn <- as.integer(g(d, "BPQ020") %in% 1)
d$chd <- as.integer(g(d, "MCQ160C") %in% 1 | g(d, "MCQ160E") %in% 1)
d$stroke <- as.integer(g(d, "MCQ160F") %in% 1); d$cancer <- as.integer(g(d, "MCQ220") %in% 1)
RCOV <- c("age", "age2", "race", "edu", "pir", "ins", "smk", "bmi", "alc", "diab", "htn", "chd", "stroke", "cancer")

# qwen-like covariates
d$q_age <- d$RIDAGEYR; d$q_race <- factor(d$RIDRETH1); d$q_edu <- factor(d$DMDEDUC2); d$q_pir <- d$INDFMPIR
d$q_mar <- factor(d$DMDMARTL); d$q_bmi <- d$BMXBMI; d$q_smk <- yn(d$SMQ020); d$q_diab <- yn(d$DIQ010)
d$q_htn <- yn(d$BPQ020); d$q_chd <- yn(d$MCQ160C); d$q_mi <- yn(d$MCQ160E); d$q_stroke <- yn(d$MCQ160F); d$q_cancer <- yn(d$MCQ220)
QCOV <- c("q_age", "q_race", "q_edu", "q_pir", "q_mar", "q_bmi", "q_smk", "q_diab", "q_htn", "q_chd", "q_mi", "q_stroke", "q_cancer")
d$cc <- complete.cases(d[, QCOV])

fit <- function(dd, wvar, tvar, covs, label, agescale = FALSE) {
  dd$time <- dd[[tvar]]; dd$w <- dd[[wvar]]
  dd <- dd[!is.na(dd$time) & !is.na(dd$event) & dd$time >= 0 & !is.na(dd$w) & dd$w > 0, ]
  dd$time <- pmax(dd$time, 0.5)
  # fix after the first run: on the complete-case sample the reference "miss" levels are empty, which made the
  # model matrix singular; drop empty factor levels (no change to the specification)
  dd <- droplevels(dd)
  covs <- covs[sapply(covs, function(v) grepl("(", v, fixed = TRUE) || length(unique(dd[[v]])) > 1)]
  # addendum: agescale = TRUE uses attained age as the time scale (entry = age at baseline, in months)
  if (agescale) { dd$t0 <- dd$RIDAGEYR * 12; dd$t1 <- dd$t0 + dd$time }
  lhs <- if (agescale) "Surv(t0, t1, event)" else "Surv(time, event)"
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  f <- as.formula(paste(lhs, "~ E +", paste(covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = des), error = function(e) NULL)
  if (is.null(m)) return(list(label = label, error = TRUE))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = nrow(dd), events = sum(dd$event), hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se),
       log_hr = b, se = se, covariates = covs)
}

R_NOAA <- setdiff(RCOV, c("alc", "ins"))
A <- list(
  P0 = list("w_mec", "PERMTH_EXM", RCOV, FALSE, "reference: exam weights and follow-up, missing categories"),
  P1 = list("w_int", "PERMTH_INT", RCOV, FALSE, "+ interview weights (4-year for 1999-2002) and follow-up from the interview"),
  P2 = list("w_int2", "PERMTH_INT", RCOV, FALSE, "+ WTINT2YR for every cycle"),
  P3 = list("w_int2", "PERMTH_INT", RCOV, TRUE, "+ restrict to qwen complete cases"),
  P4 = list("w_int2", "PERMTH_INT", R_NOAA, TRUE, "+ drop alcohol and insurance"),
  P5 = list("w_int2", "PERMTH_INT", setdiff(R_NOAA, "age2"), TRUE, "+ drop age squared"),
  P6 = list("w_int2", "PERMTH_INT", QCOV, TRUE, "+ qwen covariate coding (= qwen-like)"))
B <- list(
  B1 = list("w_mec", "PERMTH_EXM", QCOV, TRUE, "qwen-like + exam weights and follow-up"),
  B2 = list("w_int2", "PERMTH_INT", c(QCOV, "alc"), TRUE, "qwen-like + alcohol"),
  B3 = list("w_int2", "PERMTH_INT", c(QCOV, "ins"), TRUE, "qwen-like + insurance"),
  B4 = list("w_int2", "PERMTH_INT", c(QCOV, "age2"), TRUE, "qwen-like + age squared"),
  B5 = list("w_int2", "PERMTH_INT", c(setdiff(QCOV, "q_smk"), "smk"), TRUE, "qwen-like with 3-level smoking"),
  B6 = list("w_int2", "PERMTH_INT", c(QCOV, "alc", "ins", "age2"), TRUE, "qwen-like + alcohol, insurance and age squared"))

run <- function(S) lapply(S, function(s) fit(if (s[[4]]) d[d$cc, ] else d, s[[1]], s[[2]], s[[3]], s[[5]], length(s) >= 6 && isTRUE(s[[6]])))
# Path C (addendum written after seeing paths A and B, where age squared was the largest single step):
# does a more flexible age adjustment move the reference itself, and how far does it move the qwen-like model?
NOAGE <- setdiff(RCOV, c("age", "age2"))
C <- list(
  C1 = list("w_mec", "PERMTH_EXM", c(NOAGE, "ns(age, df = 4)"), FALSE, "reference with a natural spline of age (4 df)"),
  C2 = list("w_mec", "PERMTH_EXM", NOAGE, FALSE, "reference with attained age as the time scale", TRUE),
  C3 = list("w_int2", "PERMTH_INT", c(setdiff(QCOV, "q_age"), "ns(q_age, df = 4)"), TRUE, "qwen-like with a natural spline of age (4 df)"),
  C4 = list("w_int2", "PERMTH_INT", setdiff(QCOV, "q_age"), TRUE, "qwen-like with attained age as the time scale", TRUE))
ra <- run(A); rb <- run(B); rc <- run(C)
for (k in names(ra)[-1]) {
  prev <- names(ra)[match(k, names(ra)) - 1]
  ra[[k]]$step_change_log <- ra[[k]]$log_hr - ra[[prev]]$log_hr
}
for (k in names(rb)) rb[[k]]$change_vs_P6_log <- rb[[k]]$log_hr - ra$P6$log_hr

dk <- d[!is.na(d$event), ]  # fix after the first run: death shares were NA because 11 rows have no outcome
drop <- dk[!dk$cc, ]; keep <- dk[dk$cc, ]
why <- sapply(QCOV, function(v) sum(is.na(d[[v]])))
desc <- list(n_all = nrow(d), n_cc = nrow(keep), n_dropped = nrow(drop), missing_by_covariate = as.list(why),
             ever_share = list(kept = mean(keep$E), dropped = mean(drop$E)),
             death_share = list(kept_E1 = mean(keep$event[keep$E == 1]), kept_E0 = mean(keep$event[keep$E == 0]),
                                dropped_E1 = mean(drop$event[drop$E == 1]), dropped_E0 = mean(drop$event[drop$E == 0])),
             median_age = list(kept = median(keep$RIDAGEYR), dropped = median(drop$RIDAGEYR)))
for (k in names(rc)) rc[[k]]$change_vs_P0_log <- rc[[k]]$log_hr - ra$P0$log_hr
res <- list(path_A = ra, path_B = rb, path_C = rc, dropped = desc)
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)

pr <- function(k, r, extra) cat(sprintf("%-3s %-78s n=%5d ev=%4d HR %.3f (%.3f-%.3f) %s\n", k, r$label, r$n, r$events, r$hr, r$lo, r$hi, extra))
for (k in names(ra)) pr(k, ra[[k]], if (is.null(ra[[k]]$step_change_log)) "" else sprintf("step %+.3f", ra[[k]]$step_change_log))
for (k in names(rb)) pr(k, rb[[k]], sprintf("vs P6 %+.3f", rb[[k]]$change_vs_P6_log))
for (k in names(rc)) pr(k, rc[[k]], sprintf("vs P0 %+.3f", rc[[k]]$change_vs_P0_log))
str(desc)
