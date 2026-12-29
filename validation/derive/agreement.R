# Expected values for stat/agreement.py. Never imports tabular_summary.
# Run: Rscript validation/derive/agreement.R
# The column "test" is the call in Python, "element" the field of the answer.

# A library with the packages for checking: TS_RLIB=/path Rscript ...
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
here <- dirname(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE))))
out <- list()
add <- function(test, ..., tol = 1e-9, source, citation = "") {
  v <- list(...)
  for (e in names(v)) {
    out[[length(out) + 1]] <<- data.frame(
      test = test, element = e, value = sprintf("%.15g", as.numeric(v[[e]])),
      tolerance = tol, source = source, citation = citation
    )
  }
}
pkg <- function(p, f) sprintf("R %s %s", f, packageVersion(p))
base_r <- function(f) sprintf("R %s %s", getRversion(), f)
py <- function(x) paste0("[", paste(x, collapse = ", "), "]")
pym <- function(m) paste0("[", paste(apply(m, 1, py), collapse = ", "), "]")
sas <- function(test, ..., where, guide = "The FREQ Procedure", tol = 5.1e-5) {
  add(test, ..., tol = tol, source = paste("SAS/STAT 15.4 User's Guide,", guide), citation = where)
}

## ---- printed by SAS -----------------------------------------------------
skin <- rbind(c(10, 4, 1, 0), c(5, 10, 12, 2), c(2, 4, 12, 5), c(0, 2, 6, 13))
sas(sprintf("kappa(%s)", pym(skin)), estimate = .3449, std_error = .0724, conf_low = .2030, conf_high = .4868, statistic = 5.6366, more.std_error_if_zero = .0612, where = "Kappa statistics of the example of two dermatologists")
sas(sprintf("kappa(%s, 'linear')", pym(skin)), estimate = .5082, std_error = .0655, conf_low = .3798, conf_high = .6366, where = "Kappa statistics of the example of two dermatologists")
sas("kappa([[6, 16], [2, 4]])", estimate = -.0328, std_error = .1167, conf_low = -.2615, conf_high = .1960, where = "Output 47.10.2")
sas("kappa([[2, 4], [6, 6]])", estimate = -.1538, std_error = .2230, conf_low = -.5909, conf_high = .2832, where = "Output 47.10.3")
pain <- "association([[26, 26, 23, 18, 9], [6, 7, 9, 14, 23]])"
w <- "Output 47.8.3"
sas(pain, `0.estimate` = .5313, `0.std_error` = .0935, `0.conf_low` = .3480, `0.conf_high` = .7146, where = w)
sas(pain, `1.estimate` = .3373, `1.std_error` = .0642, `1.conf_low` = .2114, `1.conf_high` = .4631, where = w)
sas(pain, `2.estimate` = .4111, `2.std_error` = .0798, `2.conf_low` = .2547, `2.conf_high` = .5675, where = w)
sas(pain, `3.estimate` = .4427, `3.std_error` = .0837, `3.conf_low` = .2786, `3.conf_high` = .6068, where = w)
sas(pain, `4.estimate` = .2569, `4.std_error` = .0499, `4.conf_low` = .1592, `4.conf_high` = .3547, `4.more.std_error_if_zero` = .0499, `4.statistic` = 5.1511, where = w)
sas("association([[11, 4], [2, 6]])", `5.estimate` = .4644, `6.estimate` = .4212, `7.estimate` = .4644, where = "Output 47.5.2")
eyes <- "association([[69, 28, 68, 51, 6], [69, 38, 55, 37, 0], [90, 47, 94, 94, 16]])"
sas(eyes, `5.estimate` = .1657, `6.estimate` = .1635, `7.estimate` = .1172, where = "Output 47.6.3")

## ---- kappa --------------------------------------------------------------
raters <- function(m) { i <- expand.grid(a = seq_len(nrow(m)), b = seq_len(ncol(m))); i[rep(seq_len(nrow(i)), c(m)), ] }
for (m in list(skin, rbind(c(20, 5, 0), c(4, 11, 6), c(1, 2, 30)), rbind(c(40, 3), c(6, 51)), rbind(c(3, 9), c(8, 2)))) {
  for (how in c("", "linear", "quadratic")) {
    k <- vcd::Kappa(m, weights = if (how == "quadratic") "Fleiss-Cohen" else "Equal-Spacing")
    r <- if (how == "") k$Unweighted else k$Weighted
    if (how != "" && nrow(m) == 2) r <- k$Unweighted
    z <- irr::kappa2(raters(m), c("unweighted", "equal", "squared")[match(how, c("", "linear", "quadratic"))])
    arg <- if (how == "") "" else sprintf("weights='%s', ", how)
    for (conf in c(.95, .90)) {
      q <- qnorm(1 - (1 - conf) / 2)
      add(sprintf("kappa(%s, %sconfidence=%.2f)", pym(m), arg, conf), estimate = r[["value"]], std_error = r[["ASE"]], conf_low = r[["value"]] - q * r[["ASE"]], conf_high = r[["value"]] + q * r[["ASE"]], source = pkg("vcd", "vcd::Kappa"))
    }
    add(sprintf("kappa(%s, %sconfidence=0.95)", pym(m), arg), statistic = z$statistic, p_value = z$p.value, source = pkg("irr", "irr::kappa2"))
  }
}

## ---- intraclass correlation ---------------------------------------------
sf <- rbind(c(9, 2, 5, 8), c(6, 1, 3, 2), c(8, 4, 6, 8), c(7, 1, 2, 6), c(10, 5, 6, 9), c(6, 2, 4, 7))
paper <- "Shrout and Fleiss 1979, Psychol Bull 86:420, Tables 2 and 4"
i <- 0
for (v in c(.17, .29, .71, .44, .62, .91)) {
  i <- i + 1
  add(sprintf("icc(%s, %d, %s)", pym(sf), (i - 1) %% 3 + 1, if (i > 3) "True" else "False"), estimate = v, tol = .00501, source = "Published example", citation = paper)
}
two <- rbind(c(4.1, 4.4), c(6.2, 6), c(3.3, 4), c(8.8, 8.1), c(7, 7.7), c(5.5, 5.2), c(9.1, 9.9))
apart <- rbind(c(1, 5, 3), c(4, 1, 2), c(2, 4, 6), c(3, 3, 1))
for (m in list(sf, two, apart)) for (model in 1:3) for (avg in c(FALSE, TRUE)) for (conf in c(.95, .90)) {
  r <- irr::icc(m, model = if (model == 1) "oneway" else "twoway", type = if (model == 2) "agreement" else "consistency", unit = if (avg) "average" else "single", conf.level = conf)
  add(sprintf("icc(%s, %d, %s, %.2f)", pym(m), model, if (avg) "True" else "False", conf), estimate = r$value, statistic = r$Fvalue, df = r$df1, df2 = r$df2, p_value = r$p.value, source = pkg("irr", "irr::icc"))
  # irr::icc multiplies by the number of raters once too often for the limits of ICC(2,k)
  b <- psych::ICC(m, alpha = 1 - conf, lmer = FALSE)$results[model + 3 * avg, c("lower bound", "upper bound")]
  add(sprintf("icc(%s, %d, %s, %.2f)", pym(m), model, if (avg) "True" else "False", conf), conf_low = b[[1]], conf_high = b[[2]], source = pkg("psych", "psych::ICC"))
  if (model != 2 || !avg) stopifnot(abs(c(r$lbound - b[[1]], r$ubound - b[[2]])) < 1e-9)
}

## ---- limits of agreement ------------------------------------------------
x <- c(494, 395, 516, 434, 476, 557, 413, 442, 650, 433, 417, 656, 267, 478, 178, 423, 427)
y <- c(512, 430, 520, 428, 500, 600, 364, 380, 658, 445, 432, 626, 260, 477, 259, 350, 451)
b <- blandr::blandr.statistics(x, y)
key <- sprintf("bland_altman(%s, %s)", py(x), py(y))
add(key, estimate = b$bias, conf_low = b$biasLowerCI, conf_high = b$biasUpperCI, std_error = b$biasSEM, more.sd = b$biasStdDev, source = pkg("blandr", "blandr::blandr.statistics"))
# blandr uses 1.96, not the quantile itself
add(key, more.lower.0 = b$lowerLOA, more.lower.1 = b$lowerLOA_lowerCI, more.lower.2 = b$lowerLOA_upperCI, more.upper.0 = b$upperLOA, more.upper.1 = b$upperLOA_lowerCI, more.upper.2 = b$upperLOA_upperCI, tol = 2.5e-3, source = pkg("blandr", "blandr::blandr.statistics"))
t <- t.test(x, y, paired = TRUE)
add(key, statistic = t$statistic, df = t$parameter, p_value = t$p.value, source = base_r("t.test"))
d <- x - y; n <- length(d); q <- qnorm(.99); half <- qt(.95, n - 1) * sd(d) * sqrt(1 / n + q^2 / (2 * (n - 1)))
add(sprintf("bland_altman(%s, %s, confidence=0.90, coverage=0.98)", py(x), py(y)), conf_low = t.test(d, conf.level = .9)$conf.int[1], more.lower.0 = mean(d) - q * sd(d), more.lower.1 = mean(d) - q * sd(d) - half, more.upper.2 = mean(d) + q * sd(d) + half, source = base_r("formula of Bland and Altman 1999"))

## ---- measures of association --------------------------------------------
# The five measures from all pairs of rows, and their delta method by numeric derivatives.
five <- function(m) {
  P <- Q <- 0
  for (i in seq_len(nrow(m) - 1)) for (j in seq_len(ncol(m))) {
    lower <- m[(i + 1):nrow(m), , drop = FALSE]
    P <- P + 2 * m[i, j] * sum(lower[, seq_len(ncol(m)) > j])
    Q <- Q + 2 * m[i, j] * sum(lower[, seq_len(ncol(m)) < j])
  }
  n <- sum(m); wr <- n^2 - sum(rowSums(m)^2); wc <- n^2 - sum(colSums(m)^2); q <- min(dim(m))
  c((P - Q) / (P + Q), (P - Q) / sqrt(wr * wc), q * (P - Q) / (n^2 * (q - 1)), (P - Q) / wr, (P - Q) / wc)
}
delta <- function(m) {
  g <- sapply(seq_along(m), function(k) {
    h <- .01; e <- function(s) { m[k] <- m[k] + s; five(m) }
    (8 * (e(h) - e(-h)) - e(2 * h) + e(-2 * h)) / (12 * h)
  })
  sqrt(rowSums(sweep(g^2, 2, c(m), "*")))
}
for (m in list(rbind(c(26, 26, 23, 18, 9), c(6, 7, 9, 14, 23)), rbind(c(12, 3, 5), c(8, 8, 6), c(4, 7, 9)), rbind(c(3, 9), c(8, 2)), rbind(c(5, 0, 3, 1), c(2, 4, 4, 0), c(0, 6, 7, 11)))) {
  long <- raters(m); up <- sign(outer(long$a, long$a, "-")) * sign(outer(long$b, long$b, "-"))
  # by hand over all pairs: the variance if there is no association
  z <- sum(up) / 2 / sqrt(sum(rowSums(up)^2) - sum(up)^2 / nrow(long))
  for (conf in c(.95, .90)) {
    k <- sprintf("association(%s, %.2f)", pym(m), conf)
    est <- five(m); se <- delta(m); q <- qnorm(1 - (1 - conf) / 2)
    for (i in 0:4) do.call(add, c(list(k), setNames(as.list(c(est[i + 1], se[i + 1], est[i + 1] + c(-q, q) * se[i + 1])), paste0(i, c(".estimate", ".std_error", ".conf_low", ".conf_high"))), list(tol = 1e-8, source = base_r("delta method with numeric derivatives"))))
    # DescTools has other limits for tau-b and for Somers' D of the rows, see FINDINGS.md
    get <- function(i, r, f) {
      if (i %in% c(1, 4)) r <- r[1]
      v <- setNames(as.list(r), paste0(i, c(".estimate", ".conf_low", ".conf_high"))[seq_along(r)])
      # DescTools cuts its limits at -1 and 1, SAS does not
      v <- v[abs(unlist(v)) < 1]
      do.call(add, c(list(k), v, list(source = pkg("DescTools", paste0("DescTools::", f)))))
    }
    get(0, DescTools::GoodmanKruskalGamma(m, conf.level = conf), "GoodmanKruskalGamma")
    get(1, DescTools::KendallTauB(m, conf.level = conf), "KendallTauB")
    get(2, DescTools::StuartTauC(m, conf.level = conf), "StuartTauC")
    get(3, DescTools::SomersDelta(m, direction = "column", conf.level = conf), "SomersDelta")
    get(4, DescTools::SomersDelta(m, direction = "row", conf.level = conf), "SomersDelta")
  }
  add(k, `0.statistic` = z, `1.statistic` = z, `2.statistic` = z, `3.statistic` = z, `4.p_value` = 2 * pnorm(-abs(z)), source = base_r("all pairs, Brown and Benedetti 1977"))
  s <- suppressWarnings(chisq.test(m, correct = FALSE))
  flip <- if (all(dim(m) == 2) && det(m) < 0) -1 else 1
  add(k, `5.estimate` = flip * DescTools::Phi(m), `6.estimate` = DescTools::ContCoef(m), `7.estimate` = flip * DescTools::CramerV(m), source = pkg("DescTools", "DescTools::Phi, ContCoef, CramerV"))
  add(k, `7.statistic` = s$statistic, `5.p_value` = s$p.value, source = base_r("chisq.test"))
}

## ---- yes or no ----------------------------------------------------------
for (v in list(c(231, 32, 27, 54), c(18, 7, 3, 41))) for (conf in c(.95, .90)) {
  e <- epiR::epi.tests(matrix(v, 2, byrow = TRUE), method = "wilson", conf.level = conf)$detail
  k <- sprintf("diagnostic(%s, 'wilson', %.2f)", paste(v, collapse = ", "), conf)
  i <- 0
  for (s in c("se", "sp", "pv.pos", "pv.neg", "diag.ac", "lr.pos", "lr.neg")) {
    r <- unlist(e[e$statistic == s, c("est", "lower", "upper")])
    do.call(add, c(list(k), setNames(as.list(r), paste0(i, c(".estimate", ".conf_low", ".conf_high"))), list(source = pkg("epiR", "epiR::epi.tests"))))
    i <- i + 1
  }
}
r <- binom.test(231, 258)$conf.int
add("diagnostic(231, 32, 27, 54, 'exact')", `0.conf_low` = r[1], `0.conf_high` = r[2], source = base_r("binom.test"))

## ---- area under the curve -----------------------------------------------
# Data and output of the SAS manual: 3 markers in 43 patients, read from the SAS examples.
# The analysis there is of outcome 0, low albumin and protein speak for it.
lg <- "The LOGISTIC Procedure"
sas("roc(SICK, ALBUMIN)", estimate = .7366, std_error = .0927, conf_low = .5549, conf_high = .9182, guide = lg, where = "Output 76.8.9 (15.1)")
sas("roc(SICK, SCORE)", estimate = .7258, std_error = .1028, conf_low = .5243, conf_high = .9273, guide = lg, where = "Output 76.8.9 (15.1)")
sas("roc(SICK, PROTEIN)", estimate = .6478, std_error = .1000, conf_low = .4518, conf_high = .8439, guide = lg, where = "Output 76.8.9 (15.1)")
sas("compare_roc(SICK, ALBUMIN, SCORE)", estimate = .0108, std_error = .0953, conf_low = -.1761, conf_high = .1976, p_value = .9102, guide = lg, where = "Output 76.8.12 (15.1)")
sas("compare_roc(SICK, PROTEIN, SCORE)", estimate = -.0780, std_error = .1046, conf_low = -.2830, conf_high = .1271, p_value = .4561, guide = lg, where = "Output 76.8.12 (15.1)")
g <- read.csv(file.path(here, "sas", "examples", "logistic_roc", "data.csv"))
yes <- g$outcome
s <- list(ALBUMIN = g$albumin, SCORE = g$score, PROTEIN = g$protein)
curve <- function(v) pROC::roc(yes, v, direction = "<", levels = c(0, 1), quiet = TRUE)
for (m in names(s)) for (conf in c(.95, .90)) {
  c1 <- curve(s[[m]]); ci <- pROC::ci.auc(c1, conf.level = conf)
  add(sprintf("roc(SICK, %s, %.2f)", m, conf), estimate = ci[2], conf_low = ci[1], conf_high = ci[3], std_error = sqrt(pROC::var(c1)), source = pkg("pROC", "pROC::ci.auc"))
  w <- wilcox.test(s[[m]][yes == 1], s[[m]][yes == 0], exact = FALSE)$statistic / sum(yes) / sum(yes == 0)
  add(sprintf("roc(SICK, %s, %.2f)", m, conf), estimate = w, source = base_r("wilcox.test"))
  best <- pROC::coords(c1, "best", ret = c("sensitivity", "specificity", "youden"), best.method = "youden")
  best <- best[nrow(best), ]
  add(sprintf("roc(SICK, %s, %.2f)", m, conf), more.best.1 = best$sensitivity, more.best.2 = best$specificity, more.best.3 = best$youden - 1, source = pkg("pROC", "pROC::coords"))
}
for (p in list(c("ALBUMIN", "SCORE"), c("PROTEIN", "SCORE"), c("ALBUMIN", "PROTEIN"))) for (conf in c(.95, .90)) {
  r <- pROC::roc.test(curve(s[[p[1]]]), curve(s[[p[2]]]), method = "delong", paired = TRUE, conf.level = conf)
  add(sprintf("compare_roc(SICK, %s, %s, %.2f)", p[1], p[2], conf), statistic = r$statistic, p_value = r$p.value, conf_low = r$conf.int[1], conf_high = r$conf.int[2], more.areas.0 = r$estimate[1], source = pkg("pROC", "pROC::roc.test"))
}

out <- do.call(rbind, out)
write.csv(out, file.path(here, "expected", "agreement.csv"), row.names = FALSE, quote = c(1, 2, 5, 6))
cat(nrow(out), "values\n")
