# PROC LIFETEST again in R.
library(survival)
curve_of <- function(time, event) survfit(Surv(time, event) ~ 1, conf.type = "log-log")
steps <- function(f, prefix, at) {
  s <- summary(f, times = at)
  left <- vapply(at, function(t) sum(f$n.event[f$time > t] + f$n.censor[f$time > t]) + sum(f$n.censor[f$time == t]), 0)
  put(setNames(c(s$surv, left), c(paste("survival at", at), paste("left at", at))), "survival", prefix = prefix)
  k <- s$surv > 0
  put(setNames(s$std.err[k], paste("se at", at[k])), "survival", prefix = prefix)
}
quarters <- function(f, prefix) {
  q <- quantile(f, c(.25, .5, .75))
  for (i in 1:3) {
    v <- c(q$quantile[i], q$lower[i], q$upper[i]); names(v) <- paste0(c("q25", "median", "q75")[i], c("", " low", " high"))
    put(v, "survival", prefix = prefix)
  }
}
# Weighted log-rank of k groups with strata: observed less expected, and its variance.
weighted <- function(time, event, group, strata = 1, weight = function(n, d, s, before, all) 1) {
  g <- factor(group); k <- nlevels(g); u <- numeric(k); V <- matrix(0, k, k); strata <- rep_len(strata, length(time))
  for (b in unique(strata)) {
    i <- strata == b; s <- 1; r <- 1
    for (t in sort(unique(time[i & event == 1]))) {
      y <- as.numeric(table(g[i & time >= t])); d <- as.numeric(table(g[i & time == t & event == 1])); n <- sum(y); e <- sum(d)
      before <- s; s <- s * (1 - e / n); r <- r * (1 - e / (n + 1))
      w <- weight(n, e, s, before, r)
      u <- u + w * (d - e * y / n)
      if (n > 1) V <- V + w^2 * e * (n - e) / (n - 1) * (diag(y / n, k) - outer(y, y) / n^2)
    }
  }
  x <- sum(u[-1] * solve(V[-1, -1, drop = FALSE], u[-1]))
  pairs <- outer(seq_len(k), seq_len(k), Vectorize(function(i, j) (u[i] - u[j])^2 / (V[i, i] + V[j, j] - 2 * V[i, j])))
  structure(c(x, pchisq(x, k - 1, lower.tail = FALSE), u), pairs = pairs, variance = V[1, 1])
}
by_risk <- function(n, d, s, before, all) n
d <- data_of("lifetest_rats")
e <- read.csv(file.path(root, "examples", "lifetest_rats", "expected.csv"))$element
for (g in 1:0) {
  x <- d[d$treatment == g, ]; f <- curve_of(x$days, x$died); pre <- c("placebo: ", "drug: ")[g + 1]
  at <- sort(unique(x$days[x$died == 1])); at <- at[paste0(pre, "survival at ", at) %in% e]
  steps(f, pre, at); quarters(f, pre)
  # SAS stops the mean at the last event.
  m <- summary(f, rmean = max(x$days[x$died == 1]))$table; n <- sum(x$died)
  put(setNames(m[c("rmean", "se(rmean)")] * c(1, sqrt(n / (n - 1))), c("mean", "mean se")), "survival", prefix = pre)
  if (g == 1) put(c("events" = n, "censored" = sum(1 - x$died), "percent censored" = 100 * mean(1 - x$died)), prefix = pre)
}
t <- survdiff(Surv(days, died) ~ treatment, d); s <- survdiff(Surv(days, died) ~ treatment + strata(sex), d)
put(c("log-rank" = t$chisq, "log-rank p" = pchisq(t$chisq, 1, lower.tail = FALSE), "log-rank, strata sex" = s$chisq, "log-rank, strata sex p" = pchisq(s$chisq, 1, lower.tail = FALSE)), "survival")
w <- weighted(d$days, d$died, d$treatment, 1, by_risk); s <- weighted(d$days, d$died, d$treatment, d$sex, by_risk)
put(c("wilcoxon" = w[1], "wilcoxon p" = w[2], "wilcoxon, strata sex" = s[1], "wilcoxon, strata sex p" = s[2]))

d <- data_of("lifetest_lung"); e <- read.csv(file.path(root, "examples", "lifetest_lung", "expected.csv"))$element
cells <- c("adeno", "large", "small", "squamous")
for (g in cells) {
  x <- d[d$cell == g, ]; f <- curve_of(x$days, x$died); pre <- paste0(g, ": ")
  at <- sort(unique(x$days[x$died == 1])); at <- at[paste0(pre, "survival at ", at) %in% e]
  steps(f, pre, at)
}
t <- survdiff(Surv(days, died) ~ cell, d); w <- weighted(d$days, d$died, d$cell, 1, by_risk)
put(c("log-rank" = t$chisq, "log-rank df" = 3, "log-rank p" = pchisq(t$chisq, 3, lower.tail = FALSE), setNames(t$obs - t$exp, paste("log-rank statistic", cells))), "survival")
put(c("wilcoxon" = w[1], "wilcoxon p" = w[2]))

d <- data_of("lifetest_rmst")
# Here SAS leaves out the factor m / (m - 1) that it uses for the mean above.
area <- function(g, tau) summary(survfit(Surv(days, died) ~ 1, d[d$cell == g, ]), rmean = tau)$table[c("rmean", "se(rmean)")]
m <- sapply(cells, area, 186); s <- m[2, ]
put(setNames(c(m[1, ], s), c(paste(cells, "rmst"), paste(cells, "rmst se"))), "survival")
l <- sapply(cells, area, 90)
put(setNames(c(90 - l[1, ], l[2, ]), c(paste(cells, "lost to 90"), paste(cells, "lost to 90 se"))), "survival")
C <- cbind(1, -diag(3)); x <- C %*% m[1, ]; x <- sum(x * solve(C %*% diag(s^2) %*% t(C), x))
put(c("test of all four" = x, "test of all four p" = pchisq(x, 3, lower.tail = FALSE)))
for (p in combn(4, 2, simplify = FALSE)) {
  a <- m[1, p[1]] - m[1, p[2]]; b <- sqrt(sum(s[p]^2))
  put(setNames(c(a, b, (a / b)^2, 2 * pnorm(-abs(a / b))), paste0(cells[p[1]], "-", cells[p[2]], c(" difference", " se", " chi-square", " p"))))
}

d <- data_of("lifetest_competing"); e <- read.csv(file.path(root, "examples", "lifetest_competing", "expected.csv"))$element
who <- c("ALL", "low risk", "high risk")
f <- cmprsk::cuminc(d$days / 365.25, d$status, d$disease)
for (g in 1:3) {
  at <- as.numeric(sub(" years", "", sub(".* at ", "", grep(paste0("^", who[g], " at "), e, value = TRUE))))
  t <- cmprsk::timepoints(f[paste(g, 1)], at); est <- as.numeric(t$est); se <- sqrt(as.numeric(t$var))
  put(setNames(c(est, se), c(paste(who[g], "at", at, "years"), paste(who[g], "se at", at, "years"))), "cmprsk")
  k <- est > 0; z <- qnorm(.975) * se[k] / (est[k] * log(est[k]))
  put(setNames(c(est[k]^exp(-z), est[k]^exp(z)), c(paste(who[g], "low at", at[k], "years"), paste(who[g], "high at", at[k], "years"))), "cmprsk")
}
put(c("gray" = f$Tests[1, 1], "gray p" = f$Tests[1, 2], "gray df" = f$Tests[1, 3]), "cmprsk")

d <- data_of("lifetest_transplant"); d$event <- as.integer(d$status > 0)
p <- function(k, name) {
  t <- survdiff(Surv(days, event) ~ disease, d[d$disease %in% k, ])
  put(setNames(c(t$chisq, pchisq(t$chisq, length(k) - 1, lower.tail = FALSE)), paste0(name, c("", " p"))), "survival")
}
p(1:3, "log-rank")
# SAS takes the variance of a pair from the test of all three groups.
w <- attr(weighted(d$days, d$event, d$disease), "pairs")
for (k in list(list(1, 3, "ALL against high risk"), list(1, 2, "ALL against low risk"), list(2, 3, "high risk against low risk"))) {
  x <- w[k[[1]], k[[2]]]; put(setNames(c(x, pchisq(x, 1, lower.tail = FALSE)), paste0(k[[3]], c("", " p"))))
}

d <- data_of("lifetest_life_table")
t <- KMsurv::lifetab(c(d$year, NA), sum(d$died + d$withdrawn), d$withdrawn, d$died)
k <- d$year < 15; t <- t[k, ]; d <- d[k, ]
q <- d$died / t$nrisk
put(setNames(c(t$nrisk, q, t$surv, t$se.surv[-1]), c(paste("year", d$year, "at risk"), paste("year", d$year, "share"),
  paste("year", d$year, "survival at start"), paste("year", d$year[-1], "survival se"))), "KMsurv")

file <- file.path(root, "cache", "whas500_survival.csv")
if (file.exists(file)) {
  d <- data_of("whas500_survival"); y <- round(d$lenfol / 365.25, 2)
  f <- curve_of(y[d$afb == 0], d$fstat[d$afb == 0]); s <- summary(f, times = c(1, 3, 5))
  put(setNames(c(s$surv, s$std.err), c(paste("no at", c("1 year", "3 years", "5 years")), paste("no at", c("1 year", "3 years", "5 years"), "se"))), "survival")
  q <- quantile(f, c(.25, .5, .75))
  put(c("no median" = q$quantile[[2]], "no median low" = q$lower[[2]], "no q25" = q$quantile[[1]], "no q25 low" = q$lower[[1]], "no q25 high" = q$upper[[1]],
    "no q75" = q$quantile[[3]], "no q75 low" = q$lower[[3]]), "survival")
  t <- survdiff(Surv(y, d$fstat) ~ d$afb); w <- weighted(y, d$fstat, d$afb, 1, by_risk)
  put(c("log-rank" = t$chisq, "log-rank p" = pchisq(t$chisq, 1, lower.tail = FALSE)), "survival")
  put(c("wilcoxon" = w[1], "wilcoxon p" = w[2]))
  m <- summary(coxph(Surv(d$lenfol, d$fstat) ~ I(1 - d$afb), ties = "breslow"))
  put(c("log hazard ratio" = m$coefficients[1, 1], "log hazard ratio se" = m$coefficients[1, 3], "hazard ratio" = m$conf.int[1, 1],
    "hazard ratio low" = m$conf.int[1, 3], "hazard ratio high" = m$conf.int[1, 4], "hazard ratio chi-square" = m$coefficients[1, 4]^2, "hazard ratio p" = m$coefficients[1, 5]), "survival")
  fh <- function(a, b) function(n, d, s, before, all) before^a * (1 - before)^b
  one <- function(name, x) setNames(x[1:2], paste0(name, c("", " p")))
  g <- function(name, w) put(one(name, weighted(d$lenfol, d$fstat, d$afb, 1, w)))
  from_survival <- function(name, rho) {
    t <- survdiff(Surv(lenfol, fstat) ~ afb, d, rho = rho)
    put(one(name, c(t$chisq, pchisq(t$chisq, 1, lower.tail = FALSE))), "survival")
  }
  from_survival("log-rank in days", 0)
  from_survival("fleming 1 0", 1) # survdiff(rho = 1) is this test, and not "peto".
  g("wilcoxon in days", by_risk)
  for (w in list(c(0, 1), c(1, 1), c(.5, .5), c(.5, 2))) g(paste("fleming", w[1], w[2]), fh(w[1], w[2]))
  g("tarone", function(n, d, s, before, all) sqrt(n))
  g("peto", function(n, d, s, before, all) all)
  g("modified peto", function(n, d, s, before, all) all * n / (n + 1))
  # Weight: 1 / survival before the event, and never more than 1 / 0.5.
  g("modestly weighted", function(n, d, s, before, all) 1 / max(before, .5))
  # MaxCombo: the largest of four tests that belong together. Its p-value comes from the
  # normal distribution of all four; the correlations come from the products of the weights.
  four <- list(c(0, 0), c(1, 0), c(0, 1), c(1, 1))
  z <- vapply(four, function(w) sqrt(weighted(d$lenfol, d$fstat, d$afb, 1, fh(w[1], w[2]))[1]), 0)
  part <- function(w) attr(weighted(d$lenfol, d$fstat, d$afb, 1, fh(w[1], w[2])), "variance")
  C <- outer(1:4, 1:4, Vectorize(function(i, j) part((four[[i]] + four[[j]]) / 2)))
  set.seed(254)
  exact <- mvtnorm::GenzBretz(maxpts = 5e6, abseps = 1e-8, releps = 0)
  k <- mvtnorm::pmvnorm(rep(-max(z), 4), rep(max(z), 4), corr = cov2cor(C), algorithm = exact)
  put(c("maxcombo" = max(z)))
  put(c("maxcombo p" = 1 - as.numeric(k)), "mvtnorm", 1e-2)
}
