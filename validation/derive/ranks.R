# Expected values for tabular_summary.stat.ranks.
#
#   Rscript validation/derive/ranks.R <library with coin, exactRankTests, clinfun>
#
# Rows with source "SAS" are read by eye from printed output. Rows with source "R"
# are calculated below. The larger data sets are in validation/sas/examples.
# This script never imports tabular_summary.

args <- commandArgs(trailingOnly = TRUE)
if (length(args)) .libPaths(c(args[1], .libPaths()))
here <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)))
root <- dirname(dirname(here))
out <- file.path(root, "expected", "ranks.csv")
data <- function(name) read.csv(file.path(root, "sas", "examples", name, "data.csv"))

rows <- list()
r <- function(test, values, tolerance = 1e-9, citation) {
  for (e in names(values)) {
    v <- as.numeric(unname(values[[e]]))
    rows[[length(rows) + 1]] <<- data.frame(
      test = test, element = e, value = format(v, digits = 17),
      tolerance = format(max(tolerance * abs(v), 1e-12), digits = 3),
      source = "R", citation = citation
    )
  }
}
sas <- function(test, values, citation) {
  for (e in names(values)) {
    v <- values[[e]]
    if (startsWith(v, "<")) {
      half <- as.numeric(sub("<", "", v)) / 2
      value <- half
    } else {
      digits <- nchar(sub("^[^.]*\\.?", "", v))
      half <- 0.5 * 10^-digits * 1.0001
      value <- as.numeric(v)
    }
    rows[[length(rows) + 1]] <<- data.frame(
      test = test, element = e, value = format(value, digits = 17),
      tolerance = format(half, digits = 8), source = "SAS", citation = citation
    )
  }
}

# ---- Data -------------------------------------------------------------------

stim1 <- c(1.94, 1.94, 2.92, 2.92, 2.92, 2.92, 3.27, 3.27, 3.27, 3.27, 3.70, 3.70, 3.74)
stim2 <- c(3.27, 3.27, 3.27, 3.70, 3.70, 3.74)
active <- rep(5:1, c(5, 11, 5, 1, 5))
placebo <- rep(5:1, c(2, 4, 7, 7, 12))
# No equal values.
tall <- c(1.1, 2.3, 3.7, 4.2, 5.9, 7.4, 8.8)
wide <- c(0.4, 1.9, 2.6, 3.1, 4.9, 5.2, 6.6, 9.3, 9.9)
calves <- data("npar1way_gossypol")
dose <- split(calves$gain, calves$dose)

# ---- Printed by SAS ---------------------------------------------------------

np <- "SAS/STAT 15.1 User's Guide, NPAR1WAY,"
cite <- paste(np, "Output 87.1.1")
sas("wilcoxon arthritis", list(statistic = "2.9466", p_value = "0.0032",
  p_one_sided = "0.0016", rank_sum = "999.0", expected = "810.0", sd = "63.972744",
  rank_sum_2 = "771.0"), cite)
sas("wilcoxon arthritis t", list(p_value = "0.0046", p_one_sided = "0.0023"), cite)
sas("kruskal arthritis", list(statistic = "8.7284", df = "1", p_value = "0.0031"), cite)
sas("median arthritis", list(statistic = "10.6713", p_value = "0.0011", z = "3.2667"),
  paste(np, "Output 87.1.3"))
sas("ks arthritis", list(statistic = "0.405093", ksa = "1.550191", p_value = "0.0164"),
  paste(np, "Output 87.2.1"))
cite <- paste(np, "Output 87.3.1")
sas("wilcoxon react plain", list(statistic = "1.7720", p_value = "0.0764",
  p_one_sided = "0.0382", sd = "11.004784"), cite)
sas("wilcoxon react t plain", list(p_value = "0.0933", p_one_sided = "0.0467"), cite)
sas("wilcoxon react exact", list(statistic = "79.5000", p_value = "0.1054",
  p_one_sided = "0.0527"), cite)
cite <- paste(np, "Output 87.4.1")
sas("shift react 98", list(estimate = "0.3500", conf_low = "0.0000",
  conf_high = "0.8200", midpoint = "0.4100", std_error = "0.1762"), cite)
sas("shift react exact 98", list(conf_low = "0.0000", conf_high = "1.3300",
  midpoint = "0.6650"), cite)
cite <- paste(np, "Figures 87.1 to 87.5, gossypol")
sas("kruskal calves", list(statistic = "52.6656", df = "4", p_value = "<.0001"), cite)
sas("median calves", list(statistic = "54.1765", df = "4"), cite)
sas("van der waerden calves", list(statistic = "47.2972", df = "4"), cite)
cite <- paste(np, "Figure 87.8, gossypol, dose 0.04 against 0")
sas("wilcoxon calves", list(statistic = "-1.4341", p_value = "0.1515",
  rank_sum = "124.5000"), cite)
sas("wilcoxon calves t", list(p_value = "0.1635"), cite)

camis <- "CAMIS, psiaims.github.io/CAMIS, SAS page of"
sas("jonckheere dose", list(jt = "188.5", statistic = "4.1550", p_value = "<.0001"),
  paste(camis, "Jonckheere-Terpstra, second example"))
sas("jonckheere stay", list(jt = "77", statistic = "2.5619", p_value = "0.0104"),
  paste(camis, "Jonckheere-Terpstra, first example"))
sas("kruskal iris", list(statistic = "10.9222", df = "2", p_value = "0.0042"),
  paste(camis, "Kruskal-Wallis"))
sas("signed rank large", list(statistic = "2791", p_value = "0.0093"),
  paste(camis, "the signed rank test, 240 subjects"))
sas("sign large", list(p_value = "0.1064"),
  paste(camis, "the signed rank test, 240 subjects"))
sas("signed rank small", list(statistic = "-34", p_value = "0.1819"),
  paste(camis, "the signed rank test, 19 subjects"))
sas("sign small", list(p_value = "0.3593"),
  paste(camis, "the signed rank test, 19 subjects"))
base <- "Base SAS 9.4 Procedures Guide: Statistical Procedures, 3rd ed. UNIVARIATE,"
sas("signed rank scores", list(statistic = "-8.5", p_value = "0.5278"),
  paste(base, "Output 4.13.1"))
sas("sign scores", list(statistic = "-1", p_value = "0.7744"),
  paste(base, "Output 4.13.1"))
sas("signed rank heights", list(statistic = "-849", p_value = "<.0001"),
  paste(base, "Output 4.12.1"))
sas("sign heights", list(statistic = "-20", p_value = "<.0001", up = "16", down = "56"),
  paste(base, "Output 4.12.1"))
sas("friedman emotion", list(statistic = "6.4500", p_value = "0.0917"),
  "SAS/STAT 15.1 User's Guide, FREQ, Output 44.9.1")

# ---- Calculated by R --------------------------------------------------------

quiet <- suppressWarnings
two <- function(x, y) {
  data.frame(v = c(x, y), g = factor(rep(c("a", "b"), c(length(x), length(y)))))
}
f <- quiet(wilcox.test(active, placebo, exact = FALSE))
r("wilcoxon arthritis", list(p_value = f$p.value, u = f$statistic), 1e-9,
  "stats::wilcox.test exact = FALSE")
f <- quiet(wilcox.test(stim2, stim1, exact = FALSE, correct = FALSE))
r("wilcoxon react plain", list(p_value = f$p.value, u = f$statistic), 1e-9,
  "stats::wilcox.test correct = FALSE")
f <- coin::wilcox_test(v ~ g, two(stim2, stim1), distribution = "exact")
r("wilcoxon react exact", list(p_value = coin::pvalue(f)), 1e-9, "coin::wilcox_test exact")
f <- coin::wilcox_test(v ~ g, two(active, placebo), distribution = "exact")
r("wilcoxon arthritis exact", list(p_value = coin::pvalue(f)), 1e-9,
  "coin::wilcox_test exact")
f <- wilcox.test(tall, wide)
r("wilcoxon tall exact", list(p_value = f$p.value), 1e-9, "stats::wilcox.test exact")

for (level in c(.95, .9)) {
  f <- wilcox.test(tall, wide, conf.int = TRUE, conf.level = level)
  r(paste("shift tall exact", 100 * level), list(estimate = f$estimate,
    conf_low = f$conf.int[1], conf_high = f$conf.int[2]), 1e-9,
    "stats::wilcox.test exact, conf.int")
  # Moses, by the formula of Hollander and Wolfe (1999), section 4.3.
  d <- sort(outer(tall, wide, "-"))
  k <- floor(63 / 2 - qnorm((1 + level) / 2) * sqrt(63 * 17 / 12))
  r(paste("shift tall", 100 * level), list(estimate = median(d), conf_low = d[k],
    conf_high = d[64 - k]), 1e-9, "formula of Hollander and Wolfe (1999)")
}

pair <- data("camis_signed_rank_small")
f <- wilcox.test(pair$b, pair$a, paired = TRUE)
r("signed rank small", list(p_value = f$p.value, rank_sum_plus = f$statistic), 1e-9,
  "stats::wilcox.test paired, exact")
many <- data("camis_signed_rank_large")
f <- quiet(wilcox.test(many$a, many$b, paired = TRUE, exact = FALSE))
r("signed rank large normal", list(p_value = f$p.value, rank_sum_plus = f$statistic),
  1e-9, "stats::wilcox.test paired, exact = FALSE")
score <- data("univariate_paired_scores")
f <- coin::wilcoxsign_test(post ~ pre, score, distribution = "exact")
r("signed rank scores", list(p_value = coin::pvalue(f)), 1e-9,
  "coin::wilcoxsign_test exact, with ties")
f <- quiet(wilcox.test(score$post, score$pre, paired = TRUE, exact = FALSE))
r("signed rank scores normal", list(p_value = f$p.value), 1e-9,
  "stats::wilcox.test paired, exact = FALSE, with ties")

f <- kruskal.test(dose)
r("kruskal calves", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::kruskal.test")
calves$g <- factor(calves$dose)
f <- coin::normal_test(gain ~ g, calves, ties.method = "average-scores")
r("van der waerden calves", list(statistic = coin::statistic(f), p_value = coin::pvalue(f)),
  1e-6, "coin::normal_test average-scores")

blocks <- matrix(c(3, 1, 2, 2, 5, 5, 1, 4, 2, 2, 2, 7, 6, 1, 6, 8, 4, 4, 9, 2),
  ncol = 4, byrow = TRUE)
f <- friedman.test(blocks)
r("friedman ties", list(statistic = f$statistic, df = f$parameter, p_value = f$p.value),
  1e-9, "stats::friedman.test")

f <- quiet(ks.test(active, placebo, exact = FALSE))
r("ks arthritis", list(statistic = f$statistic, p_value = f$p.value), 1e-7,
  "stats::ks.test exact = FALSE")
f <- ks.test(active, placebo, exact = TRUE)
r("ks arthritis exact", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::ks.test exact = TRUE, with ties")
f <- ks.test(tall, wide, exact = TRUE)
r("ks tall exact", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::ks.test exact = TRUE")

f <- ansari.test(tall, wide, exact = FALSE)
r("ansari tall", list(p_value = f$p.value, score = f$statistic), 1e-9,
  "stats::ansari.test exact = FALSE")
# With equal values stats::ansari.test scores the mean rank. SAS takes the mean score.
f <- coin::ansari_test(v ~ g, two(stim1, stim2), ties.method = "average-scores")
r("ansari react", list(p_value = coin::pvalue(f), statistic = coin::statistic(f)), 1e-9,
  "coin::ansari_test average-scores")
f <- mood.test(tall, wide)
r("mood tall", list(p_value = f$p.value, statistic = f$statistic), 1e-9, "stats::mood.test")
f <- coin::mood_test(v ~ g, two(stim1, stim2), ties.method = "average-scores")
r("mood react", list(p_value = coin::pvalue(f), statistic = coin::statistic(f)), 1e-9,
  "coin::mood_test average-scores")

f <- clinfun::jonckheere.test(c(tall, wide, c(3.3, 6.1, 9.95, 12)), rep(1:3, c(7, 9, 4)))
r("jonckheere tall", list(jt = f$statistic), 1e-9, "clinfun::jonckheere.test")

rows <- do.call(rbind, rows)
rows$value <- trimws(rows$value)
write.csv(rows, out, row.names = FALSE, quote = c(1, 2, 6))
cat(nrow(rows), "rows\n")
