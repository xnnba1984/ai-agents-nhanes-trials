# Stage 2 post-hoc (2026-11-26, user-approved): extract hormone-therapy current use and duration from the raw NHANES
# RHQ files for the new-user restriction of Q1 (code/stage2_hrt_newuser.R). Reads only RHQ files: no outcomes.
# Pseudo-zeros from the SAS transport format (|x| < 1e-30) are set to 0.
# Usage: Rscript --vanilla code/stage2_hrt_newuser_extract.R <nhanes_root> <out_csv>
args <- commandArgs(TRUE); root <- args[1]; out <- args[2]
V <- c("RHQ540", "RHQ554", "RHQ558", "RHQ560Q", "RHQ560U", "RHQ570", "RHQ574", "RHQ576Q", "RHQ576U",
       "RHQ580", "RHQ584", "RHQ586Q", "RHQ586U", "RHQ596", "RHQ600", "RHQ602Q", "RHQ602U",
       "RHQ556", "RHQ572", "RHQ582", "RHQ598")
files <- sort(list.files(root, pattern = "^RHQ.*\\.xpt$", recursive = TRUE, full.names = TRUE))
all <- list()
for (f in files) {
  d <- foreign::read.xport(f)
  d[] <- lapply(d, function(x) { if (is.numeric(x)) x[!is.na(x) & abs(x) < 1e-30] <- 0; x })
  for (v in setdiff(V, names(d))) d[[v]] <- NA
  d$file <- basename(f)
  all[[f]] <- d[, c("SEQN", V, "file")]
  miss <- setdiff(V, names(foreign::read.xport(f)))
  cat(sprintf("%-10s n=%5d | current-use items %s | missing: %s\n", basename(f), nrow(d),
              if (all(c("RHQ558", "RHQ574", "RHQ584", "RHQ600") %in% miss)) "ABSENT" else "present", paste(miss, collapse = " ")))
}
r <- do.call(rbind, all)
for (q in c("RHQ560Q", "RHQ576Q", "RHQ586Q", "RHQ602Q")) { cat(q, "values >= 60: "); print(table(r[[q]][!is.na(r[[q]]) & r[[q]] >= 60])) }
for (u in c("RHQ560U", "RHQ576U", "RHQ586U", "RHQ602U")) { cat(u, ": "); print(table(r[[u]], useNA = "ifany")) }
write.csv(r, out, row.names = FALSE)
