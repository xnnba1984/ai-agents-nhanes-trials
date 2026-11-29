# DHS mini-pilot reference analyses (PI side, written 2026-11-27 before any agent result; spec in review/STAGE2_PROTOCOL_ZH.md).
# Survey-weighted Poisson regression with log link (quasipoisson, design-based SE) for the prevalence ratio of the named exposure.
# Covariates: child age (natural spline, 4 df), sex, mother's education, wealth quintile, urban/rural, region, interview month;
# plus birth order and mother's age where available. Usage: Rscript code/dhs_reference.R <pilot_dhs> <out_json>
args <- commandArgs(TRUE); PD <- args[1]; OUT <- args[2]
suppressMessages({library(survey); library(splines); library(jsonlite)})
options(survey.lonely.psu = "adjust")
fit <- function(pack, ex, out, extra = character()) {
  f <- file.path(PD, "stage2", "packs", pack, "data.csv")
  if (!file.exists(f)) return(NULL)
  d <- read.csv(f)
  covs <- c("ns(AGE_MONTHS, 4)", "factor(SEX)", "factor(MOTHER_EDU)", "factor(WEALTH)", "factor(URBAN)", "factor(REGION)",
            "factor(INTERVIEW_MONTH)", extra)
  vars <- unique(c(ex, out, "AGE_MONTHS", "SEX", "MOTHER_EDU", "WEALTH", "URBAN", "REGION", "INTERVIEW_MONTH",
                   gsub("factor\\(|\\)", "", extra), "WEIGHT", "PSU", "STRATUM"))
  dd <- d[complete.cases(d[, vars]), ]
  des <- svydesign(ids = ~PSU, strata = ~STRATUM, weights = ~WEIGHT, nest = TRUE, data = dd)
  res <- list()
  for (lab in c("adjusted", "crude")) {
    rhs <- if (lab == "adjusted") paste(c(ex, covs), collapse = " + ") else ex
    m <- svyglm(as.formula(paste(out, "~", rhs)), design = des, family = quasipoisson(link = "log"))
    b <- coef(m)[ex]; se <- sqrt(vcov(m)[ex, ex])
    res[[lab]] <- list(rr = unname(exp(b)), lo = unname(exp(b - 1.96 * se)), hi = unname(exp(b + 1.96 * se)),
                       n = nrow(dd), cases = sum(dd[[out]]), exposed = sum(dd[[ex]]))
  }
  res
}
out <- list(
  DQ1_cookfuel_ARI = fit("dq1_U", "CLEAN_FUEL", "ARI", c("BIRTH_ORDER", "MOTHER_AGE")),
  DQ2_sanitation_stunting = fit("dq2_U", "SANIT_IMPROVED", "STUNTED", c("BIRTH_ORDER", "MOTHER_AGE")),
  DQ3_ITN_malaria = fit("dq3_U", "ITN", "MALARIA_RDT"))
out <- out[!sapply(out, is.null)]
write_json(out, OUT, auto_unbox = TRUE, digits = 6, pretty = TRUE)
for (k in names(out)) cat(k, sprintf("adjusted %.3f (%.3f-%.3f) crude %.3f n=%d", out[[k]]$adjusted$rr, out[[k]]$adjusted$lo,
                                     out[[k]]$adjusted$hi, out[[k]]$crude$rr, out[[k]]$adjusted$n), "\n")
