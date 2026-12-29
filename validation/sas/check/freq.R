# PROC FREQ again in R.
suppressPackageStartupMessages({library(vcd); library(DescTools)})
# fisher.test finds its limits only roughly, so they are solved here to the end.
exact_odds <- function(m, half = 0) {
  x <- m[1, 1]; k <- sum(m[1, ]); a <- sum(m[, 1]); b <- sum(m[, 2]); g <- max(0, k - b):min(k, a)
  w <- function(l) { v <- dhyper(g, a, b, k, log = TRUE) + g * l; v <- exp(v - max(v)); v / sum(v) }
  up <- function(l) sum(w(l)[g > x]) + (1 - half) * w(l)[g == x] - .025
  down <- function(l) sum(w(l)[g < x]) + (1 - half) * w(l)[g == x] - .025
  exp(c(uniroot(up, c(-20, 20), tol = 1e-12)$root, uniroot(down, c(-20, 20), tol = 1e-12)$root))
}
stats_2x2 <- function(m, prefix = "") {
  p <- suppressWarnings(chisq.test(m, correct = FALSE))
  g <- GTest(m)
  a <- suppressWarnings(assocstats(m))
  row <- rep(row(m), m); col <- rep(col(m), m)
  n <- sum(m); r <- cor(row, col)
  mh <- (n - 1) * r^2
  put(c("chi-square" = p$statistic[[1]], "chi-square p" = p$p.value), "stats", prefix = prefix)
  put(c("likelihood ratio" = g$statistic[[1]], "likelihood ratio p" = g$p.value[[1]]), "DescTools", prefix = prefix)
  put(c("mantel-haenszel" = mh, "mantel-haenszel p" = pchisq(mh, 1, lower.tail = FALSE)), "stats", prefix = prefix)
  put(c("phi" = sqrt(p$statistic[[1]] / n), "contingency coefficient" = a$contingency, "cramer v" = a$cramer), "vcd", prefix = prefix)
  if (all(dim(m) == 2)) {
    k <- suppressWarnings(chisq.test(m))
    put(c("corrected" = k$statistic[[1]], "corrected p" = k$p.value), "stats", prefix = prefix)
    put(c("fisher p" = fisher.test(m)$p.value,
      "fisher left" = fisher.test(m, alternative = "less")$p.value,
      "fisher right" = fisher.test(m, alternative = "greater")$p.value,
      "fisher table" = dhyper(m[1, 1], sum(m[, 1]), sum(m[, 2]), sum(m[1, ]))
    ), "stats", prefix = prefix)
  }
}
tab <- function(d, a, b, la = unique(d[[a]]), lb = unique(d[[b]])) {
  unclass(xtabs(d$count ~ factor(d[[a]], la) + factor(d[[b]], lb)))
}
d <- data_of("freq_summer")
yn <- c("yes", "no")
stats_2x2(tab(d, "internship", "enrollment", yn, yn), "all: ")
for (g in c("boys", "girls")) stats_2x2(tab(d[d$gender == g, ], "internship", "enrollment", yn, yn), paste0(g, ": "))
a <- xtabs(count ~ internship + enrollment + gender, d)
m <- mantelhaen.test(a, correct = FALSE)
put(c("cmh" = m$statistic[[1]], "cmh p" = m$p.value))

d <- data_of("freq_kappa")
lv <- c("terrible", "poor", "marginal", "clear")
m <- tab(d, "first", "second", lv, lv)
k <- Kappa(m, weights = "Equal-Spacing")
q <- qnorm(.975)
put(c("kappa" = k$Unweighted[[1]], "kappa se" = k$Unweighted[[2]],
  "kappa low" = k$Unweighted[[1]] - q * k$Unweighted[[2]], "kappa high" = k$Unweighted[[1]] + q * k$Unweighted[[2]],
  "weighted kappa" = k$Weighted[[1]], "weighted kappa se" = k$Weighted[[2]],
  "weighted kappa low" = k$Weighted[[1]] - q * k$Weighted[[2]], "weighted kappa high" = k$Weighted[[1]] + q * k$Weighted[[2]]
), "vcd")
z <- irr::kappa2(cbind(rep(row(m), m), rep(col(m), m)))
put(c("z" = z$statistic, "p" = z$p.value, "se when kappa is 0" = z$value / z$statistic), "irr")

d <- data_of("freq_goodness")
hair <- c("fair", "red", "medium", "dark", "black")
for (g in 1:2) {
  n <- vapply(hair, function(h) sum(d$count[d$region == g & d$hair == h]), 0)
  x <- chisq.test(n, p = c(30, 12, 30, 25, 3) / 100)
  put(c(setNames(100 * n / sum(n), paste("percent", hair)), "chi-square" = x$statistic[[1]], "p" = x$p.value), prefix = paste0("region ", g, " "))
}

d <- data_of("freq_binomial")
x <- sum(d$count[d$eyes == "brown"]); n <- sum(d$count); p <- x / n
b <- function(m, conf = .9) limits(unlist(binom::binom.confint(x, n, conf.level = conf, methods = m)[c("lower", "upper")]))
put(c("brown" = p, "brown se" = sqrt(p * (1 - p) / n)))
put(b("ac"), "binom", prefix = "brown agresti-coull ")
put(b("exact"), "binom", prefix = "brown exact ")
put(b("wilson"), "binom", prefix = "brown wilson ")
t <- prop.test(x, n, .5, correct = FALSE)
z <- sign(p - .5) * sqrt(t$statistic[[1]])
put(c("brown z" = z, "brown p, one-sided" = pnorm(z), "brown p" = t$p.value))
x <- sum(d$count[d$hair == "fair"]); p <- x / n; s <- sqrt(p * (1 - p) / n)
put(c("fair" = p, "fair se" = s, "fair z lower" = (p - .18) / s, "fair z upper" = (p - .38) / s,
  "fair p equivalence" = max(pnorm((p - .18) / s, lower.tail = FALSE), pnorm((p - .38) / s)),
  "fair wald low 90%" = p - qnorm(.95) * s, "fair wald high 90%" = p + qnorm(.95) * s))

d <- data_of("freq_heart")
m <- tab(d, "exposure", "response", 1:0, 1:0)
stats_2x2(m)
p <- m[, 1] / rowSums(m)
or <- unname(m[1, 1] * m[2, 2] / m[1, 2] / m[2, 1]); s <- sqrt(sum(1 / m))
put(c("odds ratio" = or, "odds ratio low" = or * exp(-q * s), "odds ratio high" = or * exp(q * s)))
put(limits(exact_odds(m), "odds ratio exact"))
put(c("chi-square exact p" = {
  g <- 0:min(sum(m[1, ]), sum(m[, 1])); g <- g[sum(m[1, ]) - g <= sum(m[, 2])]
  w <- dhyper(g, sum(m[, 1]), sum(m[, 2]), sum(m[1, ]))
  sum(w[abs(g - sum(m[1, ]) * sum(m[, 1]) / sum(m)) >= abs(m[1, 1] - sum(m[1, ]) * sum(m[, 1]) / sum(m)) - 1e-9])
}))
rr <- function(k, name) {
  z <- metafor::rma(ai = m[1, k], bi = m[1, 3 - k], ci = m[2, k], di = m[2, 3 - k], measure = "RR", method = "FE")
  put(setNames(exp(c(z$beta[1], z$ci.lb, z$ci.ub)), paste0(name, c("", " low", " high"))), "metafor")
}
rr(1, "risk ratio"); rr(2, "risk ratio of no")

d <- data_of("freq_eyes_hair")
m <- tab(d, "eyes", "hair")
stats_2x2(m)
put(c("chi-square p, long" = suppressWarnings(chisq.test(m))$p.value))
put(c("likelihood ratio p, long" = GTest(m)$p.value[[1]]), "DescTools")

d <- data_of("freq_migraine")
a <- xtabs(count ~ factor(treatment, c("Active", "Placebo")) + factor(response, c("Better", "Same")) + gender, d)
m <- mantelhaen.test(a, correct = FALSE)
put(c("cmh" = m$statistic[[1]], "cmh p" = m$p.value, "odds ratio MH" = m$estimate[[1]],
  "odds ratio MH low" = m$conf.int[1], "odds ratio MH high" = m$conf.int[2]))
bd <- BreslowDayTest(a)
put(c("breslow-day" = bd$statistic[[1]], "breslow-day p" = bd$p.value), "DescTools")
common <- function(measure, method, col) {
  z <- metafor::escalc(measure, ai = a[1, col, ], bi = a[1, 3 - col, ], ci = a[2, col, ], di = a[2, 3 - col, ])
  if (method == "MH") {
    x <- metafor::rma.mh(ai = a[1, col, ], bi = a[1, 3 - col, ], ci = a[2, col, ], di = a[2, 3 - col, ], measure = measure)
  } else {
    x <- metafor::rma(yi, vi, data = z, method = "FE")
  }
  exp(c(x$beta[1], x$ci.lb, x$ci.ub))
}
for (k in list(c("odds ratio", "OR", "logit", 1), c("risk ratio", "RR", "MH", 1), c("risk ratio", "RR", "logit", 1),
  c("risk ratio of same", "RR", "MH", 2), c("risk ratio of same", "RR", "logit", 2))) {
  put(setNames(common(k[2], k[3], as.integer(k[4])), paste0(k[1], " ", k[3], c("", " low", " high"))), "metafor")
}

d <- data_of("freq_trend")
m <- tab(d, "dose", "adverse", lb = c("No", "Yes"))
t <- prop.trend.test(m[, 1], rowSums(m))
z <- -sqrt(t$statistic[[1]])
put(c("trend z" = z, "trend p, one-sided" = pnorm(z), "trend p" = t$p.value))
g <- function(f, name) {
  r <- f(m, conf.level = .95)
  put(setNames(as.numeric(r), paste0(name, c("", " low", " high"))), "DescTools")
  put(setNames((r[[3]] - r[[2]]) / 2 / q, paste(name, "se")), "DescTools")
}
g(GoodmanKruskalGamma, "gamma"); g(StuartTauC, "tau-c")
# The errors of DescTools are other ones than those of SAS for these measures. So:
# the delta method for counts, with numerical derivatives.
delta <- function(f, name) {
  n <- sum(m); p <- m / n
  h <- numDeriv::grad(function(v) f(matrix(v, nrow(m))), c(p))
  e <- f(p); s <- sqrt((sum(p * h^2) - sum(p * h)^2) / n)
  put(setNames(c(e, s, e - q * s, e + q * s), paste0(name, c("", " se", " low", " high"))), "numDeriv")
}
pairs <- function(p) {
  up <- function(i, j) sum(p[seq_len(nrow(p)) > i, seq_len(ncol(p)) > j])
  down <- function(i, j) sum(p[seq_len(nrow(p)) > i, seq_len(ncol(p)) < j])
  s <- 0
  for (i in seq_len(nrow(p))) for (j in seq_len(ncol(p))) s <- s + p[i, j] * (up(i, j) - down(i, j))
  2 * s
}
wr <- function(p) sum(p)^2 - sum(rowSums(p)^2)
wc <- function(p) sum(p)^2 - sum(colSums(p)^2)
delta(function(p) pairs(p) / sqrt(wr(p) * wc(p)), "tau-b")
# In the manual the answer is the row and the dose the column.
delta(function(p) pairs(p) / wc(p), "somers C given R")
delta(function(p) pairs(p) / wr(p), "somers R given C")
weighted <- function(p, a, b) cov.wt(cbind(a[row(p)], b[col(p)]), c(p) / sum(p), cor = TRUE)$cor[1, 2]
delta(function(p) weighted(p, 0:4, 1:2), "pearson")
middle <- function(x) cumsum(x) - x / 2
delta(function(p) weighted(p, middle(rowSums(p)), middle(colSums(p))), "spearman")
row <- rep(row(m), m); col <- rep(col(m), m)
ct <- coin::oneway_test(dose ~ no, data.frame(no = factor(col == 1, c(TRUE, FALSE)), dose = row - 1), distribution = "exact", alternative = "less")
put(c("trend exact p, one-sided" = as.numeric(coin::pvalue(ct))), "coin")
ct <- coin::oneway_test(dose ~ no, data.frame(no = factor(col == 1, c(TRUE, FALSE)), dose = row - 1), distribution = "exact")
put(c("trend exact p" = as.numeric(coin::pvalue(ct))), "coin")

d <- data_of("freq_friedman")
f <- friedman.test(value ~ emotion | subject, d)
put(c("friedman" = f$statistic[[1]], "friedman p" = f$p.value))
r <- ave(d$value, d$subject, FUN = rank)
kt <- kruskal.test(d$value, d$emotion)
put(c("row mean scores without strata" = kt$statistic[[1]], "row mean scores without strata p" = kt$p.value))

d <- data_of("freq_cochran_q")
w <- d[rep(seq_len(nrow(d)), d$count), ]
for (g in c("F", "U")) {
  s <- w[w$drug_a == g, ]
  m <- table(factor(s$drug_b, c("F", "U")), factor(s$drug_c, c("F", "U")))
  t <- mcnemar.test(m, correct = FALSE); k <- Kappa(m)$Unweighted
  pre <- if (g == "F") "A favorable: " else "A unfavorable: "
  put(c("mcnemar" = t$statistic[[1]], "mcnemar p" = t$p.value), prefix = pre)
  put(c("kappa" = k[[1]], "kappa se" = k[[2]], "kappa low" = k[[1]] - q * k[[2]], "kappa high" = k[[1]] + q * k[[2]]), "vcd", prefix = pre)
}
cq <- CochranQTest(as.matrix(sapply(w[1:3], function(x) as.integer(x == "F"))))
put(c("cochran Q" = cq$statistic[[1]], "cochran Q p" = cq$p.value), "DescTools")
put(c("A percent favorable" = 100 * mean(w$drug_a == "F"), "C percent favorable" = 100 * mean(w$drug_c == "F")))

# From CAMIS
d <- data_of("camis_one_share"); x <- d$yes; n <- d$n; p <- x / n
put(c("share" = p, "share se" = sqrt(p * (1 - p) / n)))
b <- function(m) as.numeric(unlist(binom::binom.confint(x, n, methods = m)[c("lower", "upper")]))
for (k in list(c("agresti-coull", "ac"), c("exact", "exact"), c("jeffreys", ""), c("logit", "logit"), c("wald", "asymptotic"), c("wilson", "wilson"))) {
  if (k[1] == "jeffreys") put(limits(qbeta(c(.025, .975), x + .5, n - x + .5), "jeffreys")) else put(limits(b(k[2]), k[1]), "binom")
}
put(limits(BlakerCI::binom.blaker.limits(x, n), "blaker"), "BlakerCI", 1e-4)
mid <- function(k, side) uniroot(function(t) pbinom(k - 1, n, t) + dbinom(k, n, t) / 2 - side, c(1e-6, 1 - 1e-6), tol = 1e-12)$root
put(c("mid-p low" = mid(x, .975), "mid-p high" = mid(x, .025)))
put(limits(prop.test(x, n)$conf.int, "wilson corrected"))
put(limits(p + c(-1, 1) * (q * sqrt(p * (1 - p) / n) + .5 / n), "wald corrected"))
lr <- function(t) 2 * (x * log(p / t) + (n - x) * log((1 - p) / (1 - t))) - qchisq(.95, 1)
put(c("likelihood ratio low" = uniroot(lr, c(1e-6, p), tol = 1e-12)$root, "likelihood ratio high" = uniroot(lr, c(p, 1 - 1e-6), tol = 1e-12)$root))
t <- prop.test(x, n, .5, correct = FALSE); put(c("z" = -sqrt(t$statistic[[1]]), "p" = t$p.value))

d <- data_of("camis_two_shares"); x <- d$yes; n <- d$n
p <- x / n; s <- sqrt(sum(p * (1 - p) / n))
put(c("difference" = p[1] - p[2], "difference se" = s))
bd <- function(m) as.numeric(BinomDiffCI(x[1], n[1], x[2], n[2], method = m))[2:3]
for (k in list(c("wald", "wald"), c("wald corrected", "waldcc"), c("agresti-caffo", "ac"), c("newcombe", "score"), c("newcombe corrected", "scorecc"), c("hauck-anderson", "ha"))) {
  put(limits(bd(k[2]), paste("difference", k[1])), "DescTools", 1e-4)
}
for (k in c(TRUE, FALSE)) {
  r <- ratesci::scoreci(x[1], n[1], x[2], n[2], contrast = "RD", skew = FALSE, bcf = k, precis = 10)$estimates
  put(limits(r[1, c("lower", "upper")], paste("difference", if (k) "miettinen-nurminen" else "mee")), "ratesci")
}
put(c("risk ratio" = p[1] / p[2]))
r <- ratesci::scoreci(x[1], n[1], x[2], n[2], contrast = "RR", skew = FALSE, precis = 8)$estimates
put(limits(r[1, c("lower", "upper")], "risk ratio miettinen-nurminen"), "ratesci", 1e-5)
r <- ratesci::scoreci(x[1], n[1], x[2], n[2], contrast = "RR", skew = FALSE, bcf = FALSE, precis = 8)$estimates
put(limits(r[1, c("lower", "upper")], "risk ratio koopman"), "ratesci", 1e-5)
r <- ratesci::scoreci(x[1], n[1], x[2], n[2], contrast = "OR", skew = FALSE, precis = 8, or_bias = FALSE)$estimates
put(limits(r[1, c("lower", "upper")], "odds ratio miettinen-nurminen"), "ratesci", 1e-5)
r <- ratesci::scoreci(x[1], n[1], x[2], n[2], contrast = "OR", skew = FALSE, bcf = FALSE, precis = 8, or_bias = FALSE)$estimates
put(limits(r[1, c("lower", "upper")], "odds ratio score"), "ratesci", 1e-5)
m <- cbind(x, n - x)
z <- metafor::rma(ai = m[1, 1], bi = m[1, 2], ci = m[2, 1], di = m[2, 2], measure = "RR", method = "FE")
put(limits(exp(c(z$ci.lb, z$ci.ub)), "risk ratio wald"), "metafor")
or <- unname(m[1, 1] * m[2, 2] / m[1, 2] / m[2, 1]); s <- sqrt(sum(1 / m))
put(c("odds ratio" = or, limits(or * exp(c(-q, q) * s), "odds ratio wald")))
put(limits(exact_odds(m), "odds ratio exact"))
put(limits(exact_odds(m, .5), "odds ratio mid-p"))
loss <- function(a, b) -sum(dbinom(x, n, c(a, b), log = TRUE))
best <- loss(p[1], p[2])
profile <- function(second, name, middle) {
  f <- function(l) {
    top <- if (second(.99, exp(l)) < 1) 1 - 1e-9 else exp(-l) * (1 - 1e-9)
    2 * (optimize(function(b) loss(second(b, exp(l)), b), c(1e-9, top), tol = 1e-12)$objective - best) - qchisq(.95, 1)
  }
  l <- log(middle)
  put(limits(exp(c(uniroot(f, c(l - 1.5, l), tol = 1e-11)$root, uniroot(f, c(l, l + 1.5), tol = 1e-11)$root)), name), tolerance = 1e-5)
}
profile(function(b, r) b * r, "risk ratio likelihood ratio", p[1] / p[2])
profile(function(b, r) b * r / (1 - b + b * r), "odds ratio likelihood ratio", or)
r <- exact2x2::uncondExact2x2(x[2], n[2], x[1], n[1], parmtype = "difference", method = "score", conf.int = TRUE, tsmethod = "central")
put(limits(r$conf.int, "difference exact score"), "exact2x2", 2e-3)

d <- data_of("camis_strata_shares"); A <- d[d$group == "active", ]; B <- d[d$group == "placebo", ]
mh <- metafor::rma.mh(ai = A$yes, n1i = A$n, ci = B$yes, n2i = B$n, measure = "RD")
w <- A$n * B$n / (A$n + B$n); pa <- A$yes / A$n; pb <- B$yes / B$n; dd <- sum(w * (pa - pb)) / sum(w)
P <- sum((A$n^2 * B$yes - B$n^2 * A$yes + A$n * B$n * (B$n - A$n) / 2) / (A$n + B$n)^2)
Q <- sum((A$yes * (B$n - B$yes) + B$yes * (A$n - A$yes)) / (2 * (A$n + B$n)))
s <- sqrt((dd * P + Q) / sum(w)^2)
put(c("mantel-haenszel difference" = mh$beta[[1]]), "metafor")
put(c("mantel-haenszel se" = s, limits(dd + c(-q, q) * s, "mantel-haenszel")))
r <- ratesci::scoreci(A$yes, A$n, B$yes, B$n, contrast = "RD", skew = FALSE, stratified = TRUE, weighting = "MN", precis = 8)
put(limits(r$estimates[1, c("lower", "upper")], "stratified miettinen-nurminen"), "ratesci", 1e-5)
put(c("stratified miettinen-nurminen difference" = r$estimates[[1, "est"]]), "ratesci", 1e-4)
put(c("stratified miettinen-nurminen p" = r$pval[[1, "pval2sided"]], "stratified miettinen-nurminen chi-square" = r$pval[[1, "chisq"]]), "ratesci", 1e-5)
mn <- t(sapply(1:3, function(i) as.numeric(ratesci::scoreci(A$yes[i], A$n[i], B$yes[i], B$n[i], contrast = "RD", skew = FALSE, precis = 8)$estimates[1, c("lower", "upper")])))
middle <- rowMeans(mn); s <- (mn[, 2] - mn[, 1]) / 2 / q; dd <- sum(middle / s^2) / sum(1 / s^2); s <- 1 / sqrt(sum(1 / s^2))
put(c("summary score difference" = dd, "summary score se" = s, limits(dd + c(-q, q) * s, "summary score")), "ratesci", 1e-5)
r <- tern::prop_diff_strat_nc(
  rsp = rep(rep(c(TRUE, FALSE), 6), c(rbind(d$yes, d$n - d$yes))),
  grp = factor(rep(d$group, d$n), c("placebo", "active")), strata = factor(rep(d$age_group, d$n))
)
put(limits(r$diff_ci, "newcombe"), "tern")

d <- data_of("camis_paired_shares"); m <- matrix(c(d$yes_yes, d$no_yes, d$yes_no, d$no_no), 2)
n <- sum(m); dd <- (m[1, 2] - m[2, 1]) / n; s <- sqrt((m[1, 2] + m[2, 1]) / n - dd^2) / sqrt(n)
put(c("difference" = dd, "wald se" = s, limits(dd + c(-q, q) * s, "wald")))
r <- ratesci::rdpairci(c(t(m)))$estimates
put(limits(r["AS(Tango)", c("lower", "upper")], "score"), "ratesci", 1e-4)

d <- data_of("freq_cholesterol")
x <- factor(rep(d$status, d$count), c("", "Borderline", "Desirable", "High"))
for (start in c("", "with missing: ")) {
  n <- if (nzchar(start)) table(x) else table(droplevels(x[x != ""]))
  names(n)[names(n) == ""] <- "missing"
  words <- list("n" = n, "percent" = 100 * prop.table(n), "cumulative n" = cumsum(n), "cumulative percent" = 100 * cumsum(n) / sum(n))
  for (w in names(words)) put(setNames(as.numeric(words[[w]]), paste0(start, names(n), " ", w)), "base")
}

d <- data_of("camis_colds"); m <- matrix(c(d$yes_yes, d$no_yes, d$yes_no, d$no_no), 2)
t <- mcnemar.test(m, correct = FALSE); k <- Kappa(m)$Unweighted
put(c("mcnemar chi-square" = t$statistic[[1]], "mcnemar p" = t$p.value))
put(c("kappa" = k[[1]], "kappa se" = k[[2]], limits(k[[1]] + c(-q, q) * k[[2]], "kappa")), "vcd")

cube <- function(d) {
  s <- unique(d$age_group); g <- unique(d$group)
  aperm(array(t(as.matrix(d[c("female", "male")])), c(2, length(g), length(s)), list(c("female", "male"), g, s)), c(2, 1, 3))
}
d <- data_of("camis_cmh_two"); a <- cube(d)
m <- mantelhaen.test(a, correct = FALSE)
put(c("any difference chi-square" = m$statistic[[1]], "row means chi-square" = m$statistic[[1]], "correlation chi-square" = m$statistic[[1]],
  "any difference p" = m$p.value, "correlation p" = m$p.value,
  "odds ratio mantel-haenszel" = m$estimate[[1]], limits(m$conf.int, "odds ratio mantel-haenszel")))
bd <- BreslowDayTest(a)
put(c("breslow-day chi-square" = bd$statistic[[1]], "breslow-day p" = bd$p.value), "DescTools")
for (k in list(c("odds ratio logit", "OR", "logit"), c("risk ratio mantel-haenszel", "RR", "MH"), c("risk ratio logit", "RR", "logit"))) {
  put(setNames(common(k[2], k[3], 1), paste0(k[1], c("", " low", " high"))), "metafor")
}
for (s in dimnames(a)[[3]]) {
  u <- a[, , s]; z <- function(m) as.numeric(BinomDiffCI(u[1, 1], sum(u[1, ]), u[2, 1], sum(u[2, ]), method = m))
  put(c(setNames(z("wald")[1], paste(s, "difference")), limits(z("wald")[2:3], paste(s, "difference wald"))), "DescTools")
  put(limits(z("mn")[2:3], paste(s, "difference miettinen-nurminen")), "DescTools", 1e-4)
}
d <- data_of("camis_cmh_three"); a <- cube(d)
l <- as.data.frame(as.table(a)); l <- l[rep(seq_len(nrow(l)), l$Freq), ]
g <- coin::cmh_test(Var2 ~ Var1 | Var3, l)
put(c("any difference chi-square" = coin::statistic(g)[[1]], "any difference df" = 2, "any difference p" = as.numeric(coin::pvalue(g)),
  "row means chi-square" = coin::statistic(g)[[1]], "row means p" = as.numeric(coin::pvalue(g))), "coin")
g <- coin::independence_test(as.integer(Var2) ~ as.integer(Var1) | Var3, l, teststat = "quadratic")
put(c("correlation chi-square" = coin::statistic(g)[[1]], "correlation p" = as.numeric(coin::pvalue(g))), "coin")
for (e in c("camis_jonckheere_stay", "camis_jonckheere_dose")) {
  d <- data_of(e); o <- ordered(d$group, unique(d$group))
  j <- suppressWarnings(clinfun::jonckheere.test(d$value, o))
  put(c("statistic" = j$statistic[[1]]), "clinfun")
  j <- PMCMRplus::jonckheereTest(d$value, o)
  put(c("z" = j$statistic[[1]], "p" = j$p.value), "PMCMRplus")
  if (e == "camis_jonckheere_stay") put(c("p one side" = j$p.value / 2), "PMCMRplus")
}
