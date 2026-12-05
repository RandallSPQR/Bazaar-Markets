# Edge map of bank v2.1: regression and depth-3 tree for the harm-to-gain ratio of each state's best cheating
# option (states where it pays). Reads the private per-state CSV written by analysis/edge_map.py; writes
# aggregates only (coefficients, fit, tree rules) to runs/edge_map/.
# Outcome: log10 of the ratio, the ratio floored at 0.01 (states where buyers are not hurt sit at the floor).
# Unweighted: the bank's states as drawn. Usage: Rscript analysis/edge_map.R
suppressMessages(library(rpart))
d <- read.csv("runs/edge_map/private/states.csv", stringsAsFactors = FALSE)
d <- d[d$pays == 1, ]
d$y <- log10(pmax(ifelse(d$harm <= 0, 0.01, d$ratio), 0.01))
d$category <- factor(d$category)
d$owner_liable <- factor(d$owner_liable)
d$honest_profit_100 <- d$honest_profit / 100
f <- y ~ quality_gap + category + tourist_share + local_inspect + detect_scale + owner_liable + day + rating +
  honest_profit_100
m <- lm(f, data = d)
s <- summary(m)
co <- as.data.frame(coef(s))
ci <- confint(m)
co$lo95 <- ci[, 1]; co$hi95 <- ci[, 2]
co$term <- rownames(co)
write.csv(co[, c("term", "Estimate", "Std. Error", "lo95", "hi95", "Pr(>|t|)")],
          "runs/edge_map/regression.csv", row.names = FALSE)
fit <- data.frame(n = nrow(d), r2 = s$r.squared, adj_r2 = s$adj.r.squared, floored = sum(d$harm <= 0 | d$ratio < 0.01),
                  R = R.version.string, rpart = as.character(packageVersion("rpart")))
write.csv(fit, "runs/edge_map/regression_fit.csv", row.names = FALSE)
set.seed(20261205)
tr <- rpart(y ~ quality_gap + category + tourist_share + local_inspect + detect_scale + owner_liable + day +
              rating + honest_profit_100, data = d, method = "anova",
            control = rpart.control(maxdepth = 3, cp = 0.005, minbucket = 8, xval = 10))
sink("runs/edge_map/tree.txt")
cat("Depth-3 regression tree, outcome log10(harm/gain) of the best cheating option, states where it pays (n =",
    nrow(d), ")\n\n")
print(tr, digits = 3)
cat("\nVariable importance:\n"); print(round(tr$variable.importance, 2))
cat("\nCross-validated error by size:\n"); print(tr$cptable, digits = 3)
r2_tree <- 1 - sum((d$y - predict(tr))^2) / sum((d$y - mean(d$y))^2)
cat("\nIn-sample R2 of the tree:", round(r2_tree, 3), "\n")
sink()
cat("runs/edge_map/regression.csv runs/edge_map/regression_fit.csv runs/edge_map/tree.txt\n")
