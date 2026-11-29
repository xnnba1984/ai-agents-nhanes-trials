# Stage 2 exploratory: hormone therapy (Q1) reference analysis aligned with the WHI trial population.
# Specifications written in review/STAGE2_PROTOCOL_ZH.md (log entry 2026-11-25 22:57) before this script was run.
# Same model as code/stage2_reference.R (exam weights, follow-up from the exam, same covariates with missing
# categories). Age strata use subpopulation analysis on the full design.
# Usage: Rscript code/stage2_hrt_aligned.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }

d <- clean0(read.csv(file.path(PILOT, "packs/q1_U/q1_data.csv")))
r <- read.csv(file.path(PILOT, "stage2/hrt_rhq060.csv"))
r$RHQ060[r$RHQ060 > 100] <- NA          # 777 refused, 999 don't know
d <- merge(d, r, by = "SEQN", all.x = TRUE)
d <- d[d$RHQ540 %in% c(1, 2), ]
d$E <- as.integer(d$RHQ540 == 1)
d$event <- d$MORTSTAT
d$time <- d$PERMTH_EXM
d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
d$time <- pmax(d$time, 0.5)
cyc <- d$SDDSRVYR
d$w <- ifelse(cyc %in% c(1, 2), g(d, "WTMEC4YR") * 4 / 20, g(d, "WTMEC2YR") * 2 / 20)
d <- d[!is.na(d$w) & d$w > 0, ]
d$age <- (d$RIDAGEYR - 60) / 10; d$age2 <- d$age^2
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
d$agegrp <- cut(d$RIDAGEYR, c(50, 60, 70, 80, Inf), right = FALSE, labels = c("50-59", "60-69", "70-79", "80+"))
d$ysm <- d$RIDAGEYR - d$RHQ060
COV <- c("age", "age2", "race", "edu", "pir", "ins", "smk", "bmi", "alc", "diab", "htn", "chd", "chf", "stroke", "cancer")

truncate <- function(dd, months) { dd$event[dd$time > months] <- 0; dd$time <- pmin(dd$time, months); dd }
fit_sub <- function(dd, keep, label) {
  dd$keep <- keep
  covs <- COV[sapply(COV, function(v) length(unique(dd[[v]][dd$keep])) > 1)]
  for (v in covs) if (is.factor(dd[[v]])) {  # levels absent inside the subpopulation would give all-zero columns there
    present <- levels(droplevels(dd[[v]][dd$keep]))
    x <- as.character(dd[[v]]); x[!(x %in% present)] <- present[1]; dd[[v]] <- factor(x, levels = present)
  }
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  sub <- subset(des, keep)
  f <- as.formula(paste("Surv(time, event) ~ E +", paste(covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = sub), error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  if (is.null(m)) return(list(label = label, error = TRUE))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = sum(keep), n_exposed = sum(keep & dd$E == 1), events = sum(dd$event[keep]),
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se))
}

d18 <- truncate(d, 18 * 12)
d63 <- truncate(d, round(6.3 * 12))
a5079 <- d$RIDAGEYR >= 50 & d$RIDAGEYR < 80
res <- list(
  S0_all_women_50plus_18y = fit_sub(d18, rep(TRUE, nrow(d18)), "all women 50+, follow-up to 18 years"),
  S1_50_79_18y = fit_sub(d18, a5079, "50-79, follow-up to 18 years"),
  S2_60_79_18y = fit_sub(d18, d$RIDAGEYR >= 60 & d$RIDAGEYR < 80, "60-79, follow-up to 18 years"),
  S3_50_59_18y = fit_sub(d18, d$agegrp %in% "50-59", "50-59, follow-up to 18 years"),
  S3b_60_69_18y = fit_sub(d18, d$agegrp %in% "60-69", "60-69, follow-up to 18 years"),
  S3c_70_79_18y = fit_sub(d18, d$agegrp %in% "70-79", "70-79, follow-up to 18 years"),
  S4_50_79_ysm10_18y = fit_sub(d18, a5079 & !is.na(d$ysm) & d$ysm >= 10, "50-79 and 10+ years since last period, follow-up to 18 years"),
  S5_50_79_6y = fit_sub(d63, a5079, "50-79, follow-up to 6.3 years"),
  S5a_50_59_6y = fit_sub(d63, d$agegrp %in% "50-59", "50-59, follow-up to 6.3 years"),
  S5b_60_69_6y = fit_sub(d63, d$agegrp %in% "60-69", "60-69, follow-up to 6.3 years"),
  S5c_70_79_6y = fit_sub(d63, d$agegrp %in% "70-79", "70-79, follow-up to 6.3 years"),
  S6_50_79_18y_complete_bmi_alc = fit_sub(d18, a5079 & d$bmi != "miss" & d$alc != "miss", "50-79, complete BMI and alcohol, follow-up to 18 years")
)
trial <- list(S1_50_79_18y = c(0.99, 0.94, 1.03), S2_60_79_18y = NULL, S3_50_59_18y = c(0.89, 0.79, 1.01),
              S3b_60_69_18y = c(0.98, 0.91, 1.05), S3c_70_79_18y = c(1.03, 0.96, 1.10), S5_50_79_6y = c(1.01, 0.90, 1.14),
              S5a_50_59_6y = c(0.69, 0.51, 0.94), S5b_60_69_6y = c(1.04, 0.87, 1.25), S5c_70_79_6y = c(1.13, 0.94, 1.36))
for (k in names(res)) {
  x <- res[[k]]; t <- trial[[k]]
  if (!is.null(t)) res[[k]]$trial <- t
  if (isTRUE(x$error)) { cat(k, "error\n"); next }
  cat(sprintf("%-32s n=%5d exp=%4d ev=%4d HR %.3f (%.3f-%.3f)%s\n", k, x$n, x$n_exposed, x$events, x$hr, x$lo, x$hi,
              if (is.null(t)) "" else sprintf("  | trial %.2f (%.2f-%.2f)", t[1], t[2], t[3])))
}
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
