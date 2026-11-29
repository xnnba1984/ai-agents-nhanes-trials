# Stage 2 post-hoc, descriptive (2026-11-26, approved by the user): new-user restriction for Q1 (hormone therapy and
# all-cause death). Question: does the NHANES-vs-WHI gap shrink when the exposed group is restricted to women who
# started hormone therapy recently (the design that brought the Nurses' Health Study close to WHI, Hernan et al. 2008)?
# Specification fixed in this header and logged in review/STAGE2_PROTOCOL_ZH.md before the script was run.
#
# Data: packs/q1_U/q1_data.csv merged by SEQN with stage2/hrt_newuser_rhq.csv (code/stage2_hrt_newuser_extract.R).
# Population: women aged 50-79 at interview, cycles 1999-2012 (SDDSRVYR 1-7; later cycles lack the current-use items),
#   RHQ540 answered, valid follow-up. Exam weights, follow-up from the exam, subpopulation of the full design, same
#   covariates and missing categories as code/stage2_hrt_aligned.R.
# Hormone therapy = estrogen-only pills (RHQ554/558/560), estrogen+progestin pills (RHQ570/574/576), estrogen-only
#   patches (RHQ580/584/586), estrogen+progestin patches (RHQ596/600/602). Progestin-only pills and creams are not used.
#   Current user: any of RHQ558/574/584/600 = 1. Total duration (years) = sum over the formulations ever used of
#   quantity x unit (unit 1 = months, 2 = years; quantity 77 or 99 = missing); missing if any used formulation lacks it.
# Groups: NEVER (RHQ540 = 2); EVER (RHQ540 = 1); FORMER (ever, not current); NEW2 (current, total <= 2 y);
#   NEW5 (current, total <= 5 y); LONG (current, total > 5 y).
# Contrasts, each exposed group vs NEVER, same population: A NEW2, B NEW5, C LONG, D EVER (same-cycles benchmark),
#   E FORMER. Windows: follow-up to 18 years (primary; WHI pooled cumulative 0.99, 0.94-1.03) and to 6.3 years
#   (secondary; WHI intervention phase 1.01, 0.90-1.14). F: one model with categories NEVER (reference), FORMER,
#   current <= 2, (2, 5], (5, 10], > 10 years, current with unknown duration; 18-year window.
# Interpretation rules (fixed before running):
#   - Contrasts with fewer than 20 deaths in the exposed group are reported but not interpreted.
#   - Primary = A at 18 years; if A has fewer than 20 exposed deaths, B at 18 years becomes primary.
#   - "Gap shrinks": primary CI includes 0.99 and excludes D's point estimate, and C excludes 0.99 on the protective side.
#   - "Gap persists": primary upper bound < 0.99.
#   - Otherwise "inconclusive".
# Usage: Rscript --vanilla code/stage2_hrt_newuser.R <pilot_root> <out_json>
args <- commandArgs(trailingOnly = TRUE)
PILOT <- args[1]; OUTJ <- args[2]
.libPaths(c(file.path(PILOT, "env", "Rlib"), .libPaths()))
suppressPackageStartupMessages({library(survival); library(survey); library(jsonlite)})
options(survey.lonely.psu = "adjust")

g <- function(d, v) if (v %in% names(d)) d[[v]] else rep(NA, nrow(d))
clean0 <- function(d) { d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x }); d }
cat3 <- function(x, cuts, labs) { y <- as.character(cut(x, cuts, labels = labs, right = FALSE)); y[is.na(y)] <- "miss"; factor(y) }

d <- clean0(read.csv(file.path(PILOT, "packs/q1_U/q1_data.csv")))
r <- read.csv(file.path(PILOT, "stage2/hrt_newuser_rhq.csv"))
r$RHQ540 <- NULL
d <- merge(d, r, by = "SEQN", all.x = TRUE)
d <- d[d$RHQ540 %in% c(1, 2), ]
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
COV <- c("age", "age2", "race", "edu", "pir", "ins", "smk", "bmi", "alc", "diab", "htn", "chd", "chf", "stroke", "cancer")

# ---- exposure groups ----
FORM <- list(c("RHQ554", "RHQ558", "RHQ560Q", "RHQ560U"), c("RHQ570", "RHQ574", "RHQ576Q", "RHQ576U"),
             c("RHQ580", "RHQ584", "RHQ586Q", "RHQ586U"), c("RHQ596", "RHQ600", "RHQ602Q", "RHQ602U"))
cur <- rep(FALSE, nrow(d)); dur <- rep(0, nrow(d)); dur_ok <- rep(TRUE, nrow(d))
for (f in FORM) {
  used <- g(d, f[1]) %in% 1
  cur <- cur | (g(d, f[2]) %in% 1)
  q <- g(d, f[3]); u <- g(d, f[4]); q[q %in% c(77, 99)] <- NA
  y <- ifelse(u %in% 1, q / 12, ifelse(u %in% 2, q, NA))
  dur_ok <- dur_ok & !(used & is.na(y))
  dur <- dur + ifelse(used & !is.na(y), y, 0)
}
d$current <- cur; d$dur <- ifelse(dur_ok, dur, NA)
d$grp <- ifelse(d$RHQ540 == 2, "NEVER", ifelse(!d$current, "FORMER",
         ifelse(is.na(d$dur), "CUR_UNK", ifelse(d$dur <= 2, "CUR_LE2", ifelse(d$dur <= 5, "CUR_2_5", ifelse(d$dur <= 10, "CUR_5_10", "CUR_GT10"))))))
inpop <- d$RIDAGEYR >= 50 & d$RIDAGEYR < 80 & d$SDDSRVYR %in% 1:7

truncate <- function(dd, months) { dd$event[dd$time > months] <- 0; dd$time <- pmin(dd$time, months); dd }
prep_covs <- function(dd, keep) {
  covs <- COV[sapply(COV, function(v) length(unique(dd[[v]][keep])) > 1)]
  for (v in covs) if (is.factor(dd[[v]])) {  # levels absent inside the subpopulation would give all-zero columns there
    present <- levels(droplevels(dd[[v]][keep]))
    x <- as.character(dd[[v]]); x[!(x %in% present)] <- present[1]; dd[[v]] <- factor(x, levels = present)
  }
  list(dd = dd, covs = covs)
}
fit_bin <- function(dd, exposed, label) {
  keep <- inpop & (exposed | dd$grp == "NEVER")
  dd$E <- as.integer(exposed)
  p <- prep_covs(dd, keep); dd <- p$dd
  dd$keep <- keep
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  sub <- subset(des, keep)
  f <- as.formula(paste("Surv(time, event) ~ E +", paste(p$covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = sub), error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  n_exp <- sum(keep & dd$E == 1); ev_exp <- sum(dd$event[keep & dd$E == 1])
  if (is.null(m)) return(list(label = label, error = TRUE, n_exposed = n_exp, events_exposed = ev_exp))
  b <- coef(m)[["E"]]; se <- sqrt(vcov(m)["E", "E"])
  list(label = label, n = sum(keep), n_exposed = n_exp, events = sum(dd$event[keep]), events_exposed = ev_exp,
       hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se), interpretable = ev_exp >= 20)
}
fit_cat <- function(dd, label) {
  keep <- inpop
  p <- prep_covs(dd, keep); dd <- p$dd
  lev <- c("NEVER", "FORMER", "CUR_LE2", "CUR_2_5", "CUR_5_10", "CUR_GT10", "CUR_UNK")
  dd$G <- factor(dd$grp, levels = lev); dd$keep <- keep
  des <- svydesign(id = ~SDMVPSU, strata = ~SDMVSTRA, weights = ~w, nest = TRUE, data = dd)
  sub <- subset(des, keep)
  f <- as.formula(paste("Surv(time, event) ~ G +", paste(p$covs, collapse = " + ")))
  m <- tryCatch(svycoxph(f, design = sub), error = function(e) { cat("  error in", label, ":", conditionMessage(e), "\n"); NULL })
  out <- list(label = label)
  for (l in lev[-1]) {
    k <- keep & dd$grp == l
    row <- list(n = sum(k), events = sum(dd$event[k]))
    nm <- paste0("G", l)
    if (!is.null(m) && nm %in% names(coef(m))) {
      b <- coef(m)[[nm]]; se <- sqrt(vcov(m)[nm, nm])
      row <- c(row, list(hr = exp(b), lo = exp(b - 1.96 * se), hi = exp(b + 1.96 * se)))
    }
    out[[l]] <- row
  }
  out$NEVER <- list(n = sum(keep & dd$grp == "NEVER"), events = sum(dd$event[keep & dd$grp == "NEVER"]))
  out
}

# ---- descriptive counts (population, full follow-up) ----
tab <- lapply(split(seq_len(nrow(d))[inpop], d$grp[inpop]), function(i) list(n = length(i), deaths = sum(d$event[i]),
         median_age = median(d$RIDAGEYR[i]), weighted_share = sum(d$w[i]) / sum(d$w[inpop])))
cat("Population: women 50-79, cycles 1999-2012, n =", sum(inpop), "\n")
for (k in names(tab)) cat(sprintf("  %-9s n=%5d deaths=%4d median age %.0f weighted share %.3f\n", k, tab[[k]]$n, tab[[k]]$deaths, tab[[k]]$median_age, tab[[k]]$weighted_share))

res <- list(counts = tab)
for (win in list(list(tag = "18y", m = 18 * 12, trial = c(0.99, 0.94, 1.03)), list(tag = "6.3y", m = round(6.3 * 12), trial = c(1.01, 0.90, 1.14)))) {
  dd <- truncate(d, win$m)
  cur2 <- dd$grp == "CUR_LE2"; cur5 <- dd$grp %in% c("CUR_LE2", "CUR_2_5"); long <- dd$grp %in% c("CUR_5_10", "CUR_GT10")
  res[[paste0("A_NEW2_", win$tag)]] <- fit_bin(dd, cur2, paste("current, total use <= 2 years vs never,", win$tag))
  res[[paste0("B_NEW5_", win$tag)]] <- fit_bin(dd, cur5, paste("current, total use <= 5 years vs never,", win$tag))
  res[[paste0("C_LONG_", win$tag)]] <- fit_bin(dd, long, paste("current, total use > 5 years vs never,", win$tag))
  res[[paste0("D_EVER_", win$tag)]] <- fit_bin(dd, dd$grp != "NEVER", paste("ever vs never (same cycles and ages),", win$tag))
  res[[paste0("E_FORMER_", win$tag)]] <- fit_bin(dd, dd$grp == "FORMER", paste("former vs never,", win$tag))
  for (k in grep(win$tag, names(res), value = TRUE, fixed = TRUE)) res[[k]]$trial <- win$trial
}
res$F_categories_18y <- fit_cat(truncate(d, 18 * 12), "categories vs never, 18y")

# ---- pre-specified interpretation ----
A <- res$A_NEW2_18y; B <- res$B_NEW5_18y; C <- res$C_LONG_18y; D <- res$D_EVER_18y
P <- if (isTRUE(A$interpretable)) A else B
pname <- if (isTRUE(A$interpretable)) "A_NEW2_18y" else "B_NEW5_18y"
verdict <- if (!isTRUE(P$interpretable) || is.null(P$hr)) "not interpretable (fewer than 20 exposed deaths)" else
  if (P$lo <= 0.99 && P$hi >= 0.99 && !(P$lo <= D$hr && P$hi >= D$hr) && !is.null(C$hi) && C$hi < 0.99) "gap shrinks" else
  if (P$hi < 0.99) "gap persists" else "inconclusive"
res$interpretation <- list(primary = pname, verdict = verdict)

for (k in names(res)) {
  x <- res[[k]]
  if (!is.null(x$hr)) cat(sprintf("%-14s n_exp=%5d ev_exp=%4d HR %.3f (%.3f-%.3f)%s | trial %.2f\n", k, x$n_exposed, x$events_exposed,
                                  x$hr, x$lo, x$hi, if (isTRUE(x$interpretable)) "" else "  [<20 exposed deaths]", x$trial[1]))
}
cat("F categories (18y):\n")
for (l in setdiff(names(res$F_categories_18y), "label")) { x <- res$F_categories_18y[[l]]
  cat(sprintf("  %-9s n=%5d deaths=%4d %s\n", l, x$n, x$events, if (is.null(x$hr)) "" else sprintf("HR %.3f (%.3f-%.3f)", x$hr, x$lo, x$hi))) }
cat("Primary:", pname, "| verdict:", verdict, "\n")
write_json(res, OUTJ, auto_unbox = TRUE, digits = 6, pretty = TRUE)
