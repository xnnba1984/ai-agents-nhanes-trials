# Stage 2 add-on R (2026-11-28): PI reference analyses for the forecast packs, specified in review/STAGE2_PROTOCOL_ZH.md
# (2026-11-28 15:30) before any agent result was seen. No agent output is read. Same model as the stage-2 reference:
# survey-weighted Cox, covariates and missing categories as code/stage2_reference.R; interview weights, follow-up from the interview.
# R1 NorEx: leisure-time physical activity, cycles 1999-2018 (20 years). R2 SPIRRIT-HFpEF: spironolactone or eplerenone, 1999-2018.
# R3 Add-Aspirin: aspirin, cycles 2011-2018 (8 years); adds cancer site and years since diagnosis (<2, 2-4, 5-9, >=10, missing).
# Usage: Rscript --vanilla code/stage2_forecast_reference.R <pilot_root> <out_json>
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

prep <- function(pack, ex, start_cyc, years) {
  d <- clean0(read.csv(file.path(PILOT, "stage2/packs", pack, "data.csv")))
  d <- d[!is.na(d[[ex]]), ]
  d$E <- as.integer(d[[ex]] == 1)
  d$event <- d$MORTSTAT
  d$time <- d$PERMTH_INT
  d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
  d$time <- pmax(d$time, 0.5)
  cyc <- d$SDDSRVYR
  d$w <- ifelse(start_cyc == 1 & cyc %in% c(1, 2), g(d, "WTINT4YR") * 4 / years, g(d, "WTINT2YR") * 2 / years)
  d <- d[!is.na(d$w) & d$w > 0, ]
  covars(d)
}
fit_all <- function(d, label, extra = character(0)) {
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
d1 <- prep("r1_U", "LEISURE_PA", 1, 20); res$R1_NorEx <- fit_all(d1, "leisure-time MVPA vs none, self-reported heart attack, age 20-79")
d2 <- prep("r2_U", "MRA", 1, 20); res$R2_SPIRRIT <- fit_all(d2, "spironolactone or eplerenone vs none, self-reported heart failure, age >= 50")
d3 <- prep("r3_U", "ASPIRIN", 7, 8)
d3$site <- factor(d3$CANCER_SITE)
d3$ysd <- cat3(d3$YEARS_SINCE_DX, c(-Inf, 2, 5, 10, Inf), c("lt2", "2-4", "5-9", "ge10"))
res$R3_AddAspirin <- fit_all(d3, "aspirin vs none, cancer history, no CVD, 2011-2018, plus cancer site and years since diagnosis", c("site", "ysd"))
for (k in names(res)) { x <- res[[k]]; if (!is.null(x$hr)) cat(sprintf("%-14s n=%5d exp=%5d ev=%5d ev_exp=%4d HR %.3f (%.3f-%.3f)\n", k, x$n, x$n_exposed, x$events, x$events_exposed, x$hr, x$lo, x$hi)) }
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
