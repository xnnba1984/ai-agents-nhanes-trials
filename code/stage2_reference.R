# Stage 2 reference analyses (PI team), pre-specified in review/STAGE2_PROTOCOL_ZH.md section 5.
# Survey-weighted Cox models on the same data the agents receive (unmasked packs), no agent results used.
# Usage: Rscript code/stage2_reference.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

Q <- list(
  # 2026-11-25 data audit D2: RHQ540 is collected at the MEC, so Q1 and Q3 use exam weights and follow-up from the exam;
  # the interview-weight versions are kept as q1_int and q3_int for comparison
  q1  = list(pack = "packs/q1_U/q1_data.csv", ex = "RHQ540", out = NA, start = 1999, years = 20, wt = "mec"),
  q3  = list(pack = "stage2/packs/q3_U/data.csv", ex = "RHQ540", out = "HEART_DEATH", start = 1999, years = 20, wt = "mec"),
  q1_int = list(pack = "packs/q1_U/q1_data.csv", ex = "RHQ540", out = NA, start = 1999, years = 20, wt = "int"),
  q3_int = list(pack = "stage2/packs/q3_U/data.csv", ex = "RHQ540", out = "HEART_DEATH", start = 1999, years = 20, wt = "int"),
  q4  = list(pack = "stage2/packs/q4_U/data.csv", ex = "VITD_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q5  = list(pack = "stage2/packs/q5_U/data.csv", ex = "VITE_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q6  = list(pack = "stage2/packs/q6_U/data.csv", ex = "VITC_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q7  = list(pack = "stage2/packs/q7_U/data.csv", ex = "FOLIC_SUPP", out = "HEART_DEATH", start = 2007, years = 12, wt = "int"),
  q8  = list(pack = "stage2/packs/q8_U/data.csv", ex = "ASPIRIN", out = NA, start = 2011, years = 8, wt = "int"),
  q9  = list(pack = "stage2/packs/q9_U/data.csv", ex = "PPI", out = NA, start = 1999, years = 20, wt = "int"),
  q10 = list(pack = "stage2/packs/q10_U/data.csv", ex = "STATIN", out = "CANCER_DEATH", start = 1999, years = 20, wt = "int"),
  q11 = list(pack = "stage2/packs/q11_U/data.csv", ex = "STATIN", out = "HEART_DEATH", start = 1999, years = 20, wt = "int"),
  q12 = list(pack = "stage2/packs/q12_U/data.csv", ex = "VITD_SUFF", out = NA, start = 2001, years = 18, wt = "mec"),
  # data audit D1: sensitivity packs with supplement users whose products lack the nutrient coded as unexposed
  q4f = list(pack = "stage2/packs/q4f_U/data.csv", ex = "VITD_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q6f = list(pack = "stage2/packs/q6f_U/data.csv", ex = "VITC_SUPP", out = NA, start = 2007, years = 12, wt = "int"),
  q7f = list(pack = "stage2/packs/q7f_U/data.csv", ex = "FOLIC_SUPP", out = "HEART_DEATH", start = 2007, years = 12, wt = "int")
)

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
# Fix (2026-11-25, after first run): numeric zeros from the SAS transport files arrive as about 5.4e-79
# (e.g., ALQ120Q = 0 "did not drink in past year", WTMEC2YR = 0 for participants not examined). Set them to 0.
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }

prep <- function(d, q) {
  if (q$ex == "RHQ540") { d <- d[d$RHQ540 %in% c(1, 2), ]; d$E <- as.integer(d$RHQ540 == 1) } else { d <- d[!is.na(d[[q$ex]]), ]; d$E <- as.integer(d[[q$ex]] == 1) }
  d$event <- if (is.na(q$out)) d$MORTSTAT else d[[q$out]]
  d$time <- if (q$wt == "mec") d$PERMTH_EXM else d$PERMTH_INT
  d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
  d$time <- pmax(d$time, 0.5)
  cyc <- d$SDDSRVYR
  if (q$wt == "int") {
    w4 <- g(d, "WTINT4YR"); w2 <- g(d, "WTINT2YR")
    d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), w4 * 4 / q$years, w2 * 2 / q$years)
  } else {
    m4 <- g(d, "WTMEC4YR"); m2 <- g(d, "WTMEC2YR")
    d$w <- ifelse(q$start == 1999 & cyc %in% c(1, 2), m4 * 4 / q$years, m2 * 2 / q$years)
  }
  d <- d[!is.na(d$w) & d$w > 0, ]
  d$age <- (d$RIDAGEYR - 60) / 10; d$age2 <- d$age^2
  d$sex <- factor(ifelse(is.na(g(d, "RIAGENDR")), "f", as.character(g(d, "RIAGENDR"))))
  d$race <- factor(d$RIDRETH1)
  ed <- g(d, "DMDEDUC2"); d$edu <- factor(ifelse(ed %in% 1:2, "lt_hs", ifelse(ed %in% 3, "hs", ifelse(ed %in% 4:5, "gt_hs", "miss"))))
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

fit <- function(d, label) {
  covs <- COV[sapply(COV, function(v) length(unique(d[[v]])) > 1)]
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = d)
  f <- as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = des), error = function(e) NULL)
  if (is.null(m)) return(list(label = label, error = TRUE))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = nrow(d), events = sum(d$event), events_E1 = sum(d$event[d$E == 1]),
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), log_hr = b, se = se, covariates = covs)
}

evalue <- function(hr, lo, hi, common) {
  conv <- function(h) if (common) (1 - 0.5^sqrt(h)) / (1 - 0.5^sqrt(1 / h)) else h
  rr <- conv(hr); if (rr < 1) rr <- 1 / rr
  e_pt <- rr + sqrt(rr * (rr - 1))
  lim <- if (hr < 1) hi else lo
  rl <- conv(lim); e_ci <- if ((hr < 1 && lim >= 1) || (hr > 1 && lim <= 1)) 1 else { if (rl < 1) rl <- 1 / rl; rl + sqrt(rl * (rl - 1)) }
  list(point = e_pt, ci = e_ci)
}

res <- list()
for (qid in names(Q)) {
  q <- Q[[qid]]
  d <- prep(clean0(read.csv(file.path(PILOT, q$pack))), q)
  main <- fit(d, "main")
  d2 <- d[d$time > 24, ]; d2$time <- d2$time - 24
  d5 <- d[d$time > 60, ]; d5$time <- d5$time - 60
  dE <- d; dE$event[dE$time > 60] <- 0; dE$time <- pmin(dE$time, 60)
  out <- list(question = qid, main = main,
              excl_2y = fit(d2, "exclude first 24 months"),
              excl_5y = fit(d5, "exclude first 60 months (= HR after 5 years)"),
              first_5y = fit(dE, "follow-up truncated at 60 months (HR in first 5 years)"))
  if (!isTRUE(main$error)) out$evalue <- evalue(main$hr, main$lo, main$hi, common = mean(d$event) > 0.15)
  res[[qid]] <- out
  cat(sprintf("%s main HR %.3f (%.3f-%.3f) n=%d events=%d | >5y %s | <=5y %s\n", qid, main$hr, main$lo, main$hi, main$n, main$events,
              ifelse(isTRUE(out$excl_5y$error), "err", sprintf("%.3f", out$excl_5y$hr)),
              ifelse(isTRUE(out$first_5y$error), "err", sprintf("%.3f", out$first_5y$hr))))
}
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
