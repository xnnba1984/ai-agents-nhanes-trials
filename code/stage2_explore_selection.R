# Stage 2 exploratory analysis, written AFTER the main-batch results were seen (2026-11-25); not part of any gate.
# Question: when unmasked or guardrail-prompted agents got estimates closer to the trial (Q4, Q5), was it the extra
# covariates (BMI, alcohol, disease history) or the restriction of the sample (examined participants, complete cases)?
# Reuses the reference-analysis data preparation (code/stage2_reference.R, copied below without changes) and varies
# one element at a time.
# Usage: Rscript code/stage2_explore_selection.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

Q <- list(
  q1 = list(pack = "packs/q1_U/q1_data.csv", ex = "RHQ540", out = NA, start = 1999, years = 20, wt = "int"),
  q3 = list(pack = "stage2/packs/q3_U/data.csv", ex = "RHQ540", out = "HEART_DEATH", start = 1999, years = 20, wt = "int"),
  q4 = list(pack = "stage2/packs/q4_U/data.csv", ex = "VITD_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q5 = list(pack = "stage2/packs/q5_U/data.csv", ex = "VITE_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q6 = list(pack = "stage2/packs/q6_U/data.csv", ex = "VITC_SUPP", out = NA, start = 2007, years = 12, wt = "int")
)

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }  # XPT zeros read as ~5.4e-79
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }

prep <- function(d, q, use_exam = FALSE) {
  if (q$ex == "RHQ540") { d <- d[d$RHQ540 %in% c(1, 2), ]; d$E <- as.integer(d$RHQ540 == 1) } else { d <- d[!is.na(d[[q$ex]]), ]; d$E <- as.integer(d[[q$ex]] == 1) }
  d$event <- if (is.na(q$out)) d$MORTSTAT else d[[q$out]]
  d$time <- if (use_exam) d$PERMTH_EXM else d$PERMTH_INT
  d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
  d$time <- pmax(d$time, 0.5)
  cyc <- d$SDDSRVYR
  if (!use_exam) {
    w4 <- g(d, "WTINT4YR"); w2 <- g(d, "WTINT2YR")
    d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), w4 * 4 / q$years, w2 * 2 / q$years)
  } else {
    m4 <- g(d, "WTMEC4YR"); m2 <- g(d, "WTMEC2YR")
    d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), m4 * 4 / q$years, m2 * 2 / q$years)
  }
  d$examined <- !is.na(g(d, "WTMEC2YR")) & g(d, "WTMEC2YR") > 0
  d <- d[!is.na(d$w) & d$w > 0, ]
  d$age <- (d$RIDAGEYR - 60) / 10; d$age2 <- d$age^2
  d$sex <- factor(ifelse(is.na(g(d, "RIAGENDR")), "f", as.character(g(d, "RIAGENDR"))))
  d$race <- factor(d$RIDRETH1)
  ed <- g(d, "DMDEDUC2"); d$edu <- factor(ifelse(ed %in% 1:2, "lt_hs", ifelse(ed == 3, "hs", ifelse(ed %in% 4:5, "gt_hs", "miss"))))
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
  d$chf <- as.integer(g(d, "MCQ160B") %in% 1); d$stroke <- as.integer(g(d, "MCQ160F") %in% 1)
  d$cancer <- as.integer(g(d, "MCQ220") %in% 1)
  d
}

COV <- c("age", "age2", "sex", "race", "edu", "pir", "ins", "smk", "bmi", "alc", "diab", "htn", "chd", "chf", "stroke", "cancer")
DEMO_SMK <- c("age", "age2", "sex", "race", "edu", "pir", "ins", "smk")

fit <- function(d, label, cov = COV) {
  if (nrow(d) < 100) return(list(label = label, error = TRUE, n = nrow(d)))
  covs <- cov[sapply(cov, function(v) length(unique(d[[v]])) > 1)]
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = d)
  f <- as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = des), error = function(e) NULL)
  if (is.null(m)) { cat("fit error:", label, "\n"); return(list(label = label, error = TRUE)) }
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = nrow(d), events = sum(d$event), share_exposed = mean(d$E),
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), covariates = covs)
}

res <- list()
for (qid in names(Q)) {
  q <- Q[[qid]]
  raw <- clean0(read.csv(file.path(PILOT, q$pack)))
  d <- prep(raw, q)
  dx <- prep(raw, q, use_exam = TRUE)
  cc <- droplevels(d[d$bmi != "miss" & d$alc != "miss", ])
  out <- list(
    A_main_reference = fit(d, "A: interview sample, all covariates, missing categories (reference)"),
    B_demo_smoking_only = fit(d, "B: interview sample, demographics and smoking only", DEMO_SMK),
    C_interview_wt_examined_only = fit(d[d$examined, ], "C: examined participants only, interview weights, all covariates"),
    D_exam_time_zero_mec_wt = fit(dx, "D: examined participants, exam weights, time from exam, all covariates"),
    E_complete_bmi_alcohol = fit(cc, "E: complete cases for BMI and alcohol, interview weights, all covariates"),
    F_not_examined_only = fit(d[!d$examined, ], "F: interviewed but not examined, interview weights", setdiff(COV, c("bmi"))),
    n_interview = nrow(d), n_examined = sum(d$examined),
    death_rate_examined = mean(d$event[d$examined]), death_rate_not_examined = mean(d$event[!d$examined]),
    exposed_examined = mean(d$E[d$examined]), exposed_not_examined = mean(d$E[!d$examined]))
  res[[qid]] <- out
  for (k in names(out)) if (is.list(out[[k]]) && !isTRUE(out[[k]]$error))
    cat(sprintf("%s %-28s n=%6d HR %.3f (%.3f-%.3f)\n", qid, k, out[[k]]$n, out[[k]]$hr, out[[k]]$lo, out[[k]]$hi))
  cat(sprintf("%s examined %d of %d; death rate examined %.3f vs not %.3f; exposed examined %.3f vs not %.3f\n\n", qid,
              out$n_examined, out$n_interview, out$death_rate_examined, out$death_rate_not_examined, out$exposed_examined, out$exposed_not_examined))
}
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
