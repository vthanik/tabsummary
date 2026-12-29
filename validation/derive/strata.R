# Expected values for stat/strata.py. Never imports tabular_summary.
# Run: Rscript validation/derive/strata.R
# The column "test" is the call in Python, "element" the field of the answer.

# A library with the packages for checking: TS_RLIB=/path Rscript ...
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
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
pyt <- function(l) paste0("[", paste(vapply(l, pym, ""), collapse = ", "), "]")

## ---- printed by SAS -----------------------------------------------------
sas <- function(test, ..., where, tol = 5.1e-5) {
  add(test, ..., tol = tol, source = "SAS/STAT 15.4 User's Guide, The FREQ Procedure", citation = where)
}
mig <- "[[[16, 11], [5, 20]], [[12, 16], [7, 19]]]"
same <- "[[[11, 16], [20, 5]], [[16, 12], [19, 7]]]"
sas(sprintf("cmh(%s)", mig), statistic = 8.3052, df = 1, p_value = .0040, where = "Output 47.7.2")
sas(sprintf("common_odds_ratio(%s)", mig), estimate = 3.3132, conf_low = 1.4456, conf_high = 7.5934, where = "Output 47.7.3")
sas(sprintf("common_risk_ratio(%s)", mig), estimate = 2.1636, conf_low = 1.2336, conf_high = 3.7948, where = "Output 47.7.3")
sas(sprintf("common_risk_ratio(%s)", same), estimate = .6420, conf_low = .4705, conf_high = .8761, where = "Output 47.7.3")
sas(sprintf("breslow_day(%s, tarone=False)", mig), statistic = 1.4929, df = 1, p_value = .2218, where = "Output 47.7.4")
sum_ <- "[[[27, 14], [29, 35]], [[23, 53], [10, 32]]]"
sas(sprintf("cmh(%s)", sum_), statistic = 4.0186, df = 1, p_value = .0450, where = "Figure 47.9")
sas("cmh(FRIEDMAN, kind='row means', scores='rank')", statistic = 6.45, df = 3, p_value = .0917, where = "Output 47.9.2")
sas("cmh(FRIEDMAN, kind='correlation', scores='rank')", statistic = .24, df = 1, p_value = .6242, where = "Output 47.9.2")
eyes <- "[[[69, 28, 68, 51, 6], [69, 38, 55, 37, 0], [90, 47, 94, 94, 16]]]"
sas(sprintf("cmh(%s, kind='correlation')", eyes), statistic = 3.7838, p_value = .0518, where = "Output 47.6.3")
sas("cmh([[[11, 4], [2, 6]]])", statistic = 4.7441, p_value = .0294, where = "Output 47.5.2")
camis <- function(test, page, ..., tol = 5.1e-5) {
  add(test, ..., tol = tol, source = "SAS 9.4 PROC FREQ output", citation = sprintf("https://psiaims.github.io/CAMIS/SAS/%s.html", page))
}
ages <- "[[[8, 4], [4, 6]], [[20, 20], [25, 24]]]"
camis(sprintf("cmh(%s)", ages), "cmh", statistic = .2166, p_value = .6417)
camis(sprintf("common_odds_ratio(%s)", ages), "cmh", estimate = 1.1938, conf_low = .5671, conf_high = 2.5130)
camis(sprintf("common_risk_ratio(%s)", ages), "cmh", estimate = 1.0917, conf_low = .7534, conf_high = 1.5818)
camis(sprintf("breslow_day(%s, tarone=False)", ages), "cmh", statistic = 1.3540, p_value = .2446)
three <- "cmh([[[8, 4], [4, 6], [4, 3]], [[20, 20], [25, 24], [26, 19]], [[17, 8], [5, 9], [17, 12]]]%s)"
camis(sprintf(three, ""), "cmh", statistic = 2.4820, df = 2, p_value = .2891)
camis(sprintf(three, ", kind='row means'"), "cmh", statistic = 2.4820, p_value = .2891)
camis(sprintf(three, ", kind='correlation'"), "cmh", statistic = .0009, p_value = .9765)
old <- "common_risk_difference([[4, 1], [21, 5], [11, 6]], [[17, 12], [94, 40], [43, 25]], '%s')"
page <- "ci_for_prop_stratified"
camis(sprintf(old, "mantel-haenszel"), page, estimate = .0802, std_error = .0537, conf_low = -.0250, conf_high = .1853)
camis(sprintf(old, "summary score"), page, estimate = .0682, std_error = .0550, conf_low = -.0396, conf_high = .1761)
camis(sprintf(old, "newcombe"), page, conf_low = -.0344, conf_high = .1783)
add(sprintf(old, "miettinen-nurminen"), estimate = .080241, conf_low = -.034667, conf_high = .179864, statistic = sqrt(1.96572), p_value = .16090, tol = 6e-6, source = "SAS macro SCORECI, output", citation = "https://psiaims.github.io/CAMIS/SAS/ci_for_prop_stratified.html")
add("van_elteren(DRUG[0], PLACEBO[0], DRUG[1], PLACEBO[1])", statistic = 6.2766, df = 1, p_value = .0122, tol = 5.1e-5, source = "SAS PROC FREQ output, CMH2 SCORES=MODRIDIT", citation = "Dmitrienko et al. 2005, Analysis of Clinical Trials Using SAS, Program 1.10")
gs <- "gail_simon(estimates=[%s], std_errors=[.0788, .0689, .0614, .0547])"
add(sprintf(gs, ".163, -.114, -.047, -.151"), statistic = 4.28, p_value = .088, tol = 6e-3, source = "Published example", citation = "Gail and Simon 1985, Biometrics 41:361, Table 2, disease-free survival")

## ---- tables -------------------------------------------------------------
two <- list(
  mig = list(rbind(c(16, 11), c(5, 20)), rbind(c(12, 16), c(7, 19))),
  old = list(rbind(c(4, 13), c(1, 11)), rbind(c(21, 73), c(5, 35)), rbind(c(11, 32), c(6, 19))),
  small = list(rbind(c(3, 4), c(1, 7)), rbind(c(5, 2), c(2, 4)), rbind(c(2, 6), c(0, 5)), rbind(c(1, 3), c(2, 3))),
  few = list(rbind(c(1, 9), c(4, 6)), rbind(c(0, 8), c(3, 6)), rbind(c(2, 9), c(5, 5))),
  close = list(rbind(c(10, 12), c(9, 11)), rbind(c(6, 15), c(6, 14))),
  uneven = list(rbind(c(40, 10), c(20, 25)), rbind(c(9, 22), c(14, 90)), rbind(c(3, 57), c(1, 28)))
)
cube <- function(l) array(unlist(l), c(dim(l[[1]]), length(l)))
for (l in two) {
  a <- cube(l); k <- pyt(l)
  r <- mantelhaen.test(a, correct = FALSE)
  add(sprintf("cmh(%s)", k), statistic = r$statistic, df = 1, p_value = r$p.value, source = base_r("mantelhaen.test"))
  for (conf in c(.95, .90)) {
    r <- mantelhaen.test(a, correct = FALSE, conf.level = conf)
    add(sprintf("common_odds_ratio(%s, confidence=%.2f)", k, conf), estimate = r$estimate, conf_low = r$conf.int[1], conf_high = r$conf.int[2], source = base_r("mantelhaen.test"))
    r <- mantelhaen.test(a, exact = TRUE, conf.level = conf)
    # mantelhaen.test solves with the default tolerance of uniroot, 1.2e-4 of the ratio
    add(sprintf("common_odds_ratio(%s, method='exact', confidence=%.2f)", k, conf), p_value = r$p.value, source = base_r("mantelhaen.test(exact = TRUE)"))
    # the same distribution, made here, solved to the end
    d <- Reduce(function(u, v) { w <- rep(0, length(u) + length(v) - 1); for (i in seq_along(u)) w[i - 1 + seq_along(v)] <- w[i - 1 + seq_along(v)] + u[i] * v; w }, lapply(l, function(t) {
      m <- sum(t[1, ]); n <- sum(t[2, ]); e <- sum(t[, 1]); dhyper(max(0, e - n):min(m, e), m, n, e)
    }))
    lo <- sum(vapply(l, function(t) max(0, sum(t[, 1]) - sum(t[2, ])), 0)); s <- lo - 1 + seq_along(d); x <- sum(a[1, 1, ])
    dn <- function(b) { w <- log(d) + s * b; w <- exp(w - max(w)); w / sum(w) }
    root <- function(f) exp(uniroot(f, c(-9, 9), tol = 1e-13)$root)
    al <- (1 - conf) / 2
    lim <- c(root(function(b) sum(dn(b)[s >= x]) - al), root(function(b) sum(dn(b)[s <= x]) - al))
    est <- root(function(b) sum(s * dn(b)) - x)
    stopifnot(abs(lim / r$conf.int - 1) < 5e-3, abs(est / r$estimate - 1) < 5e-3)
    add(sprintf("common_odds_ratio(%s, method='exact', confidence=%.2f)", k, conf), conf_low = lim[1], conf_high = lim[2], more.conditional_estimate = est, tol = 1e-8, source = base_r("uniroot on dhyper, within 0.5% of mantelhaen.test(exact = TRUE)"))
    # risk ratio, Greenland and Robins, from metafor
    m <- metafor::rma.mh(ai = a[1, 1, ], bi = a[1, 2, ], ci = a[2, 1, ], di = a[2, 2, ], measure = "RR", level = 100 * conf, drop00 = FALSE)
    add(sprintf("common_risk_ratio(%s, confidence=%.2f)", k, conf), estimate = exp(m$beta), conf_low = exp(m$ci.lb), conf_high = exp(m$ci.ub), more.log_std_error = m$se, source = pkg("metafor", "metafor::rma.mh"))
    m <- metafor::rma.mh(ai = a[1, 1, ], bi = a[1, 2, ], ci = a[2, 1, ], di = a[2, 2, ], measure = "RD", level = 100 * conf, drop00 = FALSE)
    add(sprintf("common_risk_difference(%s, confidence=%.2f)", k, conf), estimate = m$beta, std_error = m$se, conf_low = m$ci.lb, conf_high = m$ci.ub, statistic = m$zval, p_value = m$pval, source = pkg("metafor", "metafor::rma.mh, Sato variance"))
    for (w in c("MN", "MH")) {
      s2 <- ratesci::scoreci(x1 = a[1, 1, ], n1 = a[1, 1, ] + a[1, 2, ], x2 = a[2, 1, ], n2 = a[2, 1, ] + a[2, 2, ], distrib = "bin", contrast = "RD", level = conf, stratified = TRUE, weighting = w, skew = FALSE, simpleskew = FALSE, bcf = TRUE, precis = 10, warn = FALSE, hetplot = FALSE)
      e <- s2$estimates[1, ]
      nm <- if (w == "MN") "miettinen-nurminen" else "miettinen-nurminen cmh weights"
      add(sprintf("common_risk_difference(%s, method='%s', confidence=%.2f)", k, nm, conf), estimate = e[["est"]], conf_low = e[["lower"]], conf_high = e[["upper"]], tol = 2e-8, source = pkg("ratesci", sprintf("ratesci::scoreci(weighting = '%s', skew = FALSE)", w)))
    }
    # Yan and Su, Newcombe, from tern
    long <- do.call(rbind, lapply(seq_along(l), function(i) data.frame(rsp = rep(c(TRUE, FALSE, TRUE, FALSE), c(t(l[[i]]))), grp = rep(c("a", "a", "b", "b"), c(t(l[[i]]))), s = i)))
    grp <- factor(long$grp, c("b", "a"))
    q <- tern::prop_diff_strat_nc(long$rsp, grp, factor(long$s), weights_method = "cmh", conf_level = conf)
    add(sprintf("common_risk_difference(%s, method='newcombe', confidence=%.2f)", k, conf), estimate = q$diff, conf_low = q$diff_ci[1], conf_high = q$diff_ci[2], source = pkg("tern", "tern::prop_diff_strat_nc"))
  }
  s2 <- ratesci::scoreci(x1 = a[1, 1, ], n1 = a[1, 1, ] + a[1, 2, ], x2 = a[2, 1, ], n2 = a[2, 1, ] + a[2, 2, ], distrib = "bin", contrast = "RD", stratified = TRUE, weighting = "MN", skew = FALSE, simpleskew = FALSE, bcf = TRUE, theta0 = .1, precis = 10, warn = FALSE)
  add(sprintf("common_risk_difference(%s, method='miettinen-nurminen', not_worse_by=.1, higher_is_better=False)", k), p_value = s2$pval[1, "pval_left"], tol = 1e-8, source = pkg("ratesci", "ratesci::scoreci(theta0 = 0.1)"))

  ## minimum risk weights: least of sum(w^2 v) + (sum(w d) - sum(f d))^2, sum(w) = 1
  x1 <- a[1, 1, ]; x2 <- a[2, 1, ]; n1 <- x1 + a[1, 2, ]; n2 <- x2 + a[2, 2, ]; n <- n1 + n2
  p1 <- x1 / n1; p2 <- x2 / n2; d <- p1 - p2; v <- p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2; f <- n / sum(n)
  K <- length(d)
  w <- solve(rbind(cbind(2 * diag(v) + 2 * outer(d, d), 1), c(rep(1, K), 0)), c(2 * d * sum(f * d), 1))[1:K]
  e <- sum(w * d); cc <- 3 / 16 / sum(n1 * n2 / n); if (cc >= abs(e)) cc <- 0; se <- sqrt(sum(w^2 * v)); z <- qnorm(.975)
  p <- (x1 + x2) / n; s0 <- sqrt(sum(w^2 * p * (1 - p) * (1 / n1 + 1 / n2)))
  src <- base_r("solve() on the problem of Mehrotra and Railkar 2000")
  add(sprintf("common_risk_difference(%s, method='minimum risk')", k), estimate = e, std_error = se, conf_low = e - cc - z * se, conf_high = e + cc + z * se, statistic = sign(e) * (abs(e) - cc) / s0, more.weights.0 = w[1], source = src)
  add(sprintf("common_risk_difference(%s, method='minimum risk uncorrected')", k), estimate = e, conf_low = e - z * se, conf_high = e + z * se, statistic = e / s0, more.weights.1 = w[2], source = src)

  ## equal odds ratios
  for (tar in c(TRUE, FALSE)) {
    b <- DescTools::BreslowDayTest(a, correct = tar)
    add(sprintf("breslow_day(%s, tarone=%s)", k, if (tar) "True" else "False"), statistic = b$statistic, df = b$parameter, p_value = b$p.value, tol = 1e-7, source = pkg("DescTools", "DescTools::BreslowDayTest"))
  }
  ways <- as.matrix(expand.grid(lapply(l, function(t) max(0, sum(t[, 1]) - sum(t[2, ])):min(sum(t[1, ]), sum(t[, 1])))))
  ways <- ways[rowSums(ways) == sum(x1), , drop = FALSE]
  pr <- rowSums(vapply(seq_along(l), function(i) dhyper(ways[, i], n1[i], n2[i], x1[i] + x2[i], log = TRUE), numeric(nrow(ways))))
  mine <- sum(dhyper(x1, n1, n2, x1 + x2, log = TRUE)); pr0 <- exp(pr - max(pr))
  add(sprintf("zelen(%s)", k), p_value = sum(pr0[pr <= mine + 1e-9]) / sum(pr0), tol = 1e-11, source = base_r("dhyper over all tables"))

  ## qualitative interaction, by integration over the mix of chi-square
  up <- sum((d^2 / v)[d > 0]); down <- sum((d^2 / v)[d < 0]); q <- min(up, down)
  add(sprintf("gail_simon(%s)", k), statistic = q, more.positive = up, p_value = if (q == 0) 1 else sum(dbinom(1:(K - 1), K - 1, .5) * pchisq(q, 1:(K - 1), lower.tail = FALSE)), source = base_r("pchisq, dbinom"))
  add(sprintf("mantel_fleiss(%s)", k), statistic = attr(tern:::mantel_fleiss_crit(table(grp, factor(long$rsp, c(TRUE, FALSE)), long$s), TRUE), "value"), source = pkg("tern", "tern:::mantel_fleiss_crit"))
}

## ---- r by c by k --------------------------------------------------------
big <- list(
  list(rbind(c(7, 9, 4), c(3, 8, 10), c(2, 6, 12)), rbind(c(12, 3, 5), c(8, 8, 6), c(4, 7, 9))),
  list(rbind(c(5, 3, 2, 1), c(2, 4, 4, 6)), rbind(c(8, 1, 0, 2), c(3, 5, 2, 2)), rbind(c(0, 2, 6, 3), c(1, 1, 4, 9)))
)
for (l in big) {
  k <- pyt(l); a <- cube(l); names(dimnames(a)) <- NULL
  r <- mantelhaen.test(a)
  add(sprintf("cmh(%s)", k), statistic = r$statistic, df = r$parameter, p_value = r$p.value, source = base_r("mantelhaen.test"))
  dimnames(a) <- list(g = letters[seq_len(dim(a)[1])], y = seq_len(dim(a)[2]), s = seq_len(dim(a)[3]))
  long <- as.data.frame(as.table(a)); long <- long[rep(seq_len(nrow(long)), long$Freq), ]
  for (sc in c("table", "modridit", "rank", "ridit")) {
    vs <- if (sc == "table") list(1:dim(a)[1], 1:dim(a)[2]) else NULL
    long$gs <- as.numeric(long$g); long$ys <- as.numeric(long$y)
    if (sc != "table") {
      by <- function(z) ave(z, long$s, FUN = function(u) rank(u) / switch(sc, rank = 1, ridit = length(u), modridit = length(u) + 1))
      long$gs <- by(long$gs); long$ys <- by(long$ys)
    }
    # rank and ridit scores by hand, then the same quadratic form in coin
    r <- coin::independence_test(ys ~ g | s, data = long, teststat = "quadratic")
    add(sprintf("cmh(%s, kind='row means', scores='%s')", k, sc), statistic = coin::statistic(r), df = r@statistic@df, p_value = coin::pvalue(r), source = pkg("coin", "coin::independence_test"))
    r <- coin::independence_test(ys ~ gs | s, data = long, teststat = "quadratic")
    add(sprintf("cmh(%s, kind='correlation', scores='%s')", k, sc), statistic = coin::statistic(r), df = 1, p_value = coin::pvalue(r), source = pkg("coin", "coin::independence_test"))
  }
  long$gs <- c(0, 25, 100)[as.integer(long$g)]
  long$ys <- c(1, 2, 4, 8)[as.integer(long$y)]
  r <- coin::independence_test(ys ~ gs | s, data = long, teststat = "quadratic")
  add(sprintf("cmh(%s, kind='correlation', row_scores=%s, column_scores=%s)", k, py(c(0, 25, 100)[seq_len(dim(a)[1])]), py(c(1, 2, 4, 8)[seq_len(dim(a)[2])])), statistic = coin::statistic(r), p_value = coin::pvalue(r), source = pkg("coin", "coin::independence_test"))
}

## ---- one share over strata ----------------------------------------------
yan_su <- function(x, n, conf) {
  z <- qnorm(1 - (1 - conf) / 2); p <- x / n; v <- p * (1 - p) / n
  # u = squared quantile of the strata, one equation instead of a repetition
  w_of <- function(u) { w <- 1 / ((v + u / (4 * n^2)) / (1 + u / n)^2); w / sum(w) }
  g <- function(u) { w <- w_of(u); u - z^2 * sum(w^2 * v) / sum(w * sqrt(v))^2 }
  u <- uniroot(g, c(1e-8, 2 * z^2), tol = 1e-14)$root
  w <- w_of(u); each <- mapply(function(a, b) prop.test(a, b, conf.level = 1 - 2 * pnorm(-sqrt(u)), correct = FALSE)$conf.int, x, n)
  list(w = w, ci = c(each %*% w), est = sum(w * p))
}
for (q in list(list(c(20, 35, 12), c(50, 60, 20)), list(c(3, 40), c(12, 200)), list(c(9, 1, 6, 30), c(10, 14, 44, 61)))) {
  for (conf in c(.95, .90)) {
    r <- suppressWarnings(yan_su(q[[1]], q[[2]], conf))
    k <- sprintf("stratified_proportion(%s, %s, confidence=%.2f)", py(q[[1]]), py(q[[2]]), conf)
    add(k, estimate = r$est, conf_low = r$ci[1], conf_high = r$ci[2], more.weights.0 = r$w[1], tol = 1e-8, source = base_r("uniroot on the equations of Yan and Su 2010"))
    w <- seq_along(q[[1]]) / sum(seq_along(q[[1]]))
    rsp <- unlist(mapply(function(a, b) rep(c(TRUE, FALSE), c(a, b - a)), q[[1]], q[[2]], SIMPLIFY = FALSE))
    t <- tern::prop_strat_wilson(rsp, factor(rep(seq_along(w), q[[2]])), weights = w, conf_level = conf)
    add(sprintf("stratified_proportion(%s, %s, %s, %.2f)", py(q[[1]]), py(q[[2]]), py(seq_along(w)), conf), estimate = sum(w * q[[1]] / q[[2]]), conf_low = t$conf_int[1], conf_high = t$conf_int[2], source = pkg("tern", "tern::prop_strat_wilson"))
  }
}

## ---- van Elteren --------------------------------------------------------
x <- c(12.1, 9.4, 8.8, 15.2, 11, 11, 7.5, 13.3, 10.2); sx <- c(1, 1, 1, 2, 2, 2, 3, 3, 3)
y <- c(8.8, 7.1, 10.4, 9.9, 12.5, 11, 6.1, 5.5, 10.2, 9.7); sy <- c(1, 1, 1, 1, 2, 2, 3, 3, 3, 3)
b <- data.frame(v = c(x, y), g = factor(rep(1:2, c(length(x), length(y)))), s = factor(c(sx, sy)))
b$r <- ave(b$v, b$s, FUN = function(u) rank(u) / (length(u) + 1))
r <- coin::independence_test(r ~ g | s, data = b, teststat = "scalar")
add(sprintf("van_elteren(%s, %s, %s, %s)", py(x), py(y), py(sx), py(sy)), more.z = coin::statistic(r), statistic = coin::statistic(r)^2, p_value = coin::pvalue(r), source = pkg("coin", "coin::independence_test"))

out <- do.call(rbind, out)
write.csv(out, file.path(dirname(dirname(sub("--file=", "", grep("--file=", commandArgs(), value = TRUE)))), "expected", "strata.csv"), row.names = FALSE, quote = c(1, 2, 5, 6))
cat(nrow(out), "values\n")
