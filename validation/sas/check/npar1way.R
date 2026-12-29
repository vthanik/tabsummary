# PROC NPAR1WAY again in R.
suppressPackageStartupMessages(library(coin))
# Normal and t approximation of the rank sum of group a, as SAS prints it.
rank_sum <- function(x, a, correct = TRUE) {
  r <- rank(x); n <- length(x); m <- sum(a); s <- sum(r[a])
  e <- m * mean(r); v <- m * (n - m) / n * var(r)
  gap <- s - e; if (correct) gap <- sign(gap) * max(abs(gap) - .5, 0)
  z <- gap / sqrt(v)
  list(s = s, sd = sqrt(v), z = z, p1 = pnorm(-abs(z)), p2 = 2 * pnorm(-abs(z)), t1 = pt(-abs(z), n - 1), t2 = 2 * pt(-abs(z), n - 1))
}
d <- data_of("npar1way_arthritis"); d <- d[rep(seq_len(nrow(d)), d$count), ]; a <- d$treatment == "Active"
w <- rank_sum(d$response, a); k <- kruskal.test(d$response, factor(a))
put(c("rank sum active" = w$s, "rank sum placebo" = sum(rank(d$response)) - w$s, "standard deviation of the rank sum" = w$sd,
  "z" = w$z, "p, one-sided" = w$p1, "p" = w$p2, "t p, one-sided" = w$t1, "t p" = w$t2,
  "kruskal-wallis" = k$statistic[[1]], "kruskal-wallis p" = k$p.value))
median_scores <- function(x) {
  n <- length(x); s <- as.numeric(rank(x, ties.method = "first") > (n + 1) / 2)
  if (n %% 2) s[rank(x, ties.method = "first") == (n + 1) / 2] <- 0
  ave(s, x)
}
s <- median_scores(d$response)
m <- independence_test(s ~ g, data.frame(s, g = factor(a, c(TRUE, FALSE))), teststat = "scalar")
z <- statistic(m)[[1]]
put(c("median score active" = sum(s[a]), "median z" = z, "median p, one-sided" = pnorm(-abs(z)), "median p" = 2 * pnorm(-abs(z)),
  "median chi-square" = z^2, "median chi-square p" = pchisq(z^2, 1, lower.tail = FALSE)), "coin")
data_of("npar1way_edf")
k <- suppressWarnings(ks.test(d$response[a], d$response[!a], exact = FALSE)); D <- k$statistic[[1]]
n <- nrow(d); ka <- D * sqrt(sum(a) * sum(!a) / n)
put(c("D" = D, "KS" = ka / sqrt(n), "KSa" = ka, "p" = k$p.value))
d <- data_of("npar1way_exact"); a <- d$stimulant == 2
w <- rank_sum(d$time, a, correct = FALSE); k <- kruskal.test(d$time, d$stimulant)
put(c("rank sum" = w$s, "z" = w$z, "p, one-sided" = w$p1, "p" = w$p2, "t p, one-sided" = w$t1, "t p" = w$t2,
  "kruskal-wallis" = k$statistic[[1]], "kruskal-wallis p" = k$p.value))
x <- data.frame(time = d$time, g = factor(d$stimulant, 2:1))
put(c("exact p" = pvalue(wilcox_test(time ~ g, x, distribution = "exact"))[[1]],
  "exact p, one-sided" = pvalue(wilcox_test(time ~ g, x, distribution = "exact", alternative = "greater"))[[1]]), "coin")
d <- data_of("npar1way_hodges_lehmann")
shift <- function(x, y, conf) {
  all <- sort(outer(x, y, `-`)); m <- length(x); n <- length(y); z <- qnorm((1 + conf) / 2)
  v <- m * n / (m + n) * var(rank(c(x, y)))
  list(shift = median(all), all = all, v = v, z = z, m = m, n = n)
}
x <- d$time[d$stimulant == 2]; y <- d$time[d$stimulant == 1]
h <- shift(x, y, .98)
C <- floor(h$m * h$n / 2 - h$z * sqrt(h$v)); lo <- h$all[C]; hi <- h$all[h$m * h$n + 1 - C]
put(c("shift" = h$shift, "low, asymptotic" = lo, "high, asymptotic" = hi, "standard error" = (hi - lo) / 2 / h$z))
# Exact limits as the manual describes them: from the distribution of the number of
# pairs, with equal values as they are (coin gives 0.82 here, a rank further in).
exact_shift <- function(x, y, conf) {
  m <- length(x); n <- length(y); r <- round(2 * rank(c(x, y)))
  ways <- matrix(0, m + 1, sum(r) + 1); ways[1, 1] <- 1
  for (k in r) for (i in m:1) { at <- (k + 1):ncol(ways); ways[i + 1, at] <- ways[i + 1, at] + ways[i, at - k] }
  p <- ways[m + 1, ] / sum(ways[m + 1, ]); u <- (seq_along(p) - 1) / 2 - m * (m + 1) / 2
  k <- p > 0; p <- p[k]; u <- u[k]; a <- (1 - conf) / 2
  low <- ceiling(min(u[rev(cumsum(rev(p))) <= a])); high <- floor(max(u[cumsum(p) <= a]))
  all <- sort(outer(x, y, `-`)); all[c(m * n - low + 1, m * n - high)]
}
put(setNames(exact_shift(x, y, .98), c("low, exact", "high, exact")))
savage_scores <- function(x) { n <- length(x); s <- cumsum(1 / (n:1)) - 1; ave(s[rank(x, ties.method = "first")], x) }
d <- data_of("npar1way_savage"); q <- data.frame(s = savage_scores(d$days), g = factor(d$treatment))
k <- independence_test(s ~ g, q, teststat = "quadratic")
put(c("savage" = statistic(k)[[1]], "savage p" = pvalue(k)[[1]]), "coin")
exact <- function(s, g) {
  # Every way to share the values between three groups, with the statistic of each.
  n <- table(g); N <- length(s); first <- combn(N, n[1]); all <- 0; high <- 0
  f <- function(a, b, c) a^2 / n[1] + b^2 / n[2] + c^2 / n[3]
  seen <- f(sum(s[g == 1]), sum(s[g == 2]), sum(s[g == 3])); T <- sum(s)
  second <- combn(N - n[1], n[2])
  for (i in seq_len(ncol(first))) {
    rest <- s[-first[, i]]; a <- sum(s[first[, i]])
    b <- colSums(matrix(rest[second], n[2])); v <- f(a, b, T - a - b)
    all <- all + length(v); high <- high + sum(v >= seen - 1e-9)
  }
  high / all
}
put(c("savage exact p" = exact(q$s, d$treatment)))
d <- data_of("npar1way_gossypol"); g <- factor(d$dose); r <- rank(d$gain)
a <- anova(lm(gain ~ g, d)); k <- kruskal.test(d$gain, g)
put(c("anova F" = a$F[1], "anova p" = a$`Pr(>F)`[1], "anova sum of squares among" = a$`Sum Sq`[1], "anova sum of squares within" = a$`Sum Sq`[2],
  setNames(tapply(r, g, sum), paste("rank sum", levels(g))), "kruskal-wallis" = k$statistic[[1]], "kruskal-wallis df" = k$parameter[[1]], "kruskal-wallis p" = k$p.value))
for (z in list(list("median test", median_scores(d$gain)), list("savage", savage_scores(d$gain)),
  list("van der waerden", { n <- nrow(d); ave(qnorm(rank(d$gain, ties.method = "first") / (n + 1)), d$gain) }))) {
  k <- independence_test(s ~ g, data.frame(s = z[[2]], g), teststat = "quadratic")
  put(setNames(c(statistic(k)[[1]], pvalue(k)[[1]]), paste0(z[[1]], c("", " p"))), "coin")
}
F <- ecdf(d$gain); at <- sort(unique(d$gain)); n <- table(g); N <- nrow(d)
gap <- sapply(levels(g), function(l) ecdf(d$gain[g == l])(at) - F(at))
ks <- max(sqrt(colSums(t(gap^2) * as.numeric(n)) / N)); tie <- as.numeric(table(d$gain))
cm <- sum(colSums(t(gap^2) * as.numeric(n)) * tie) / N^2
put(c("KS" = ks, "KSa" = ks * sqrt(N), "CM" = cm, "CMa" = cm * N))
d <- data_of("npar1way_two_doses"); a <- d$dose == .04
w <- rank_sum(d$gain, a); k <- kruskal.test(d$gain, d$dose); f <- anova(lm(gain ~ factor(dose), d))
put(c("anova F" = f$F[1], "anova p" = f$`Pr(>F)`[1], "rank sum 0.04" = w$s, "z" = w$z, "p, one-sided" = w$p1, "p" = w$p2,
  "t p, one-sided" = w$t1, "t p" = w$t2, "kruskal-wallis" = k$statistic[[1]], "kruskal-wallis p" = k$p.value))
d <- data_of("camis_kruskal"); k <- kruskal.test(d$value, factor(d$group))
put(c("chi-square" = k$statistic[[1]], "df" = k$parameter[[1]], "p" = k$p.value))
d <- data_of("camis_birth_weight"); a <- d$group == "smoker"; x <- d$value[a]; y <- d$value[!a]
u <- rank_sum(d$value, a, FALSE); w <- rank_sum(d$value, a); k <- kruskal.test(d$value, factor(a))
put(c("rank sum smoker" = u$s, "z corrected" = w$z, "p corrected" = w$p2, "z" = u$z, "p" = u$p2,
  "kruskal-wallis chi-square" = k$statistic[[1]], "kruskal-wallis p" = k$p.value))
put(c("p exact" = pvalue(wilcox_test(value ~ factor(group), d, distribution = "exact"))[[1]]), "coin")
h <- shift(x, y, .95); C <- floor(h$m * h$n / 2 - h$z * sqrt(h$v))
put(c("shift" = h$shift, "shift low" = h$all[C], "shift high" = h$all[h$m * h$n + 1 - C]))
put(limits(exact_shift(x, y, .95), "shift exact"))
