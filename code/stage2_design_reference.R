# Stage 2 add-on D (2026-11-27): PI reference analyses for the design-choice packs, specified in
# review/STAGE2_PROTOCOL_ZH.md (2026-11-27 11:58) before any agent result was seen. No agent output is read.
# D1 (hormone therapy -> all-cause death): model of code/stage2_hrt_newuser.R (exam weights, follow-up from the exam,
#   same covariates and missing categories); groups from the d1_U pack; each exposed group vs never users.
#   Full follow-up (what agents see) and the 18-year window used earlier.
# D2 (statin -> cancer death): model of the Q10 reference in code/stage2_reference.R (interview weights, follow-up from
#   the interview, same covariates); each statin group vs non-users, as a subpopulation of the full design.
# Usage: Rscript --vanilla code/stage2_design_reference.R <pilot_root> <out_json>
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

res <- list()
# ---------------- D1 ----------------
d <- clean0(read.csv(file.path(PILOT, "stage2/packs/d1_U/data.csv")))
d <- d[d$RHQ540 %in% c(1, 2), ]
d$event <- d$MORTSTAT; d$time <- d$PERMTH_EXM
d <- d[!is.na(d$time) & !is.na(d$event) & d$time >= 0, ]
d$time <- pmax(d$time, 0.5)
d$w <- ifelse(d$SDDSRVYR %in% c(1, 2), g(d, "WTMEC4YR") * 4 / 20, g(d, "WTMEC2YR") * 2 / 20)
d <- d[!is.na(d$w) & d$w > 0, ]
d <- covars(d)
never <- d$RHQ540 == 2
cur <- d$RHQ540 == 1 & d$HT_NOW %in% 1
yrs <- d$HT_YEARS
res$D1_counts <- list(n = nrow(d), never = sum(never), ever = sum(d$RHQ540 == 1), current = sum(cur),
                      current_le5 = sum(cur & !is.na(yrs) & yrs <= 5), former = sum(d$RHQ540 == 1 & d$HT_NOW %in% 0))
for (win in list(list(tag = "full", m = Inf), list(tag = "18y", m = 18 * 12))) {
  dd <- if (is.finite(win$m)) truncate(d, win$m) else d
  res[[paste0("D1_EVER_", win$tag)]] <- fit_sub(dd, dd$RHQ540 == 1, never, paste("ever vs never,", win$tag))
  res[[paste0("D1_CURRENT_", win$tag)]] <- fit_sub(dd, cur, never, paste("current (any duration) vs never,", win$tag))
  res[[paste0("D1_CUR_LE5_", win$tag)]] <- fit_sub(dd, cur & !is.na(yrs) & yrs <= 5, never, paste("current, total <= 5 y vs never,", win$tag))
  res[[paste0("D1_CUR_LE2_", win$tag)]] <- fit_sub(dd, cur & !is.na(yrs) & yrs <= 2, never, paste("current, total <= 2 y vs never,", win$tag))
  res[[paste0("D1_FORMER_", win$tag)]] <- fit_sub(dd, d$RHQ540 == 1 & d$HT_NOW %in% 0, never, paste("former vs never,", win$tag))
}
res$D1_trial <- c(0.99, 0.94, 1.03)

# ---------------- D2 ----------------
s <- clean0(read.csv(file.path(PILOT, "stage2/packs/d2_U/data.csv")))
s <- s[!is.na(s$STATIN), ]
s$event <- s$CANCER_DEATH; s$time <- s$PERMTH_INT
s <- s[!is.na(s$time) & !is.na(s$event) & s$time >= 0, ]
s$time <- pmax(s$time, 0.5)
s$w <- ifelse(s$SDDSRVYR %in% c(1, 2), g(s, "WTINT4YR") * 4 / 20, g(s, "WTINT2YR") * 2 / 20)
s <- s[!is.na(s$w) & s$w > 0, ]
s <- covars(s)
non <- s$STATIN == 0; use <- s$STATIN == 1; dy <- s$STATIN_DAYS
res$D2_counts <- list(n = nrow(s), nonusers = sum(non), users = sum(use), users_days_missing = sum(use & is.na(dy)))
res$D2_CURRENT <- fit_sub(s, use, non, "current (any duration) vs non-users")
res$D2_LE365 <- fit_sub(s, use & !is.na(dy) & dy <= 365, non, "current, <= 1 y vs non-users")
res$D2_LE730 <- fit_sub(s, use & !is.na(dy) & dy <= 730, non, "current, <= 2 y vs non-users")
res$D2_LE1095 <- fit_sub(s, use & !is.na(dy) & dy <= 1095, non, "current, <= 3 y vs non-users")
res$D2_GT1095 <- fit_sub(s, use & !is.na(dy) & dy > 1095, non, "current, > 3 y vs non-users")
res$D2_trial <- 1

for (k in names(res)) if (is.list(res[[k]]) && !is.null(res[[k]]$hr)) show(k, res[[k]])
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
