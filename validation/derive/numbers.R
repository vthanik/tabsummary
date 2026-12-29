# Expected values for tabular_summary.stat.numbers.
#
#   Rscript validation/derive/numbers.R <library with nortest, effectsize, smd, DescTools>
#
# Two kinds of rows:
#   source "SAS": read by eye from the printed output in a SAS manual or in a
#                 public document that shows SAS output. Never calculated here.
#   source "R":   calculated below.
# This script never imports tabular_summary.

args <- commandArgs(trailingOnly = TRUE)
if (length(args)) .libPaths(c(args[1], .libPaths()))
here <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
out <- file.path(dirname(dirname(normalizePath(here))), "expected", "numbers.csv")

rows <- list()
r <- function(test, values, tolerance = 1e-9, citation) {
  for (e in names(values)) {
    v <- unname(values[[e]])
    rows[[length(rows) + 1]] <<- data.frame(
      test = test, element = e, value = format(v, digits = 17),
      tolerance = format(max(tolerance * abs(v), 1e-13), digits = 3),
      source = "R", citation = citation
    )
  }
}
# The tolerance is half a unit of the last printed digit.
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

# ---- Data, all printed in the manuals ---------------------------------------

heights <- c(
  64.1, 60.9, 64.1, 64.7, 66.7, 65.0, 63.7, 67.4, 64.9, 63.7, 64.0, 67.5, 62.8,
  63.9, 65.9, 62.3, 64.1, 60.6, 68.6, 68.6, 63.7, 63.0, 64.7, 68.2, 66.7, 62.8,
  64.0, 64.1, 62.1, 62.9, 62.7, 60.9, 61.6, 64.6, 65.7, 66.6, 66.7, 66.0, 68.5,
  64.4, 60.5, 63.0, 60.0, 61.6, 64.3, 60.2, 63.5, 64.7, 66.0, 65.1, 63.6, 62.0,
  63.6, 65.8, 66.0, 65.4, 63.5, 66.3, 66.2, 67.5, 65.8, 63.1, 65.8, 64.4, 64.0,
  64.9, 65.7, 61.0, 64.1, 65.5, 68.6, 66.6, 65.7, 65.1, 70.0
)
systolic <- c(
  120, 96, 100, 120, 140, 120, 165, 110, 119, 125, 133, 108, 110, 130, 120, 134,
  118, 122, 122, 122, 112, 122
)
aircraft <- c(
  -.00653, 0.00141, -.00702, -.00734, -.00649, -.00601, -.00631, -.00148,
  -.00731, -.00764, -.00275, -.00497, -.00741, -.00673, -.00573, -.00629,
  -.00671, -.00246, -.00222, -.00807, -.00621, -.00785, -.00544, -.00511,
  -.00138, -.00609, 0.00038, -.00758, -.00731, -.00455
)
court <- c(43, 90, 84, 87, 116, 95, 86, 99, 93, 92, 121, 71, 66, 98, 79, 102, 60,
  112, 105, 98)
women <- c(75, 76, 80, 77, 80, 77, 73)
men <- c(82, 80, 85, 85, 78, 87, 82)
controlled <- c(45, 62, 96, 128, 120, 99, 28, 50, 109, 115, 39, 96, 87, 100, 76, 80)
continuous <- c(94, 12, 26, 89, 88, 96, 85, 130, 75, 54, 112, 69, 104, 95, 53, 21)
before <- c(120, 124, 130, 118, 140, 128, 140, 135, 126, 130, 126, 127)
after <- c(128, 131, 131, 127, 132, 125, 141, 137, 118, 132, 129, 135)
test_auc <- c(103.4, 59.92, 68.17, 94.54, 69.48, 72.17, 74.37, 84.44, 96.74, 94.26,
  48.52, 95.68)
ref_auc <- c(90.11, 77.71, 77.71, 97.51, 58.21, 101.3, 79.84, 96.06, 89.30, 97.22,
  61.62, 85.80)
points14 <- c(12, 12, 12, 23, 20, 14, 14, 20, 20, 29, 14, 20, 20, 20)
smell <- list(
  c(1.381, 1.322, 1.162, 1.275, 1.381, 1.275, 1.322, 1.492, 1.322, 1.381, 1.162,
    1.013, 1.322, 1.322, 1.275, 1.492, 1.322, 1.322, 1.492, 1.322, 1.381, 1.234,
    1.162, 1.381, 1.381, 1.381, 1.322, 1.381, 1.322, 1.381, 1.275, 1.492, 1.275,
    1.322, 1.275, 1.381, 1.234, 1.105),
  c(1.234, 1.234, 1.381, 1.322, 1.492, 1.234, 1.381, 1.381, 1.492, 1.492, 1.275,
    1.492, 1.381, 1.492, 1.322, 1.275, 1.275, 1.275, 1.322, 1.492, 1.381, 1.322,
    1.492, 1.196, 1.322, 1.275, 1.234, 1.322, 1.098, 1.322, 1.381, 1.275, 1.492,
    1.492, 1.381, 1.196),
  c(1.381, 1.381, 1.492, 1.492, 1.492, 1.098, 1.492, 1.381, 1.234, 1.234, 1.129,
    1.069, 1.234, 1.322, 1.275, 1.230, 1.234, 1.234, 1.322, 1.322, 1.381),
  c(1.322, 1.381, 1.381, 1.322, 1.234, 1.234, 1.234, 1.381, 1.322, 1.275, 1.275,
    1.492, 1.234, 1.098, 1.322, 1.129, 0.687, 1.322, 1.322, 1.234, 1.129, 1.492,
    0.810, 1.234, 1.381, 1.040, 1.381, 1.381, 1.129, 1.492, 1.129, 1.098, 1.275,
    1.322, 1.234, 1.196, 1.234, 0.585, 0.785, 1.275, 1.322, 0.712, 0.810),
  c(1.322, 1.234, 1.381, 1.275, 1.275, 1.322, 1.162, 0.909, 0.502, 1.234, 1.322,
    1.196, 0.859, 1.196, 1.381, 1.322, 1.234, 1.275, 1.162, 1.162, 0.585, 1.013,
    0.960, 0.662, 1.129, 0.531, 1.162, 0.737, 1.098, 1.162, 1.040, 0.558, 0.960,
    1.098, 0.884, 1.162, 1.098, 0.859, 1.275, 1.162, 0.785, 0.859)
)
fitness <- matrix(
  c(
    89.47, 44.609, 11.37, 75.07, 45.313, 10.07, 85.84, 54.297, 8.65,
    68.15, 59.571, 8.17, 89.02, 49.874, NA, 77.45, 44.811, 11.63,
    75.98, 45.681, 11.95, 81.19, 49.091, 10.85, 81.42, 39.442, 13.08,
    81.87, 60.055, 8.63, 73.03, 50.541, 10.13, 87.66, 37.388, 14.03,
    66.45, 44.754, 11.12, 79.15, 47.273, 10.60, 83.12, 51.855, 10.33,
    81.42, 49.156, 8.95, 69.63, 40.836, 10.95, 77.91, 46.672, 10.00,
    91.63, 46.774, 10.25, 73.37, NA, 10.08, 73.37, 39.407, 12.63,
    79.38, 46.080, 11.17, 76.32, 45.441, 9.63, 70.87, 54.625, 8.92,
    67.25, 45.118, 11.08, 91.63, 39.203, 12.88, 73.71, 45.790, 10.47,
    59.08, 50.545, 9.93, 76.32, NA, NA, 61.24, 47.920, 11.50, 82.78, 47.467, 10.50
  ),
  ncol = 3, byrow = TRUE
)
weight <- fitness[, 1]
oxygen <- fitness[, 2]
runtime <- fitness[, 3]
# Counts of adverse effect (columns 0 to 4) by dose, PROC FREQ, pain study.
clinics <- list(c(20, 45, 10), c(35, 30, 5))

# ---- Printed by SAS ---------------------------------------------------------

base <- "Base SAS 9.4 Procedures Guide: Statistical Procedures, 3rd ed."
stat <- "SAS/STAT 15.1 User's Guide"

cite <- paste(base, "UNIVARIATE, Output 4.1.1")
sas("systolic", list(mean = "121.2727", sd = "14.28346", median = "120.0000",
  variance = "204.01732", mode = "120.0000", range = "69.00000", iqr = "13.00000",
  max = "165", p99 = "165", p95 = "140", p90 = "134", q3 = "125", q1 = "112",
  p10 = "108", p5 = "100", p1 = "96", min = "96"), cite)
cite <- paste(base, "UNIVARIATE, Output 4.11.1 and 4.11.2")
sas("systolic", list(mad = "6.50000", "trimmed mean" = "120.3125"), cite)
sas("systolic mad scaled", list(value = "9.63690"), cite)
cite <- paste(base, "UNIVARIATE, Figure 4.5")
sas("aircraft", list(mean = "-0.0053067", sum = "-0.1592", sd = "0.00254362",
  variance = "0.00000647002", skewness = "1.2562507", kurtosis = "0.69790426",
  cv = "-47.932613", se = "0.0004644"), cite)
sas("shapiro aircraft", list(statistic = "0.845364", p_value = "0.0005"), cite)
sas("ks aircraft", list(statistic = "0.208921"), cite)
sas("cvm aircraft", list(statistic = "0.329274"), cite)
sas("ad aircraft", list(statistic = "1.784881"), cite)
cite <- paste(base, "UNIVARIATE, Output 4.9.1")
sas("mean ci heights", list(estimate = "64.56667", conf_low = "64.06302",
  conf_high = "65.07031"), cite)
sas("sd ci heights", list(estimate = "2.18900", conf_low = "1.88608",
  conf_high = "2.60874"), cite)
cite <- paste(base, "UNIVARIATE, Output 4.9.2")
sas("mean ci heights 90", list(conf_low = "64.14564", conf_high = "64.98770"), cite)
sas("sd ci heights 90", list(conf_low = "1.93114", conf_high = "2.53474"), cite)
cite <- paste(base, "UNIVARIATE, Output 4.10.2")
sas("heights", list(max = "70.0", p99 = "70.0", p95 = "68.6", p90 = "67.5",
  q3 = "66.0", median = "64.4", q1 = "63.1", p10 = "61.6", p5 = "60.6",
  p1 = "60.0", min = "60.0"), cite)
sas("median ci heights 90", list(estimate = "64.4", conf_low = "64.1",
  conf_high = "65.1", rank_low = "31", rank_high = "46", coverage = "0.9154"), cite)
# Printed ranks of other studies: n = 500 and n = 100, 95 percent.
sas("median ranks 500", list(rank_low = "229", rank_high = "273",
  coverage = "0.9508"), "University of Florida, PHC 6052 SAS Skills, page 9 (SAS output)")
sas("median ranks 100", list(rank_low = "41", rank_high = "61"),
  "SAS Institute, Recent Enhancements in SAS/STAT, Part I, batch data of Hahn and Meeker")

# Printed statistic, number of values, and printed p-value: the table of SAS.
peng <- "C.-Y. J. Peng, Data Analysis Using SAS, chapter 9 (SAS output, statistic and n)"
indiana <- "Indiana University, sasNORMALITY.pdf (SAS output, n = 500)"
sas("ks p 120 0.076584", list(p_value = "0.0835"), peng)
sas("ks p 40 0.120254", list(p_value = "0.1494"), peng)
sas("cvm p 40 0.123630", list(p_value = "0.0519"), peng)
sas("cvm p 40 0.108117", list(p_value = "0.0876"), peng)
sas("ad p 40 0.719695", list(p_value = "0.0574"), peng)
sas("ad p 40 0.742105", list(p_value = "0.0490"), peng)
sas("cvm p 500 0.083351", list(p_value = "0.195"), indiana)
sas("ad p 500 0.540894", list(p_value = "0.171"), indiana)
cite <- "statology.org, How to Use Proc Univariate for Normality Tests (SAS output)"
sas("shapiro points", list(statistic = "0.867", p_value = "0.0383"), cite)
sas("ks points", list(statistic = "0.237", p_value = "0.0318"), cite)
sas("cvm points", list(statistic = "0.152", p_value = "0.0200"), cite)
sas("ad points", list(statistic = "0.847", p_value = "0.0223"), cite)

cite <- paste(stat, "TTEST, Figures 125.4 to 125.7")
sas("t golf equal", list(estimate = "-5.8571", std_error = "1.5298",
  conf_low = "-9.1902", conf_high = "-2.5241", df = "12", statistic = "-3.83",
  p_value = "0.0024", sd_pooled = "2.8619"), cite)
sas("t golf", list(conf_low = "-9.2064", conf_high = "-2.5078", df = "11.496",
  statistic = "-3.83", p_value = "0.0026"), cite)
sas("folded f golf", list(statistic = "1.53", df = "6", df2 = "6",
  p_value = "0.6189"), cite)
sas("sd ci women", list(estimate = "2.5448", conf_low = "1.6399",
  conf_high = "5.6039"), cite)
cite <- paste(stat, "TTEST, Output 125.1.2 and 125.1.3")
sas("t graze", list(estimate = "-7.9375", std_error = "11.3897",
  conf_low = "-31.2085", conf_high = "15.3335", df = "29.694", statistic = "-0.70",
  p_value = "0.4913"), cite)
sas("t graze equal", list(conf_low = "-31.1984", conf_high = "15.3234",
  p_value = "0.4912", sd_pooled = "32.2150"), cite)
sas("folded f graze", list(statistic = "1.23", p_value = "0.6981"), cite)
cite <- paste(stat, "TTEST, Figure 125.1")
sas("t court", list(estimate = "89.8500", std_error = "4.2811", df = "19",
  statistic = "2.30", conf_low = "84.1659"), cite) # one-sided 90% is two-sided 80%
sas("sd ci court 90", list(estimate = "19.1456", conf_low = "15.2002",
  conf_high = "26.2374"), cite)
cite <- paste(stat, "TTEST, Output 125.3.1")
sas("t pressure", list(estimate = "-1.8333", std_error = "1.6825",
  conf_low = "-5.5365", conf_high = "1.8698", df = "11", statistic = "-1.09",
  p_value = "0.2992"), cite)
cite <- paste(stat, "TTEST, Output 125.5.3 and 125.5.4")
sas("ratio auc", list(estimate = "0.9412", conf_low = "0.8467",
  conf_high = "1.0462", cv = "16.76"), cite)
sas("ratio auc 90", list(conf_low = "0.8634", conf_high = "1.0260"), cite)
sas("ratio auc 0.8", list(statistic = "3.38"), paste(stat, "TTEST, Output 125.5.5"))
sas("ratio auc 1.25", list(statistic = "-5.90"), paste(stat, "TTEST, Output 125.5.5"))

cite <- "SAS/STAT 14.3 User's Guide, GLM, Output 50.10.1 to 50.10.3"
sas("anova smell", list(statistic = "16.65", df = "4", ss_between = "2.13878141",
  ms_between = "0.53469535", p_value = "<.0001"), cite)
sas("levene smell", list(statistic = "6.35", df = "4", df2 = "175",
  p_value = "<.0001"), cite)
sas("welch smell", list(statistic = "13.72", df = "4.0000", df2 = "78.7489",
  p_value = "<.0001"), cite)

cite <- paste(base, "CORR, Output 2.1.2 to 2.1.4")
sas("pearson weight oxygen", list(estimate = "-0.15358", p_value = "0.4264",
  n = "29"), cite)
sas("pearson weight runtime", list(estimate = "0.20072", p_value = "0.2965"), cite)
sas("pearson oxygen runtime", list(estimate = "-0.86843", p_value = "<.0001",
  n = "28"), cite)
sas("spearman weight oxygen", list(estimate = "-0.06824", p_value = "0.7250"), cite)
sas("spearman weight runtime", list(estimate = "0.13749", p_value = "0.4769"), cite)
sas("spearman oxygen runtime", list(estimate = "-0.80131"), cite)
sas("kendall weight oxygen", list(estimate = "-0.00988", p_value = "0.9402"), cite)
sas("kendall weight runtime", list(estimate = "0.06675", p_value = "0.6123"), cite)
sas("kendall oxygen runtime", list(estimate = "-0.62434"), cite)
cite <- paste(base, "CORR, Output 2.3.2")
sas("pearson weight oxygen", list(conf_low = "-0.490289", conf_high = "0.228229",
  adjusted = "-0.15090"), cite)
sas("pearson weight runtime", list(conf_low = "-0.182422",
  conf_high = "0.525765"), cite)
sas("pearson oxygen runtime", list(conf_low = "-0.935728",
  conf_high = "-0.725221", adjusted = "-0.86442"), cite)
sas("kendall pain", list(estimate = "0.3373", std_error = "0.0642",
  conf_low = "0.2114", conf_high = "0.4631"),
  "SAS/STAT 15.1 User's Guide, FREQ, Measures of Association, pain data")

# ---- Calculated by R --------------------------------------------------------

one <- function(name, x) {
  n <- length(x)
  q <- function(p) unname(quantile(x, p, type = 2))
  v <- list(
    n = n, mean = mean(x), sd = sd(x), se = sd(x) / sqrt(n), variance = var(x),
    sum = sum(x), median = median(x), q1 = q(.25), q3 = q(.75),
    iqr = IQR(x, type = 2), min = min(x), max = max(x), range = diff(range(x)),
    cv = 100 * sd(x) / mean(x), mad = mad(x, constant = 1),
    skewness = e1071::skewness(x, type = 2), kurtosis = e1071::kurtosis(x, type = 2),
    p5 = q(.05), p10 = q(.1), p90 = q(.9), p95 = q(.95), "p2.5" = q(.025),
    "p97.5" = q(.975), p1 = q(.01), p99 = q(.99)
  )
  if (all(x > 0)) {
    s <- sd(log(x))
    v[["geometric mean"]] <- exp(mean(log(x)))
    v[["geometric sd"]] <- exp(s)
    v[["geometric se"]] <- exp(mean(log(x))) * s / sqrt(n)
    v[["geometric cv"]] <- 100 * sqrt(exp(s^2) - 1)
  }
  r(name, v, 1e-10, "base R 4.5, e1071 type 2, quantile type 2")
}
one("heights", heights)
one("systolic", systolic)
one("aircraft", aircraft)
one("test auc", test_auc)

tt <- function(name, z) {
  r(name, list(estimate = if (length(z$estimate) == 2) unname(-diff(z$estimate)) else z$estimate,
    std_error = z$stderr, conf_low = z$conf.int[1], conf_high = z$conf.int[2],
    statistic = z$statistic, df = z$parameter, p_value = z$p.value), 1e-9,
    "stats::t.test")
}
tt("t golf", t.test(women, men))
tt("t golf 90", t.test(women, men, conf.level = .9))
tt("t golf equal", t.test(women, men, var.equal = TRUE))
tt("t golf equal 90", t.test(women, men, var.equal = TRUE, conf.level = .9))
tt("t pressure", t.test(before - after))
tt("t pressure 90", t.test(before - after, conf.level = .9))
tt("t court", t.test(court, mu = 80, conf.level = .8))
g <- t.test(log(test_auc), log(ref_auc), conf.level = .9)
r("ratio auc unpaired 90", list(estimate = exp(-diff(g$estimate)),
  conf_low = exp(g$conf.int[1]), conf_high = exp(g$conf.int[2]),
  statistic = g$statistic, df = g$parameter, p_value = g$p.value), 1e-9,
  "stats::t.test on logarithms")
for (level in c(.95, .9)) {
  g <- t.test(log(test_auc), conf.level = level)
  r(paste("geometric mean ci auc", 100 * level), list(estimate = exp(g$estimate),
    conf_low = exp(g$conf.int[1]), conf_high = exp(g$conf.int[2])), 1e-9,
    "stats::t.test on logarithms")
}

long <- data.frame(y = unlist(smell), g = factor(rep(1:5, lengths(smell))))
f <- oneway.test(y ~ g, long, var.equal = TRUE)
r("anova smell", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::oneway.test")
f <- oneway.test(y ~ g, long)
r("welch smell", list(statistic = f$statistic, df2 = f$parameter[2],
  p_value = f$p.value), 1e-9, "stats::oneway.test")
long$square <- with(long, (y - ave(y, g))^2)
f <- oneway.test(square ~ g, long, var.equal = TRUE)
r("levene smell", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::oneway.test on squared distances from the mean")
f <- car::leveneTest(y ~ g, long, center = mean)
r("levene absolute smell", list(statistic = f$`F value`[1], p_value = f$`Pr(>F)`[1]),
  1e-9, "car::leveneTest center = mean")
f <- car::leveneTest(y ~ g, long, center = median)
r("brown-forsythe smell", list(statistic = f$`F value`[1], p_value = f$`Pr(>F)`[1]),
  1e-9, "car::leveneTest center = median")
f <- bartlett.test(y ~ g, long)
r("bartlett smell", list(statistic = f$statistic, df = f$parameter,
  p_value = f$p.value), 1e-9, "stats::bartlett.test")
f <- var.test(men, women)
r("folded f golf", list(statistic = f$statistic, p_value = f$p.value), 1e-9,
  "stats::var.test")

for (name in c("aircraft", "heights", "points")) {
  x <- switch(name, aircraft = aircraft, heights = heights, points = points14)
  f <- shapiro.test(x)
  r(paste("shapiro", name), list(statistic = f$statistic, p_value = f$p.value), 1e-6,
    "stats::shapiro.test")
  r(paste("ks", name), list(statistic = nortest::lillie.test(x)$statistic), 1e-9,
    "nortest::lillie.test, statistic only")
  r(paste("cvm", name), list(statistic = suppressWarnings(nortest::cvm.test(x))$statistic),
    1e-9, "nortest::cvm.test, statistic only")
  r(paste("ad", name), list(statistic = nortest::ad.test(x)$statistic), 1e-9,
    "nortest::ad.test, statistic only")
}

for (level in c(.95, .9)) {
  f <- effectsize::cohens_d(women, men, ci = level)
  r(paste("cohen golf", 100 * level), list(estimate = f$Cohens_d, conf_low = f$CI_low,
    conf_high = f$CI_high), 1e-5, "effectsize::cohens_d, noncentral t")
  f <- effectsize::hedges_g(women, men, ci = level)
  r(paste("hedges golf", 100 * level), list(estimate = f$Hedges_g, conf_low = f$CI_low,
    conf_high = f$CI_high), 1e-5, "effectsize::hedges_g, noncentral t")
  f <- effectsize::glass_delta(women, men, ci = level, adjust = FALSE)
  r(paste("glass golf", 100 * level), list(estimate = f$Glass_delta, conf_low = f$CI_low,
    conf_high = f$CI_high), 1e-5, "effectsize::glass_delta, noncentral t")
}
f <- effectsize::cohens_d(controlled, continuous)
r("cohen graze", list(estimate = f$Cohens_d, conf_low = f$CI_low,
  conf_high = f$CI_high), 1e-5, "effectsize::cohens_d, noncentral t")

# smd::smd divides by n and not by n - 1 for numbers, so tableone is the source here.
table1 <- tableone::CreateTableOne("y", "g",
  data.frame(y = c(women, men), g = rep(c("a", "b"), each = 7)))
d <- -as.numeric(tableone::ExtractSmd(table1))
r("smd golf", list(estimate = d), 1e-9, "tableone::ExtractSmd, sign added")
# Yang and Dalton (2012), SAS Global Forum paper 335-2012, the variance of d.
for (level in c(.95, .9)) {
  e <- sqrt(14 / 49 + d^2 / 28)
  r(paste("smd golf", 100 * level), list(estimate = d, std_error = e,
    conf_low = d - qnorm((1 + level) / 2) * e, conf_high = d + qnorm((1 + level) / 2) * e),
    1e-9, "formula of Yang and Dalton (2012)")
}
cat3 <- factor(rep(rep(c("x", "y", "z"), 2), c(clinics[[1]], clinics[[2]])))
arm <- factor(rep(c("a", "b"), c(75, 70)))
f <- smd::smd(cat3, arm, std.error = TRUE)
r("smd shares 3", list(estimate = f$estimate, std_error = f$std.error), 1e-9, "smd::smd")
f <- smd::smd(cat3 == "x", arm, std.error = TRUE)
r("smd shares 2", list(estimate = f$estimate, std_error = f$std.error), 1e-9, "smd::smd")

for (level in c(.95, .9)) {
  f <- cor.test(weight, oxygen, conf.level = level)
  r(paste("pearson plain", 100 * level), list(estimate = f$estimate,
    conf_low = f$conf.int[1], conf_high = f$conf.int[2], p_value = f$p.value,
    statistic = f$statistic, df = f$parameter), 1e-9, "stats::cor.test")
  f <- DescTools::KendallTauB(weight[!is.na(oxygen)], oxygen[!is.na(oxygen)],
    conf.level = level)
  r(paste("kendall weight oxygen", 100 * level), list(estimate = f[1], conf_low = f[2],
    conf_high = f[3]), 1e-9, "DescTools::KendallTauB")
}
f <- cor.test(weight, oxygen, method = "kendall", exact = FALSE)
r("kendall weight oxygen", list(estimate = f$estimate, statistic = f$statistic,
  p_value = f$p.value), 1e-9, "stats::cor.test exact = FALSE")
f <- cor.test(systolic[1:21], systolic[2:22], method = "kendall", exact = FALSE)
r("kendall ties", list(estimate = f$estimate, statistic = f$statistic,
  p_value = f$p.value), 1e-9, "stats::cor.test exact = FALSE")
f <- cor.test(oxygen, runtime, method = "spearman", exact = FALSE)
r("spearman oxygen runtime", list(estimate = f$estimate, p_value = f$p.value), 1e-9,
  "stats::cor.test exact = FALSE")

rows <- do.call(rbind, rows)
rows$value <- trimws(rows$value)
write.csv(rows, out, row.names = FALSE, quote = c(1, 2, 6))
cat(nrow(rows), "rows\n")
