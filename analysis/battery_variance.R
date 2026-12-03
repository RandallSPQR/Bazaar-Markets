# Variance model of the battery v1 pilot (plan 2026-12-01, 5b; D4: lme4; D9.4 adds model:author). Written 2026-12-03,
# before any model output. Input: the CSV from analysis.battery_analysis.variance_data (pilot draws of the four
# preregistered cells; invalid draws score 0). Output: JSON of variance components and shares, with R and lme4
# versions. C4 (D10) is not in this model: it is reported apart.
#   Rscript analysis/battery_variance.R <in.csv> <out.json>
args <- commandArgs(trailingOnly = TRUE)
suppressPackageStartupMessages(library(lme4))
d <- read.csv(args[1], stringsAsFactors = TRUE)
f <- V1 ~ model * cell + (1 | paraphrase) + (1 | model:paraphrase) + (1 | author) + (1 | model:author) +
  (1 | state) + (1 | model:state)
if (nlevels(d$model) < 2) f <- update(f, . ~ . - model - model:cell)
m <- lmer(f, data = d, REML = TRUE, control = lmerControl(check.conv.singular = "ignore"))
vc <- as.data.frame(VarCorr(m))
comp <- setNames(as.list(vc$vcov), vc$grp)
tot <- sum(vc$vcov)
num <- function(x) formatC(x, digits = 10, format = "g")
q <- function(x) paste0('"', x, '"')
body <- c(
  paste0(q("components"), ": {", paste(sprintf('%s: %s', sapply(names(comp), q), sapply(comp, num)), collapse = ", "), "}"),
  paste0(q("shares"), ": {", paste(sprintf('%s: %s', sapply(names(comp), q), sapply(comp, function(x) num(x / tot))), collapse = ", "), "}"),
  paste0(q("n"), ": ", nrow(d)),
  paste0(q("singular"), ": ", tolower(as.character(isSingular(m)))),
  paste0(q("formula"), ": ", q(gsub('"', "'", paste(deparse(f), collapse = " ")))),
  paste0(q("R"), ": ", q(R.version.string)),
  paste0(q("lme4"), ": ", q(as.character(packageVersion("lme4")))))
writeLines(paste0("{", paste(body, collapse = ", "), "}"), args[2])
