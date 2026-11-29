# Paper add-on A1 (2026-11-28): multiple-imputation version of the prespecified reference analyses, specified in
# review/STAGE2_PROTOCOL_ZH.md (2026-11-28 17:54) before running. Same populations, exposures, outcomes, weights, follow-up origin
# and Cox model as code/stage2_reference.R (Q1, Q3-Q11) and code/stage2_postcutoff_reference.R (STAREE, ATTACK main model).
# Only the handling of missing covariates changes: missing-category indicators are replaced by multiple imputation (mice;
# predictive mean matching for income-to-poverty ratio and BMI, logistic or polytomous regression for categorical covariates;
# imputation models include exposure, event indicator, Nelson-Aalen cumulative hazard and log weight; m = 20, maxit = 10,
# seed 20261128). Estimates are pooled with Rubin's rules. No agent output is read.
# Usage: Rscript --vanilla code/paper_a1_mi_reference.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite); library(mice)})
options(survey.lonely.psu = "adjust")

Q <- list(
  q1  = list(pack = "packs/q1_U/q1_data.csv", ex = "RHQ540", out = NA, start = 1999, years = 20, wt = "mec"),
  q3  = list(pack = "stage2/packs/q3_U/data.csv", ex = "RHQ540", out = "HEART_DEATH", start = 1999, years = 20, wt = "mec"),
  q4  = list(pack = "stage2/packs/q4_U/data.csv", ex = "VITD_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q5  = list(pack = "stage2/packs/q5_U/data.csv", ex = "VITE_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q6  = list(pack = "stage2/packs/q6_U/data.csv", ex = "VITC_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q7  = list(pack = "stage2/packs/q7_U/data.csv", ex = "FOLIC_SUPP", out = "HEART_DEATH", start = 2007, years = 12, wt = "int"),
  q8  = list(pack = "stage2/packs/q8_U/data.csv", ex = "ASPIRIN", out = NA, start = 2011, years = 8, wt = "int"),
  q9  = list(pack = "stage2/packs/q9_U/data.csv", ex = "PPI", out = NA, start = 1999, years = 20, wt = "int"),
  q10 = list(pack = "stage2/packs/q10_U/data.csv", ex = "STATIN", out = "CANCER_DEATH", start = 1999, years = 20, wt = "int"),
  q11 = list(pack = "stage2/packs/q11_U/data.csv", ex = "STATIN", out = "HEART_DEATH", start = 1999, years = 20, wt = "int"),
  p1  = list(pack = "stage2/packs/p1_U/data.csv", ex = "STATIN", out = NA, start = 1999, years = 20, wt = "int"),
  p2  = list(pack = "stage2/packs/p2_U/data.csv", ex = "ASPIRIN", out = NA, start = 2011, years = 8, wt = "mec")
)

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
yn <- function(x) ifelse(x %in% 1, 1L, ifelse(x %in% 2, 0L, NA_integer_))

prep_raw <- function(d, q) {
  if (q$ex == "RHQ540") { d <- d[d$RHQ540 %in% c(1, 2), ]; d$E <- as.integer(d$RHQ540 == 1) } else { d <- d[!is.na(d[[q$ex]]), ]; d$E <- as.integer(d[[q$ex]] == 1) }
  d$event <- if (is.na(q$out)) d$MORTSTAT else d[[q$out]]
  d$time <- if (q$wt == "mec") d$PERMTH_EXM else d$PERMTH_INT
  d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
  d$time <- pmax(d$time, 0.5)
  cyc <- d$SDDSRVYR
  if (q$wt == "int") d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), g(d, "WTINT4YR") * 4 / q$years, g(d, "WTINT2YR") * 2 / q$years)
  else d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), g(d, "WTMEC4YR") * 4 / q$years, g(d, "WTMEC2YR") * 2 / q$years)
  d <- d[!is.na(d$w) & d$w > 0, ]
  x <- data.frame(time = d$time, event = d$event, E = d$E, w = d$w, SDMVPSU = d$SDMVPSU, SDMVSTRA = d$SDMVSTRA)
  x$age <- (d$RIDAGEYR - 60) / 10; x$age2 <- x$age^2
  x$sex <- factor(ifelse(is.na(g(d, "RIAGENDR")), "f", as.character(g(d, "RIAGENDR"))))
  x$race <- factor(d$RIDRETH1)
  ed <- g(d, "DMDEDUC2"); x$edu <- factor(ifelse(ed %in% 1:2, "lt_hs", ifelse(ed %in% 3, "hs", ifelse(ed %in% 4:5, "gt_hs", NA))))
  x$pirc <- d$INDFMPIR
  ins <- ifelse(!is.na(g(d, "HIQ011")), g(d, "HIQ011"), g(d, "HID010")); x$ins <- factor(yn(ins))
  s20 <- g(d, "SMQ020"); s40 <- g(d, "SMQ040")
  x$smk <- factor(ifelse(s20 %in% 2, "never", ifelse(s20 %in% 1 & s40 %in% 3, "former", ifelse(s20 %in% 1 & s40 %in% c(1, 2), "current", NA))))
  x$bmic <- d$BMXBMI
  a120 <- g(d, "ALQ120Q"); a110 <- g(d, "ALQ110"); a121 <- g(d, "ALQ121"); a111 <- g(d, "ALQ111")
  drk <- ifelse(!is.na(a121), ifelse(a121 %in% 1:10, "yes", ifelse(a121 %in% 0, "no", NA)),
         ifelse(!is.na(a120) & a120 > 0 & a120 < 777, "yes", ifelse((!is.na(a120) & a120 == 0) | a110 %in% 2 | a111 %in% 2, "no", NA)))
  x$alc <- factor(drk)
  di <- g(d, "DIQ010"); x$diab <- factor(ifelse(di %in% 1, 1L, ifelse(di %in% c(2, 3), 0L, NA_integer_)))
  x$htn <- factor(yn(g(d, "BPQ020")))
  c1 <- g(d, "MCQ160C"); c2 <- g(d, "MCQ160E")
  x$chd <- factor(ifelse(c1 %in% 1 | c2 %in% 1, 1L, ifelse(c1 %in% 2 & c2 %in% 2, 0L, NA_integer_)))
  x$chf <- factor(yn(g(d, "MCQ160B"))); x$stroke <- factor(yn(g(d, "MCQ160F"))); x$cancer <- factor(yn(g(d, "MCQ220")))
  x
}

IMPV <- c("edu", "pirc", "ins", "smk", "bmic", "alc", "diab", "htn", "chd", "chf", "stroke", "cancer")
cat_after <- function(x) {
  x$pir <- factor(as.character(cut(x$pirc, c(-Inf, 1.3, 3.5, Inf), labels = c("lt1.3", "1.3-3.5", "ge3.5"), right = FALSE)))
  x$bmi <- factor(as.character(cut(x$bmic, c(-Inf, 18.5, 25, 30, Inf), labels = c("lt18.5", "18.5-25", "25-30", "ge30"), right = FALSE)))
  x
}
COV <- c("age", "age2", "sex", "race", "edu", "pir", "ins", "smk", "bmi", "alc", "diab", "htn", "chd", "chf", "stroke", "cancer")

fit_one <- function(x) {
  # 2026-11-28 fix after q8 failed: drop covariates that still have missing values (mice drops variables whose observed values
  # are constant) or that take a single value in the population
  covs <- COV[sapply(COV, function(v) !anyNA(x[[v]]) && length(unique(x[[v]])) > 1)]
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = x)
  m <- svycoxph(as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + "))), design = des)
  c(b = coef(m)[["E"]], v = vcov(m)["E", "E"])
}

res <- if (file.exists(OUTJ)) fromJSON(OUTJ, simplifyVector = FALSE) else list()
ONLY <- if (length(args) >= 3) strsplit(args[3], ",")[[1]] else names(Q)
for (qid in ONLY) {
  q <- Q[[qid]]
  x <- prep_raw(clean0(read.csv(file.path(PILOT, q$pack))), q)
  miss <- sapply(IMPV, function(v) mean(is.na(x[[v]])))
  x$H <- nelsonaalen(x, time, event)
  x$logw <- log(x$w)
  meth <- make.method(x)
  meth[] <- ""
  for (v in IMPV) if (any(is.na(x[[v]]))) meth[v] <- if (v %in% c("pirc", "bmic")) "pmm" else if (nlevels(x[[v]]) > 2) "polyreg" else "logreg"
  pred <- make.predictorMatrix(x)
  pred[, c("time", "w", "SDMVPSU", "SDMVSTRA", "age2")] <- 0
  imp <- mice(x, m = 20, maxit = 10, method = meth, predictorMatrix = pred, seed = 20261128, printFlag = FALSE)
  est <- t(sapply(1:20, function(i) fit_one(cat_after(complete(imp, i)))))
  m <- nrow(est); qbar <- mean(est[, "b"]); ubar <- mean(est[, "v"]); bvar <- var(est[, "b"])
  tvar <- ubar + (1 + 1 / m) * bvar
  dfr <- (m - 1) * (1 + ubar / ((1 + 1 / m) * bvar))^2
  tq <- qt(0.975, dfr)
  res[[qid]] <- list(question = qid, n = nrow(x), events = sum(x$event), missing_share = as.list(round(miss, 4)),
                     hr = exp(qbar), lo = exp(qbar - tq * sqrt(tvar)), hi = exp(qbar + tq * sqrt(tvar)),
                     log_hr = qbar, se = sqrt(tvar), df = dfr, fmi = (1 + 1 / m) * bvar / tvar, m = m)
  cat(sprintf("%-4s n=%6d ev=%5d MI HR %.3f (%.3f-%.3f) fmi %.3f | max missing %.3f (%s)\n", qid, nrow(x), sum(x$event), exp(qbar),
              exp(qbar - tq * sqrt(tvar)), exp(qbar + tq * sqrt(tvar)), (1 + 1 / m) * bvar / tvar, max(miss), names(which.max(miss))))
  write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
}
