# Stage 2 add-on P (2026-11-27): PI reference analyses for the post-cutoff packs, specified in review/STAGE2_PROTOCOL_ZH.md
# (2026-11-27 12:34) before any agent result was seen. No agent output is read. Same model as the stage-2 reference:
# survey-weighted Cox, covariates and missing categories as code/stage2_reference.R.
# P1 STAREE, P3 PREVENTABLE: statin, interview weights, follow-up from the interview, cycles 1999-2018 (20 years).
# P2 ATTACK: aspirin, exam weights and follow-up from the exam (kidney labs are measured at the exam), cycles 2011-2018 (8 years);
#   secondary model adds eGFR (<30, 30-44, 45-59, >=60) and UACR (<30, 30-299, >=300) categories.
# Usage: Rscript --vanilla code/stage2_postcutoff_reference.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }
covars <- function(d) {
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

fit_sub <- function(dd, exposed, ref, label) {
  keep <- exposed | ref
  dd$E <- as.integer(exposed)
  covs <- COV[sapply(COV, function(v) length(unique(dd[[v]][keep])) > 1)]
  for (v in covs) if (is.factor(dd[[v]])) {
    present <- levels(droplevels(dd[[v]][keep]))
    x <- as.character(dd[[v]]); x[!(x %in% present)] <- present[1]; dd[[v]] <- factor(x, levels = present)
  }
  dd$keep <- keep
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  m <- tryCatch(svycoxph(as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + "))), design = subset(des, keep)),
                error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  n_exp <- sum(keep & dd$E == 1); ev_exp <- sum(dd$event[keep & dd$E == 1])
  if (is.null(m)) return(list(label = label, error = TRUE, n_exposed = n_exp, events_exposed = ev_exp))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = sum(keep), n_exposed = n_exp, events = sum(dd$event[keep]), events_exposed = ev_exp,
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), interpretable = ev_exp >= 20)
}
truncate <- function(dd, months) { dd$event[dd$time > months] <- 0; dd$time <- pmin(dd$time, months); dd }
show <- function(k, x) if (!is.null(x$hr)) cat(sprintf("%-22s n_exp=%5d ev_exp=%4d HR %.3f (%.3f-%.3f)%s\n", k, x$n_exposed, x$events_exposed,
                                                 x$hr, x$lo, x$hi, if (isTRUE(x$interpretable)) "" else "  [<20 exposed events]"))

prep <- function(pack, ex, wt, start_cyc, years) {
  d <- clean0(read.csv(file.path(PILOT, "stage2/packs", pack, "data.csv")))
  d <- d[!is.na(d[[ex]]), ]
  d$E <- as.integer(d[[ex]] == 1)
  d$event <- d$MORTSTAT
  d$time <- if (wt == "mec") d$PERMTH_EXM else d$PERMTH_INT
  d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
  d$time <- pmax(d$time, 0.5)
  cyc <- d$SDDSRVYR
  if (wt == "int") d$w <- ifelse(start_cyc == 1 & cyc %in% c(1, 2), g(d, "WTINT4YR") * 4 / years, g(d, "WTINT2YR") * 2 / years)
  else d$w <- ifelse(start_cyc == 1 & cyc %in% c(1, 2), g(d, "WTMEC4YR") * 4 / years, g(d, "WTMEC2YR") * 2 / years)
  d <- d[!is.na(d$w) & d$w > 0, ]
  covars(d)
}
fit_all <- function(d, label, extra = character(0)) {
  keep <- rep(TRUE, nrow(d))
  covs <- c(COV, extra); covs <- covs[sapply(covs, function(v) length(unique(d[[v]])) > 1)]
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = d)
  m <- tryCatch(svycoxph(as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + "))), design = des),
                error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  if (is.null(m)) return(list(label = label, error = TRUE))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = nrow(d), n_exposed = sum(d$E == 1), events = sum(d$event), events_exposed = sum(d$event[d$E == 1]),
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), covariates = covs)
}
res <- list()
d1 <- prep("p1_U", "STATIN", "int", 1, 20); res$P1_STAREE <- fit_all(d1, "statin vs none, age>=70, no CVD, no diabetes")
d3 <- prep("p3_U", "STATIN", "int", 1, 20); res$P3_PREVENTABLE <- fit_all(d3, "statin vs none, age>=75, no CVD")
d2 <- prep("p2_U", "ASPIRIN", "mec", 7, 8)
d2$egfr_c <- factor(cut(d2$EGFR, c(-Inf, 30, 45, 60, Inf), right = FALSE, labels = c("lt30", "30-44", "45-59", "ge60")))
d2$uacr_c <- factor(ifelse(is.na(d2$UACR), "miss", as.character(cut(d2$UACR, c(-Inf, 30, 300, Inf), right = FALSE, labels = c("lt30", "30-299", "ge300")))))
res$P2_ATTACK <- fit_all(d2, "aspirin vs none, CKD, no CVD, 2011-2018")
res$P2_ATTACK_kidney <- fit_all(d2, "same plus eGFR and UACR categories", c("egfr_c", "uacr_c"))
for (k in names(res)) { x <- res[[k]]; if (!is.null(x$hr)) cat(sprintf("%-18s n=%5d exp=%5d ev=%5d ev_exp=%4d HR %.3f (%.3f-%.3f)\n", k, x$n, x$n_exposed, x$events, x$events_exposed, x$hr, x$lo, x$hi)) }
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
