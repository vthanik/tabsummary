# Expected values for stat/shares.py. Never imports tabular_summary.
# Run: Rscript validation/derive/shares.R
# The column "test" is the call in Python, "element" the field of the answer.

# A library with the packages for checking: TS_RLIB=/path Rscript ...
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
out <- list()
add <- function(test, ..., tol = 1e-7, source, citation = "") {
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
sas <- function(test, ..., where, tol = 5.1e-5) {
  add(test, ..., tol = tol, source = "SAS/STAT 15.4 User's Guide, The FREQ Procedure", citation = where)
}
py <- function(x) paste0("[", paste(x, collapse = ", "), "]")
pym <- function(m) paste0("[", paste(apply(m, 1, py), collapse = ", "), "]")

## ---- SAS manual, printed ------------------------------------------------
w4 <- "Output 47.4.1"
sas("proportion(341, 762, 'agresti-coull', 0.90)", conf_low = .4181, conf_high = .4773, where = w4)
sas("proportion(341, 762, 'exact', 0.90)", estimate = .4475, std_error = .0180, conf_low = .4174, conf_high = .4779, where = w4)
sas("proportion(341, 762, 'wilson', 0.90)", conf_low = .4181, conf_high = .4773, where = w4)
sas("binomial_test(341, 762, method='normal')", statistic = -2.8981, p_value = .0038, where = w4)
sas("goodness_of_fit([76, 19, 83, 65, 3], [30, 12, 30, 25, 3])", statistic = 7.7602, df = 4, p_value = .1008, where = "Output 47.3.1")
sas("goodness_of_fit([152, 94, 134, 117, 19], [30, 12, 30, 25, 3])", statistic = 21.3824, p_value = .0003, where = "Output 47.3.3")
fat <- "[[11, 4], [2, 6]]"
w5 <- "Output 47.5.2"
sas(sprintf("chi_square(%s)", fat), statistic = 4.9597, df = 1, p_value = .0259, where = w5)
sas(sprintf("chi_square(%s, method='likelihood ratio')", fat), statistic = 5.0975, p_value = .0240, where = w5)
sas(sprintf("chi_square(%s, method='corrected')", fat), statistic = 3.1879, p_value = .0742, where = w5)
sas(sprintf("fisher(%s)", fat), p_value = .0393, more.less = .9967, more.greater = .0367, more.table_probability = .0334, where = w5)
w53 <- "Output 47.5.3"
sas("odds_ratio([11, 2], [15, 8])", estimate = 8.25, conf_low = 1.1535, conf_high = 59.0029, where = w53)
sas("odds_ratio([11, 2], [15, 8], 'exact')", conf_low = .8677, conf_high = 105.5488, where = w53)
sas("risk_ratio([11, 2], [15, 8])", estimate = 2.9333, conf_low = .8502, conf_high = 10.1204, where = w53)
sas("risk_ratio([4, 6], [15, 8])", estimate = .3556, conf_low = .1403, conf_high = .9009, where = w53)
eyes <- "[[69, 28, 68, 51, 6], [69, 38, 55, 37, 0], [90, 47, 94, 94, 16]]"
sas(sprintf("chi_square(%s)", eyes), statistic = 20.9248, df = 8, p_value = .007349898, where = "Output 47.6.3")
sas(sprintf("chi_square(%s, method='likelihood ratio')", eyes), statistic = 25.9733, df = 8, p_value = .001061424, where = "Output 47.6.3")
sas("fisher([67, 67], [106, 117])", p_value = .4122, more.less = .8513, more.greater = .2213, more.table_probability = .0726, where = "Figure 47.2")
sas("fisher([[27, 14], [29, 35]])", p_value = .0467, more.less = .9885, more.greater = .0311, where = "Figure 47.5")
sas("fisher([[23, 53], [10, 32]])", p_value = .5245, more.less = .8317, more.greater = .2994, where = "Figure 47.8")
sas("cochran_armitage([6, 7, 9, 14, 23], [32, 33, 32, 32, 32], [0, 1, 2, 3, 4])", statistic = 4.7918, where = "Output 47.8.4 (the sign follows the first row there)")
drugs <- "*(column(i) for i in range(3))"
sas("cochran_q(*DRUGS)", statistic = 8.4706, df = 2, p_value = .0145, where = "Output 47.10.5")
sas("mcnemar([[6, 16], [2, 4]])", statistic = 10.8889, p_value = .0010, where = "Output 47.10.2")
sas("mcnemar([[2, 4], [6, 6]])", statistic = .4, p_value = .5271, where = "Output 47.10.3")

## ---- PROC FREQ output printed by CAMIS (PHUSE, Apache 2.0) --------------
camis <- function(test, low, high, ..., page = "ci_for_2indep_prop", tol = 5.1e-5) {
  add(test, conf_low = low, conf_high = high, ..., tol = tol, source = "SAS 9.4 PROC FREQ output", citation = sprintf("https://psiaims.github.io/CAMIS/SAS/%s.html", page))
}
two <- function(f, m) sprintf("%s([36, 12], [154, 77], '%s')", f, m)
camis(two("risk_difference", "wald"), -.0271, .1830, estimate = .0779, std_error = .0536)
camis(two("risk_difference", "wald corrected"), -.0368, .1927)
camis(two("risk_difference", "agresti-caffo"), -.0329, .1782)
camis(two("risk_difference", "hauck-anderson"), -.0342, .1900)
camis(two("risk_difference", "miettinen-nurminen"), -.0361, .1775)
camis(two("risk_difference", "mee"), -.0358, .1773)
camis(two("risk_difference", "newcombe"), -.0361, .1751)
camis(two("risk_difference", "newcombe corrected"), -.0440, .1810)
camis(two("risk_difference", "exact"), -.0400, .1793)
camis(two("risk_ratio", "log"), .8288, 2.7149, estimate = 1.5)
camis(two("risk_ratio", "miettinen-nurminen"), .8482, 2.7322)
camis(two("risk_ratio", "koopman"), .8492, 2.7287)
camis(two("odds_ratio", "log"), .8043, 3.3952, estimate = 1.6525)
camis(two("odds_ratio", "exact"), .7730, 3.7320)
camis(two("odds_ratio", "mid-p"), .8127, 3.5026)
camis(two("odds_ratio", "miettinen-nurminen"), .8103, 3.3634)
camis("mcnemar([[20, 15], [6, 5]], interval='wald')", .0088, .3825, std_error = .0954, estimate = .19565, page = "ci_for_paired_prop")
camis("mcnemar([[20, 15], [6, 5]], interval='tango')", .000419, .377185, page = "ci_for_paired_prop", tol = 1e-6)

## ---- one share ----------------------------------------------------------
mid <- function(x, n, conf) {
  a <- (1 - conf) / 2
  lo <- function(p) pbinom(x, n, p, FALSE) + dbinom(x, n, p) / 2 - a
  hi <- function(p) pbinom(x - 1, n, p) + dbinom(x, n, p) / 2 - a
  c(
    if (x == 0) 0 else uniroot(lo, c(0, x / n), tol = 1e-13)$root,
    if (x == n) 1 else uniroot(hi, c(x / n, 1), tol = 1e-13)$root
  )
}
one <- function(x, n, m, conf) {
  z <- qnorm(1 - (1 - conf) / 2)
  a <- (1 - conf) / 2
  switch(m,
    wilson = list(prop.test(x, n, conf.level = conf, correct = FALSE)$conf.int, base_r("prop.test")),
    # prop.test shrinks the correction near p = 0.5, SAS does not: these inputs are away from it
    "wilson corrected" = list(DescTools::BinomCI(x, n, conf, method = "wilsoncc")[2:3], pkg("DescTools", "DescTools::BinomCI")),
    exact = list(binom.test(x, n, conf.level = conf)$conf.int, base_r("binom.test")),
    jeffreys = list(c(if (x == 0) 0 else qbeta(a, x + .5, n - x + .5), if (x == n) 1 else qbeta(1 - a, x + .5, n - x + .5)), base_r("qbeta")),
    "agresti-coull" = list(DescTools::BinomCI(x, n, conf, method = "agresti-coull")[2:3], pkg("DescTools", "DescTools::BinomCI")),
    wald = list(DescTools::BinomCI(x, n, conf, method = "wald")[2:3], pkg("DescTools", "DescTools::BinomCI")),
    "wald corrected" = list(DescTools::BinomCI(x, n, conf, method = "waldcc")[2:3], pkg("DescTools", "DescTools::BinomCI")),
    "mid-p" = list(mid(x, n, conf), base_r("uniroot on pbinom and dbinom")),
    blaker = list(BlakerCI::binom.blaker.limits(x, n, conf, tol = 1e-12), pkg("BlakerCI", "BlakerCI::binom.blaker.limits"))
  )
}
for (m in c("wilson", "wilson corrected", "exact", "jeffreys", "agresti-coull", "wald", "wald corrected", "mid-p", "blaker")) {
  for (case in list(c(28, 75), c(3, 17), c(0, 20), c(20, 20), c(199, 1000))) {
    for (conf in c(.95, .90)) {
      if (m == "wald" && case[1] %in% c(0, case[2])) next
      r <- one(case[1], case[2], m, conf)
      add(sprintf("proportion(%d, %d, '%s', %.2f)", case[1], case[2], m, conf),
        estimate = case[1] / case[2], conf_low = r[[1]][1], conf_high = r[[1]][2],
        tol = if (m == "blaker") 1e-8 else 1e-9, source = r[[2]])
    }
  }
}
for (s in c(.25, .5)) {
  b <- binom.test(28, 75, s)
  p <- pbinom(28, 75, s); q <- pbinom(27, 75, s, FALSE); h <- dbinom(28, 75, s) / 2
  k <- sprintf("binomial_test(28, 75, %.2f, '%%s')", s)
  add(sprintf(k, "exact by likelihood"), p_value = b$p.value, source = base_r("binom.test"), tol = 1e-12)
  add(sprintf(k, "exact"), p_value = 2 * min(p, q), source = base_r("pbinom"), tol = 1e-12)
  add(sprintf(k, "mid-p"), p_value = 2 * min(p - h, q - h), source = base_r("pbinom"), tol = 1e-12)
  add(sprintf(k, "normal"), p_value = prop.test(28, 75, s, correct = FALSE)$p.value, source = base_r("prop.test"), tol = 1e-12)
  add(sprintf(k, "normal corrected"), p_value = prop.test(28, 75, s, correct = TRUE)$p.value, source = base_r("prop.test"), tol = 1e-12)
}
add("binomial_test(28, 75, 0.25, alternative='greater')", p_value = binom.test(28, 75, .25, "greater")$p.value, source = base_r("binom.test"), tol = 1e-12)
add("binomial_test(28, 75, 0.25, alternative='less')", p_value = binom.test(28, 75, .25, "less")$p.value, source = base_r("binom.test"), tol = 1e-12)
add("binomial_test(28, 75, 0.25, 'normal', 'greater')", p_value = prop.test(28, 75, .25, "greater", correct = FALSE)$p.value, source = base_r("prop.test"), tol = 1e-12)
g <- chisq.test(c(20, 30, 65))
add("goodness_of_fit([20, 30, 65])", statistic = g$statistic, df = g$parameter, p_value = g$p.value, source = base_r("chisq.test"), tol = 1e-12)
g <- DescTools::GTest(c(20, 30, 65), p = c(.2, .3, .5))
add("goodness_of_fit([20, 30, 65], [.2, .3, .5], 'likelihood ratio')", statistic = g$statistic, df = g$parameter, p_value = g$p.value, source = pkg("DescTools", "DescTools::GTest"), tol = 1e-12)

## ---- tables -------------------------------------------------------------
tabs <- list(
  rbind(c(28, 47), c(12, 63)), rbind(c(3, 9), c(8, 2)),
  rbind(c(14, 11, 11), c(72, 73, 73)), rbind(c(10, 4, 1, 0), c(5, 10, 12, 2), c(2, 4, 12, 5), c(0, 2, 6, 13)),
  rbind(c(3, 0, 2, 7), c(1, 4, 0, 3), c(0, 2, 5, 1)), rbind(c(33, 30, 28, 20), c(20, 25, 31, 40), c(15, 16, 17, 12)),
  rbind(c(1, 2, 0, 3, 1, 2, 1, 40), c(2, 1, 1, 3, 1, 2, 2, 38), c(0, 2, 1, 0, 2, 2, 1, 42))
)
for (m in tabs) {
  suppressWarnings(x <- chisq.test(m, correct = FALSE))
  add(sprintf("chi_square(%s)", pym(m)), statistic = x$statistic, df = x$parameter, p_value = x$p.value, tol = 1e-10, source = base_r("chisq.test"))
  x <- DescTools::GTest(m)
  add(sprintf("chi_square(%s, method='likelihood ratio')", pym(m)), statistic = x$statistic, p_value = x$p.value, tol = 1e-10, source = pkg("DescTools", "DescTools::GTest"))
  # fisher.test joins close values when tables are large: 1e-9 is its own precision
  add(sprintf("fisher(%s)", pym(m)), p_value = fisher.test(m, workspace = 2e7)$p.value, tol = 1e-9, source = base_r("fisher.test"))
}
# every table by hand, a second way: all 3 x 3 tables with these margins
brute <- function(m) {
  r <- rowSums(m); k <- colSums(m); p <- c(); lf <- lfactorial
  for (a in 0:r[1]) for (b in 0:(r[1] - a)) for (d in 0:r[2]) for (e in 0:(r[2] - d)) {
    x <- rbind(c(a, b, r[1] - a - b), c(d, e, r[2] - d - e)); x <- rbind(x, k - colSums(x))
    if (all(x >= 0)) p <- c(p, exp(sum(lf(r)) + sum(lf(k)) - lf(sum(m)) - sum(lf(x))))
  }
  seen <- exp(sum(lf(r)) + sum(lf(k)) - lf(sum(m)) - sum(lf(m)))
  stopifnot(abs(sum(p) - 1) < 1e-10)
  c(sum(p[p <= seen * (1 + 1e-7)]), seen)
}
m <- rbind(c(6, 1, 3), c(2, 5, 4), c(1, 3, 8)); b <- brute(m)
add(sprintf("fisher(%s)", pym(m)), p_value = b[1], more.table_probability = b[2], tol = 1e-12, source = base_r("every table enumerated with lfactorial"))
for (m in tabs[1:2]) {
  suppressWarnings(x <- chisq.test(m))
  add(sprintf("chi_square(%s, method='corrected')", pym(m)), statistic = x$statistic, p_value = x$p.value, tol = 1e-10, source = base_r("chisq.test"))
}

## ---- difference ---------------------------------------------------------
diffs <- function(x, n, m, conf) {
  d <- function(k) list(DescTools::BinomDiffCI(x[1], n[1], x[2], n[2], conf, method = k)[2:3], pkg("DescTools", "DescTools::BinomDiffCI"))
  s <- function(b) list(ratesci::scoreci(x[1], n[1], x[2], n[2], level = conf, skew = FALSE, bcf = b, precis = 10)$estimates[1, c("lower", "upper")], pkg("ratesci", "ratesci::scoreci"))
  u <- function(k) list(exact2x2::uncondExact2x2(x[2], n[2], x[1], n[1], parmtype = "difference", conf.int = TRUE, conf.level = conf, method = k)$conf.int, pkg("exact2x2", "exact2x2::uncondExact2x2"))
  # exact2x2 "simple" loses ties to rounding (9/10 - 3/10 is not 0.6), so: by hand, dense grid
  plain <- function(x, n, a) {
    k1 <- 0:n[1]; k2 <- 0:n[2]
    reg <- outer(k1 * n[2], k2 * n[1], "-") >= x[1] * n[2] - x[2] * n[1]
    up <- function(d) {
      f <- function(q) colSums(outer(k1, pmin(1, pmax(0, q + d)), dbinom, size = n[1]) * (reg %*% outer(k2, q, dbinom, size = n[2])))
      q <- seq(max(0, -d), min(1, 1 - d), length.out = 2001); v <- f(q); i <- which.max(v)
      max(f(seq(q[max(1, i - 1)], q[min(2001, i + 1)], length.out = 2001)))
    }
    uniroot(function(d) up(d) - a, c(-1, x[1] / n[1] - x[2] / n[2]), tol = 1e-10)$root
  }
  switch(m,
    newcombe = d("score"), "newcombe corrected" = d("scorecc"), wald = d("wald"), "wald corrected" = d("waldcc"),
    "agresti-caffo" = d("ac"), "hauck-anderson" = d("ha"), "miettinen-nurminen" = s(TRUE), mee = s(FALSE),
    exact = u("score"), "exact plain" = list(c(plain(x, n, (1 - conf) / 2), -plain(rev(x), rev(n), (1 - conf) / 2)), base_r("uniroot on the largest chance over a dense grid"))
  )
}
pairs <- list(list(c(28, 12), c(75, 75)), list(c(56, 48), c(70, 80)), list(c(9, 3), c(10, 10)), list(c(1, 6), c(43, 29)), list(c(0, 4), c(20, 25)), list(c(0, 0), c(20, 30)), list(c(20, 0), c(20, 30)))
for (q in pairs) for (conf in c(.95, .90)) {
  x <- q[[1]]; n <- q[[2]]
  for (m in c("newcombe", "newcombe corrected", "wald", "wald corrected", "agresti-caffo", "hauck-anderson", "miettinen-nurminen", "mee", "exact", "exact plain")) {
    flat <- all((x / n) %in% 0:1)
    if (flat && m %in% c("wald", "wald corrected", "hauck-anderson")) next
    if (startsWith(m, "exact") && (max(n) > 45 || flat)) next
    r <- diffs(x, n, m, conf)
    add(sprintf("risk_difference(%s, %s, '%s', %.2f)", py(x), py(n), m, conf),
      estimate = x[1] / n[1] - x[2] / n[2], conf_low = r[[1]][1], conf_high = r[[1]][2],
      tol = if (startsWith(m, "exact")) 1e-4 else 1e-7, source = r[[2]])
  }
}
## tests of a difference, and against a margin
fm <- function(x, n, d, bcf) {
  z <- ratesci::scoreci(x[1], n[1], x[2], n[2], skew = FALSE, bcf = bcf, theta0 = d, precis = 10)$pval
  z
}
x <- c(56, 48); n <- c(70, 80); p <- x / n; se <- sqrt(sum(p * (1 - p) / n)); d <- p[1] - p[2]
add("risk_difference([56, 48], [70, 80], 'wald')", statistic = d / se, p_value = 2 * pnorm(-d / se), std_error = se, tol = 1e-12, source = base_r("the formula in the SAS manual, Risk Difference Tests"))
cc <- sum(1 / n) / 2
add("risk_difference([56, 48], [70, 80], 'wald corrected')", statistic = (d - cc) / se, tol = 1e-12, source = base_r("the formula in the SAS manual, Risk Difference Tests"))
ha <- sqrt(sum(p * (1 - p) / (n - 1)))
add("risk_difference([56, 48], [70, 80], 'hauck-anderson')", statistic = (d - 1 / 140) / ha, tol = 1e-12, source = base_r("the formula in the SAS manual, Hauck-Anderson Test"))
pc <- suppressWarnings(chisq.test(rbind(x, n - x), correct = FALSE))$statistic
add("risk_difference([56, 48], [70, 80], 'mee')", statistic = sqrt(pc), tol = 1e-9, source = base_r("chisq.test, square root"))
add("risk_difference([56, 48], [70, 80], 'miettinen-nurminen')", statistic = sqrt(pc * 149 / 150), tol = 1e-9, source = base_r("chisq.test times (n - 1) / n, square root"))
# likelihood maximised by optimize(), independent of the closed form
score <- function(x, n, d) {
  l <- function(q) sum(dbinom(x, n, c(q + d, q), log = TRUE))
  q <- optimize(l, c(max(0, -d), min(1, 1 - d)), maximum = TRUE, tol = 1e-12)$maximum
  q <- c(q + d, q)
  (x[1] / n[1] - x[2] / n[2] - d) / sqrt(sum(q * (1 - q) / n))
}
ways <- list(mee = score(x, n, -.1), "miettinen-nurminen" = score(x, n, -.1) * sqrt(149 / 150), wald = (d + .1) / se, "wald corrected" = (d + .1 - cc) / se, "hauck-anderson" = (d + .1 - 1 / 140) / ha)
for (m in names(ways)) add(sprintf("risk_difference([56, 48], [70, 80], '%s', not_worse_by=0.1, higher_is_better=True)", m), p_value = pnorm(-ways[[m]]), tol = 1e-9, source = base_r("optimize on the likelihood; formulas in the SAS manual, Noninferiority Tests"))
y <- c(30, 34); k <- c(100, 105)
add("risk_difference([30, 34], [100, 105], 'mee', equal_within=(-0.2, 0.15))", p_value = max(pnorm(-score(y, k, -.2)), pnorm(score(y, k, .15))), tol = 1e-9, source = base_r("optimize on the likelihood, two one-sided tests"))
add("risk_difference([30, 34], [100, 105], 'mee', not_worse_by=0.1, higher_is_better=False)", p_value = pnorm(score(y, k, .1)), tol = 1e-9, source = base_r("optimize on the likelihood"))
# the p-value that belongs to Newcombe: 1 - confidence/2 at which the limit is the margin
nc <- uniroot(function(a) DescTools::BinomDiffCI(30, 100, 34, 105, 1 - 2 * a, method = "score")[2] + .2, c(1e-6, .24), tol = 1e-14)$root
add("risk_difference([30, 34], [100, 105], not_worse_by=0.2, higher_is_better=True)", p_value = nc, tol = 1e-9, source = pkg("DescTools", "uniroot on DescTools::BinomDiffCI"))
u <- exact2x2::uncondExact2x2(6, 29, 1, 43, parmtype = "difference", nullparm = .05, alternative = "less", method = "score")
add("risk_difference([1, 6], [43, 29], 'exact', not_worse_by=0.05, higher_is_better=False)", p_value = u$p.value, tol = 1e-6, source = pkg("exact2x2", "exact2x2::uncondExact2x2"))

## ---- ratios -------------------------------------------------------------
ratio <- function(x, n, m, conf, kind) {
  if (m == "log") {
    v <- if (kind == "RR") sum(1 / x) - sum(1 / n) else sum(1 / x, 1 / (n - x))
    e <- if (kind == "RR") (x[1] / n[1]) / (x[2] / n[2]) else x[1] * (n[2] - x[2]) / x[2] / (n[1] - x[1])
    return(list(e * exp(c(-1, 1) * qnorm(1 - (1 - conf) / 2) * sqrt(v)), base_r("the formula in the SAS manual")))
  }
  r <- ratesci::scoreci(x[1], n[1], x[2], n[2], level = conf, contrast = kind, skew = FALSE, or_bias = FALSE, bcf = m != "koopman", precis = 10)$estimates[1, c("lower", "upper")]
  list(r, pkg("ratesci", "ratesci::scoreci"))
}
for (q in pairs[1:5]) for (conf in c(.95, .90)) {
  x <- q[[1]]; n <- q[[2]]
  for (m in c("log", "miettinen-nurminen", "koopman")) {
    if (m == "log" && any(x == 0)) next
    r <- ratio(x, n, m, conf, "RR")
    add(sprintf("risk_ratio(%s, %s, '%s', %.2f)", py(x), py(n), m, conf), estimate = (x[1] / n[1]) / (x[2] / n[2]), conf_low = r[[1]][1], conf_high = r[[1]][2], tol = 1e-6, source = r[[2]])
    if (m == "koopman") next
    r <- ratio(x, n, m, conf, "OR")
    add(sprintf("odds_ratio(%s, %s, '%s', %.2f)", py(x), py(n), m, conf), estimate = x[1] * (n[2] - x[2]) / x[2] / (n[1] - x[1]), conf_low = r[[1]][1], conf_high = r[[1]][2], tol = 1e-6, source = r[[2]])
  }
}
add("risk_ratio([28, 12], [75, 75])", p_value = 2 * pnorm(-log(28 / 12) / sqrt(1 / 28 + 1 / 12 - 2 / 75)), tol = 1e-12, source = base_r("log(ratio) / standard error"))
pc <- chisq.test(rbind(c(28, 47), c(12, 63)), correct = FALSE)$statistic
add("risk_ratio([28, 12], [75, 75], 'koopman')", statistic = sqrt(pc), tol = 1e-9, source = base_r("chisq.test, square root"))
add("odds_ratio([28, 12], [75, 75], 'miettinen-nurminen')", statistic = sqrt(pc * 149 / 150), tol = 1e-9, source = base_r("chisq.test times (n - 1) / n, square root"))
# exact odds ratio: noncentral hypergeometric, by hand
nch <- function(x, n, a, part) {
  m <- sum(x); k <- max(0, m - n[2]):min(n[1], m); w <- lchoose(n[1], k) + lchoose(n[2], m - k)
  pr <- function(lr) { v <- w + lr * k; v <- exp(v - max(v)); v / sum(v) }
  ends <- c(x[1] == min(k), x[1] == max(k))
  if (any(ends)) a <- 2 * a
  s <- function(f) exp(uniroot(f, c(-25, 25), tol = 1e-13)$root)
  c(
    if (ends[1]) 0 else s(function(v) { p <- pr(v); sum(p[k > x[1]]) + part * p[k == x[1]] - a }),
    if (ends[2]) NaN else s(function(v) { p <- pr(v); sum(p[k < x[1]]) + part * p[k == x[1]] - a })
  )
}
for (q in pairs[c(1:5, 7)]) for (conf in c(.95, .90)) {
  x <- q[[1]]; n <- q[[2]]
  f <- fisher.test(rbind(x, n - x), conf.level = conf); r <- nch(x, n, (1 - conf) / 2, 1)
  if (!any(x == 0)) stopifnot(all(abs(f$conf.int / r - 1) < 1e-2))
  add(sprintf("odds_ratio(%s, %s, 'exact', %.2f)", py(x), py(n), conf), p_value = f$p.value, conf_low = r[1], conf_high = r[2], tol = 1e-6, source = base_r("uniroot on the noncentral hypergeometric law; p of fisher.test"))
  if (is.finite(f$estimate) && f$estimate > 0) {
    # fisher.test stops early (17.2759 for 17.2690), so the same equation is solved closer
    m <- sum(x); k <- max(0, m - n[2]):min(n[1], m); w <- lchoose(n[1], k) + lchoose(n[2], m - k)
    e <- exp(uniroot(function(v) { p <- exp(w + k * v - max(w + k * v)); sum(k * p) / sum(p) - x[1] }, c(-20, 20), tol = 1e-13)$root)
    stopifnot(abs(e / f$estimate - 1) < 1e-3)
    add(sprintf("odds_ratio(%s, %s, 'exact', %.2f)", py(x), py(n), conf), more.conditional_estimate = e, tol = 1e-6, source = base_r("uniroot on the noncentral hypergeometric mean"))
  }
  r <- nch(x, n, (1 - conf) / 2, .5)
  h <- function(k) phyper(k, n[1], n[2], sum(x))
  p <- 2 * min(mean(c(h(x[1]), h(x[1] - 1))), 1 - mean(c(h(x[1]), h(x[1] - 1))))
  add(sprintf("odds_ratio(%s, %s, 'mid-p', %.2f)", py(x), py(n), conf), p_value = p, conf_low = r[1], conf_high = r[2], tol = 1e-6, source = base_r("uniroot on the noncentral hypergeometric law"))
}

## ---- number needed ------------------------------------------------------
for (conf in c(.95, .90)) {
  r <- DescTools::BinomDiffCI(28, 75, 12, 75, conf, method = "score")
  add(sprintf("number_needed([28, 12], [75, 75], confidence=%.2f)", conf), estimate = 75 / 16, conf_low = 1 / r[3], conf_high = 1 / r[2], tol = 1e-7, source = pkg("DescTools", "1 / DescTools::BinomDiffCI"))
}
r <- DescTools::BinomDiffCI(30, 100, 34, 105, .95, method = "score")
add("number_needed([30, 34], [100, 105])", estimate = 1 / -r[1], more.benefit.0 = 1 / r[3], more.harm.0 = -1 / r[2], tol = 1e-7, source = pkg("DescTools", "1 / DescTools::BinomDiffCI"))

## ---- Barnard, Boschloo --------------------------------------------------
for (q in list(list(c(7, 2), c(10, 10)), list(c(1, 8), c(12, 15)), list(c(9, 3), c(17, 21)))) {
  x <- q[[1]]; n <- q[[2]]; m <- rbind(x, n - x)
  e <- Exact::exact.test(m, npNumbers = 2000, method = "z-pooled", tsmethod = "square", cond.row = FALSE, to.plot = FALSE)
  add(sprintf("barnard(%s, %s)", py(x), py(n)), p_value = e$p.value, tol = 2e-6, source = pkg("Exact", "Exact::exact.test, z-pooled"))
  e <- Exact::exact.test(m, npNumbers = 2000, method = "boschloo", tsmethod = "square", cond.row = FALSE, to.plot = FALSE)
  add(sprintf("boschloo(%s, %s)", py(x), py(n)), p_value = e$p.value, more.fisher_p = fisher.test(m)$p.value, tol = 2e-6, source = pkg("Exact", "Exact::exact.test, boschloo"))
}

## ---- trend, pairs -------------------------------------------------------
t1 <- prop.trend.test(c(6, 7, 9, 14, 23), c(32, 33, 32, 32, 32), c(0, 5, 10, 20, 50))
add("cochran_armitage([6, 7, 9, 14, 23], [32, 33, 32, 32, 32], [0, 5, 10, 20, 50])", statistic = sqrt(t1$statistic), p_value = t1$p.value, tol = 1e-10, source = base_r("prop.trend.test, square root"))
quiet <- function(e) { capture.output(r <- e); r }
for (m in list(rbind(c(30, 12), c(5, 40)), rbind(c(1, 1), c(7, 12)), rbind(c(59, 6), c(16, 80)))) {
  a <- mcnemar.test(m, correct = FALSE); b <- mcnemar.test(m)
  add(sprintf("mcnemar(%s)", pym(m)), estimate = (m[1, 2] - m[2, 1]) / sum(m), statistic = a$statistic, p_value = a$p.value, tol = 1e-12, source = base_r("mcnemar.test"))
  add(sprintf("mcnemar(%s, 'corrected')", pym(m)), statistic = b$statistic, p_value = b$p.value, tol = 1e-12, source = base_r("mcnemar.test"))
  add(sprintf("mcnemar(%s, 'exact')", pym(m)), p_value = binom.test(m[1, 2], m[1, 2] + m[2, 1])$p.value, tol = 1e-12, source = base_r("binom.test"))
  for (conf in c(.95, .90)) {
    w <- PropCIs::diffpropci.Wald.mp(m[2, 1], m[1, 2], sum(m), conf)$conf.int
    quiet(k <- contingencytables::Newcombe_square_and_add_CI_paired_2x2(m, 1 - conf))
    add(sprintf("mcnemar(%s, confidence=%.2f)", pym(m), conf), conf_low = k$lower, conf_high = k$upper, tol = 1e-9, source = pkg("contingencytables", "Newcombe_square_and_add_CI_paired_2x2"))
    s <- PropCIs::scoreci.mp(m[2, 1], m[1, 2], sum(m), conf)$conf.int
    add(sprintf("mcnemar(%s, confidence=%.2f, interval='wald')", pym(m), conf), conf_low = w[1], conf_high = w[2], tol = 1e-9, source = pkg("PropCIs", "PropCIs::diffpropci.Wald.mp"))
    add(sprintf("mcnemar(%s, confidence=%.2f, interval='tango')", pym(m), conf), conf_low = s[1], conf_high = s[2], tol = 2e-6, source = pkg("PropCIs", "PropCIs::scoreci.mp"))
  }
}
m <- rbind(c(10, 4, 1, 0), c(5, 10, 12, 2), c(2, 4, 12, 5), c(1, 2, 6, 13)); b <- mcnemar.test(m)
add(sprintf("bowker(%s)", pym(m)), statistic = b$statistic, df = b$parameter, p_value = b$p.value, tol = 1e-12, source = base_r("mcnemar.test"))

## ---- Frequencies added up: SAS 9.4, typed from its output ----------------
heart <- function(test, words, where) {
  for (w in names(words)) {
    v <- as.list(words[[w]])
    names(v) <- sprintf("more.%s.%d", w, seq_along(v) - 1)
    tol <- if (w == "cumulative n") 0 else 0.0051
    do.call(add, c(list(test), v, list(
      tol = tol, source = "SAS 9.4, PROC FREQ",
      citation = trimws(paste("sashelp.heart, TABLES Chol_Status", where))
    )))
  }
}
heart("frequencies([1861, 1405, 1791])", list(
  percent = c(36.80, 27.78, 35.42), "cumulative n" = c(1861, 3266, 5057),
  "cumulative percent" = c(36.80, 64.58, 100)
), "")
heart("frequencies([152, 1861, 1405, 1791], 5209)", list(
  percent = c(2.92, 35.73, 26.97, 34.38), "cumulative n" = c(152, 2013, 3418, 5209),
  "cumulative percent" = c(2.92, 38.64, 65.62, 100)
), "/ MISSING")

## ---- Posterior with a beta prior ----------------------------------------
# Printed for 437 girls among 980 births: mean .446, SD .016, 95% interval .415 to .477.
add("beta_posterior(437, 980)", estimate = .446, std_error = .016, more.median = .446,
    conf_low = .415, conf_high = .477, tol = 5.1e-4,
    source = "Gelman et al., Bayesian Data Analysis, 3rd ed.", citation = "Section 2.4")
posterior <- function(x, n, a, b, limit) {
  p <- a + x; q <- b + n - x
  add(sprintf("beta_posterior(%d, %d, (%g, %g), %g)", x, n, a, b, limit),
      estimate = p / (p + q), std_error = sqrt(p * q / (p + q)^2 / (p + q + 1)),
      more.median = qbeta(.5, p, q), conf_low = qbeta(.025, p, q),
      conf_high = qbeta(.975, p, q),
      more.above.0 = pbeta(limit, p, q, lower.tail = FALSE), source = base_r("qbeta, pbeta"))
}
posterior(7, 20, 1, 1, .3)
posterior(7, 20, .5, .5, .2)
posterior(0, 15, .25, .75, .1)

out <- do.call(rbind, out)
write.csv(out, file.path(dirname(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE)))), "expected", "shares.csv"), row.names = FALSE, quote = c(1, 2, 5, 6))
cat(nrow(out), "values\n")
