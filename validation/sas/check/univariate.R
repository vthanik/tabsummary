# PROC UNIVARIATE and PROC MEANS again in R. Quantiles by rule 2 of R, which is rule 5 of SAS.
qt5 <- function(x, p) unname(quantile(x, p, type = 2, na.rm = TRUE))
sas_mode <- function(x) { t <- table(x); if (max(t) == 1) NA else min(as.numeric(names(t)[t == max(t)])) }
base <- function(x) c("mean" = mean(x), "sd" = sd(x), "median" = qt5(x, .5), "variance" = var(x), "mode" = sas_mode(x),
  "range" = diff(range(x)), "iqr" = qt5(x, .75) - qt5(x, .25))
steps <- c("p99" = .99, "p95" = .95, "p90" = .9, "q3" = .75, "p50" = .5, "q1" = .25, "p10" = .1, "p5" = .05, "p1" = .01)
# The signed rank test of SAS: exact up to 20 values, then a t approximation.
signed_rank <- function(x) {
  x <- x[x != 0]; n <- length(x); r <- rank(abs(x)); s <- sum(r[x > 0]) - n * (n + 1) / 4
  if (n <= 20) {
    w <- 0; for (k in r) w <- c(w, w + k)
    p <- mean(abs(w - sum(r) / 2) >= abs(s + n * (n + 1) / 4 - sum(r) / 2) - 1e-9)
  } else {
    t <- table(r); v <- n * (n + 1) * (2 * n + 1) / 24 - sum(t * (t + 1) * (t - 1)) / 48
    z <- s * sqrt(n - 1) / sqrt(n * v - s^2); p <- 2 * pt(-abs(z), n - 1)
  }
  c(s, p)
}
sign_test <- function(x) { a <- sum(x > 0); b <- sum(x < 0); c((a - b) / 2, binom.test(a, a + b)$p.value) }
d <- data_of("univariate_pressure")
for (k in c("systolic", "diastolic")) {
  x <- d[[k]]; put(c(base(x), "max" = max(x), vapply(steps, function(p) qt5(x, p), 0), "min" = min(x)), prefix = paste0(k, " "))
}
x <- d$systolic; n <- length(x)
put(c("trimmed mean 1" = mean(x, trim = 1.01 / n), "trimmed mean 3" = mean(x, trim = 3.01 / n), "MAD" = mad(x, constant = 1)))
d <- data_of("univariate_exam"); put(base(d$score))
d <- data_of("univariate_speed"); x <- rep(d$speed, d$count); n <- length(x)
put(c("n" = n, "mean" = mean(x), "sum" = sum(x), "sd" = sd(x), "variance" = var(x), "cv" = 100 * sd(x) / mean(x), "se" = sd(x) / sqrt(n)))
put(c("skewness" = e1071::skewness(x, type = 2), "kurtosis" = e1071::kurtosis(x, type = 2)), "e1071")
d <- data_of("univariate_belts"); s <- d$strength; w <- d$width
put(c("strength mean" = mean(s), "width mean" = mean(w), "strength sd" = sd(s), "strength max" = max(s), "strength min" = min(s),
  "strength p95" = qt5(s, .95), "strength p5" = qt5(s, .05), "strength p20" = qt5(s, .2), "width p20" = qt5(w, .2), "strength p40" = qt5(s, .4), "width p40" = qt5(w, .4)))
d <- data_of("univariate_heights"); x <- d$height; n <- length(x)
sdl <- function(conf) sd(x) * sqrt((n - 1) / qchisq(c((1 + conf) / 2, (1 - conf) / 2), n - 1))
t <- t.test(x, mu = 66)
put(c("mean" = mean(x), limits(t$conf.int, "mean"), "sd" = sd(x), limits(sdl(.95), "sd"), "variance" = var(x),
  "mean low 90%" = t.test(x, conf.level = .9)$conf.int[1], "mean high 90%" = t.test(x, conf.level = .9)$conf.int[2],
  "sd low 90%" = sdl(.9)[1], "sd high 90%" = sdl(.9)[2], "median" = qt5(x, .5), "q1" = qt5(x, .25), "q3" = qt5(x, .75), "p5" = qt5(x, .05), "p95" = qt5(x, .95),
  "t" = t$statistic[[1]], "t p" = t$p.value, setNames(sign_test(x - 66), c("sign M", "sign p")), setNames(signed_rank(x - 66), c("signed rank S", "signed rank p"))))
# Limits of the median: a pair of ranks around the middle, wider one step at a time,
# until it covers 90%.
s <- sort(x); l <- floor((n + 1) / 2); u <- l + 1; cover <- function() pbinom(u - 1, n, .5) - pbinom(l - 1, n, .5)
while (cover() < .9) { l <- l - 1; if (cover() < .9) u <- u + 1 }
put(c("median low 90%" = s[l], "median high 90%" = s[u]))
d <- data_of("univariate_paired_scores"); x <- d$post - d$pre; t <- t.test(x)
put(c(base(x), "t" = t$statistic[[1]], "t p" = t$p.value, setNames(sign_test(x), c("sign M", "sign p")), setNames(signed_rank(x), c("signed rank S", "signed rank p"))))
for (e in c("camis_signed_rank_small", "camis_signed_rank_large")) {
  d <- data_of(e); x <- d$b - d$a; t <- t.test(x)
  put(c("mean difference" = mean(x), "sd" = sd(x), "t" = t$statistic[[1]], "t p" = t$p.value, "signed rank" = signed_rank(x)[1],
    "signed rank p" = signed_rank(x)[2], "sign p" = sign_test(x)[2], "median" = qt5(x, .5), "q1" = qt5(x, .25), "q3" = qt5(x, .75)))
}
d <- data_of("means_grades"); x <- d$score
put(c("all n" = length(x), "all mean" = mean(x), "all sd" = sd(x), "all min" = min(x), "all max" = max(x)))
g <- function(s, y) x[d$status == s & d$year == y]
put(c("1 97 mean" = mean(g(1, 97)), "1 97 sd" = sd(g(1, 97)), "1 97 min" = min(g(1, 97)), "1 97 max" = max(g(1, 97)), "1 98 mean" = mean(g(1, 98)),
  "1 98 sd" = sd(g(1, 98)), "2 97 mean" = mean(g(2, 97)), "2 97 sd" = sd(g(2, 97)), "2 98 mean" = mean(g(2, 98))))
