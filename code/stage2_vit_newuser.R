# Stage 2 post hoc, descriptive (2026-12-08, approved by the user): recent-initiator restriction for the vitamin D (q4),
# vitamin E (q5), and vitamin C (q6) questions, parallel to the hormone therapy analysis in code/stage2_hrt_newuser.R.
# Question: does the NHANES-vs-trial gap shrink when the exposed group is restricted to participants who started the
# supplement recently? Specification fixed in this header and logged in DECISIONS_ZH.md before the script was run.
#
# Data: the reference-analysis packs (stage2/packs/q4_U, q5_U, q6_U) merged by SEQN with stage2/vit_newuser_dur.csv
#   (code/stage2_vit_newuser_extract.py: longest known DSD090 duration over the nutrient-containing products).
# Population, weights, follow-up, covariates, and comparator are those of the reference analysis (code/stage2_reference.R,
#   function prep copied unchanged): q4 adults >= 50, q5 adults >= 55, q6 adults >= 50; cycles 2007-2018; interview
#   weights; follow-up from the interview; death from any cause. Comparator UNEXP: exposure = 0 (supplemental intake of
#   the nutrient below the threshold, including no supplement use). The design is built on the full pack and each contrast
#   is a subpopulation of it.
# Exposed groups (exposure = 1, that is, at or above the threshold dose):
#   NEW1  every nutrient-containing product taken for <= 365 days (primary);
#   NEW6M every nutrient-containing product taken for <= 182 days (secondary; avoids the heaping of answers at 1 year);
#   LONG  at least one nutrient-containing product taken for > 365 days;
#   UNK   no known duration > 365 days and at least one product with missing duration (counted, not modeled);
#   ALL   all exposed (reproduces the reference hazard ratio; check).
# Contrasts, each vs UNEXP, full follow-up: A NEW1 (primary), B NEW6M, C LONG, D ALL.
# Interpretation rules (fixed before running):
#   - Contrasts with fewer than 20 deaths in the exposed group are reported but not interpreted.
#   - For each vitamin, the primary estimate "moves toward the trial" if |log(HR_A) - log(HR_trial)| is smaller than
#     |log(HR_D) - log(HR_trial)|; otherwise "does not move toward the trial". Confidence intervals are reported with it.
# Trial hazard ratios (Table 1): VITAL 0.99 (vitamin D), HOPE 1.00 (vitamin E), PHS II 1.07 (vitamin C).
# Usage: Rscript --vanilla code/stage2_vit_newuser.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }

# ---- prep: copied unchanged from code/stage2_reference.R ----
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

prep_covs <- function(dd, keep) {   # as in code/stage2_hrt_newuser.R
  covs <- COV[sapply(COV, function(v) length(unique(dd[[v]][keep])) > 1)]
  for (v in covs) if (is.factor(dd[[v]])) {
    present <- levels(droplevels(dd[[v]][keep]))
    x <- as.character(dd[[v]]); x[!(x %in% present)] <- present[1]; dd[[v]] <- factor(x, levels = present)
  }
  list(dd = dd, covs = covs)
}
fit_bin <- function(dd, exposed, label) {
  keep <- exposed | dd$grp == "UNEXP"
  dd$X <- as.integer(exposed)
  p <- prep_covs(dd, keep); dd <- p$dd
  dd$keep <- keep
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  sub <- subset(des, keep)
  f <- as.formula(paste("Surv(time, event) ~ X +", paste(p$covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = sub), error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  n_exp <- sum(keep & dd$X == 1); ev_exp <- sum(dd$event[keep & dd$X == 1])
  if (is.null(m)) return(list(label = label, error = TRUE, n_exposed = n_exp, events_exposed = ev_exp))
  b <- coef(m)[["X"]]; se <- sqrt(vcov(m)["X", "X"])
  list(label = label, n = sum(keep), n_exposed = n_exp, events = sum(dd$event[keep]), events_exposed = ev_exp,
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), interpretable = ev_exp >= 20)
}

Q <- list(
  q4 = list(pack = "stage2/packs/q4_U/data.csv", ex = "VITD_SUPP", out = NA, start = 2007, years = 12, wt = "int", X = "D", trial = 0.99),
  q5 = list(pack = "stage2/packs/q5_U/data.csv", ex = "VITE_SUPP", out = NA, start = 2007, years = 12, wt = "int", X = "E", trial = 1.00),
  q6 = list(pack = "stage2/packs/q6_U/data.csv", ex = "VITC_SUPP", out = NA, start = 2007, years = 12, wt = "int", X = "C", trial = 1.07)
)
dur <- read.csv(file.path(PILOT, "stage2/vit_newuser_dur.csv"))
res <- list()
for (qid in names(Q)) {
  q <- Q[[qid]]; X <- q$X
  d <- prep(clean0(read.csv(file.path(PILOT, q$pack))), q)
  du <- dur[, c("SEQN", paste0(X, c("_N", "_MAXDUR", "_MISS")))]; names(du) <- c("SEQN", "NPROD", "MAXDUR", "MISS")
  d <- merge(d, du, by = "SEQN", all.x = TRUE)
  long <- !is.na(d$MAXDUR) & d$MAXDUR > 365
  unk <- !long & (is.na(d$MISS) | d$MISS > 0 | is.na(d$MAXDUR))
  d$grp <- ifelse(d$E == 0, "UNEXP", ifelse(long, "LONG", ifelse(unk, "UNK", ifelse(d$MAXDUR <= 182, "NEW6M", "NEW7_12M"))))
  cnt <- lapply(split(seq_len(nrow(d)), d$grp), function(i) list(n = length(i), deaths = sum(d$event[i]),
                weighted_share = sum(d$w[i]) / sum(d$w)))
  cat(sprintf("%s (%s): n = %d\n", qid, q$ex, nrow(d)))
  for (k in names(cnt)) cat(sprintf("  %-9s n=%5d deaths=%4d weighted share %.3f\n", k, cnt[[k]]$n, cnt[[k]]$deaths, cnt[[k]]$weighted_share))
  out <- list(question = qid, exposure = q$ex, trial = q$trial, counts = cnt)
  out$A_NEW1 <- fit_bin(d, d$grp %in% c("NEW6M", "NEW7_12M"), "exposed, every nutrient-containing product <= 365 days vs unexposed")
  out$B_NEW6M <- fit_bin(d, d$grp == "NEW6M", "exposed, every nutrient-containing product <= 182 days vs unexposed")
  out$C_LONG <- fit_bin(d, d$grp == "LONG", "exposed, a nutrient-containing product > 365 days vs unexposed")
  out$D_ALL <- fit_bin(d, d$E == 1, "all exposed vs unexposed (reference check)")
  A <- out$A_NEW1; D <- out$D_ALL
  out$interpretation <- if (!isTRUE(A$interpretable) || is.null(A$hr)) "not interpretable (fewer than 20 exposed deaths)" else
    if (abs(log(A$hr) - log(q$trial)) < abs(log(D$hr) - log(q$trial))) "moves toward the trial" else "does not move toward the trial"
  for (k in c("A_NEW1", "B_NEW6M", "C_LONG", "D_ALL")) { x <- out[[k]]
    if (!is.null(x$hr)) cat(sprintf("  %-8s n_exp=%5d ev_exp=%4d HR %.3f (%.3f-%.3f)%s | trial %.2f\n", k, x$n_exposed, x$events_exposed,
                                    x$hr, x$lo, x$hi, if (isTRUE(x$interpretable)) "" else "  [<20 exposed deaths]", q$trial)) }
  cat("  interpretation:", out$interpretation, "\n")
  res[[qid]] <- out
}
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
