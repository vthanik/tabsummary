# PROC TTEST again in R.
sd_limits <- function(s, df, conf = .95) s * sqrt(df / qchisq(c((1 + conf) / 2, (1 - conf) / 2), df))
one <- function(x, name = "", mu = 0) {
  t <- t.test(x, mu = mu)
  put(c(limits(t$conf.int, trimws(paste(name, "mean"))), limits(sd_limits(sd(x), length(x) - 1), trimws(paste(name, "sd")))))
  put(setNames(c(mean(x), sd(x), sd(x) / sqrt(length(x))), trimws(paste(name, c("mean", "sd", "se")))))
}
d <- data_of("ttest_one_group"); x <- d$time
t <- t.test(x, mu = 80, alternative = "greater", conf.level = .9)
put(c(n = length(x), mean = mean(x), sd = sd(x), se = sd(x) / sqrt(length(x)), min = min(x), max = max(x),
  "mean low, one-sided 90%" = t$conf.int[1], limits(sd_limits(sd(x), length(x) - 1, .9), "sd"),
  df = t$parameter[[1]], t = t$statistic[[1]], "p, greater" = t$p.value))
two <- function(x, y) {
  a <- t.test(x, y, var.equal = TRUE); b <- t.test(x, y); v <- var.test(x, y)
  f <- max(v$statistic[[1]], 1 / v$statistic[[1]])
  put(c("difference" = mean(x) - mean(y), "pooled sd" = a$stderr / sqrt(1 / length(x) + 1 / length(y)), "pooled se" = a$stderr,
    limits(a$conf.int, "pooled"), limits(b$conf.int, "welch"), "pooled t" = a$statistic[[1]], "pooled p" = a$p.value,
    "welch df" = b$parameter[[1]], "welch t" = b$statistic[[1]], "welch p" = b$p.value, "folded F" = f, "folded F p" = v$p.value))
  invisible(list(a, b))
}
d <- data_of("ttest_two_groups")
r <- two(d$score[d$group == "f"], d$score[d$group == "m"])
put(c("welch se" = r[[2]]$stderr, "pooled df" = r[[1]]$parameter[[1]]))
for (g in c("f", "m")) one(d$score[d$group == g], g)
d <- data_of("ttest_graze")
two(d$gain[d$group == "continuous"], d$gain[d$group == "controlled"])
for (g in c("continuous", "controlled")) one(d$gain[d$group == g], g)
d <- data_of("ttest_reading"); x <- rep(d$score, d$count)
one(x, mu = 30); t <- t.test(x, mu = 30)
put(c(n = length(x), min = min(x), max = max(x), df = t$parameter[[1]], t = t$statistic[[1]], p = t$p.value))
d <- data_of("ttest_paired"); x <- d$before - d$after; t <- t.test(d$before, d$after, paired = TRUE)
put(c(n = length(x), difference = mean(x), sd = sd(x), se = t$stderr, limits(t$conf.int), limits(sd_limits(sd(x), length(x) - 1), "sd"),
  df = t$parameter[[1]], t = t$statistic[[1]], p = t$p.value))
d <- data_of("ttest_crossover")
half <- function(name, x, y, sums) {
  a <- t.test(x / 2, y / 2, var.equal = TRUE); b <- t.test(x / 2, y / 2)
  v <- setNames(c(a$estimate[[1]] - a$estimate[[2]], a$conf.int, b$conf.int, a$statistic, a$p.value, b$statistic, b$p.value),
    paste(name, c("difference", "pooled low", "pooled high", "welch low", "welch high", "pooled t", "pooled p", "welch t", "welch p")))
  put(v)
  if (name == "treatment") put(c("treatment pooled se" = a$stderr, "treatment welch se" = b$stderr, "treatment welch df" = b$parameter[[1]],
    "pooled sd" = a$stderr / sqrt(1 / length(x) + 1 / length(y))))
}
gap <- d$period1 - d$period2; k <- d$first == "for"
half("treatment", gap[k], gap[!k])
half("period", gap[k], -gap[!k])
d <- data_of("ttest_bioequivalence"); l <- log(d$test / d$reference)
a <- t.test(l); b <- t.test(l, conf.level = .9)
cv <- function(s) sqrt(exp(s^2) - 1)
put(c(n = length(l), ratio = exp(mean(l)), cv = cv(sd(l)), "min ratio" = exp(min(l)), "max ratio" = exp(max(l)),
  "ratio low 95%" = exp(a$conf.int[1]), "ratio high 95%" = exp(a$conf.int[2]), "ratio low 90%" = exp(b$conf.int[1]), "ratio high 90%" = exp(b$conf.int[2]),
  limits(cv(sd_limits(sd(l), length(l) - 1)), "cv")))
