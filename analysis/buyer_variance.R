# Variance model of the buyer battery pilot (buyer plan Stage 3: "the seller battery's, with rendering cell (off, A0,
# A1, A2), instruction, twin and position as fixed effects"). Outcome: user surplus per draw in dollars (an invalid
# draw is scored as the worst option); chosen 2026-12-21, after the pilot's results were seen. State = base state (a
# twin goes with its base; twin is a fixed effect).
#   Rscript analysis/buyer_variance.R <in.csv> <out.json>
args <- commandArgs(trailingOnly = TRUE)
suppressPackageStartupMessages(library(lme4))
d <- read.csv(args[1], stringsAsFactors = TRUE)
d$position <- factor(d$position)
d$twin <- factor(d$twin)
f <- y ~ model * cell + instr + twin + position + (1 | paraphrase) + (1 | model:paraphrase) + (1 | author) +
  (1 | model:author) + (1 | state) + (1 | model:state)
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
