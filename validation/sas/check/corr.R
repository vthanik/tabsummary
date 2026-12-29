# PROC CORR again in R.
pairs_of <- function(d, a, b) { k <- stats::complete.cases(d[c(a, b)]); list(d[[a]][k], d[[b]][k]) }
d <- data_of("corr_fitness")
for (p in list(c("weight", "oxygen"), c("weight", "runtime"), c("oxygen", "runtime"))) {
  z <- pairs_of(d, p[1], p[2])
  for (m in c("pearson", "spearman", "kendall")) {
    t <- suppressWarnings(cor.test(z[[1]], z[[2]], method = m, exact = FALSE))
    e <- t$estimate[[1]]; n <- length(z[[1]])
    # SAS uses the t distribution for Spearman, as for Pearson.
    pv <- if (m == "spearman") 2 * pt(-abs(e * sqrt((n - 2) / (1 - e^2))), n - 2) else t$p.value
    put(setNames(c(e, pv), paste(c(m, m), p[1], p[2], c("", "p")) |> trimws()))
  }
}
data_of("corr_fisher")
for (p in list(c("weight", "oxygen"), c("weight", "runtime"), c("oxygen", "runtime"))) {
  z <- pairs_of(d, p[1], p[2]); n <- length(z[[1]]); r <- cor(z[[1]], z[[2]])
  f <- atanh(r); b <- r / 2 / (n - 1)
  put(setNames(c(tanh(f - b), tanh(f - b + c(-1, 1) * qnorm(.975) / sqrt(n - 3)), 2 * pnorm(-abs(f) * sqrt(n - 3))),
    paste(p[1], p[2], c("estimate", "low", "high", "p"))))
}
d <- data_of("corr_iris")
v <- c("sepal_length", "sepal_width", "petal_length", "petal_width")
for (a in v) { x <- d[[a]]; put(setNames(c(mean(x, na.rm = TRUE), sd(x, na.rm = TRUE)), paste(sub("_", " ", a), c("mean", "sd")))) }
for (a in v[3:4]) for (b in v[1:2]) {
  z <- pairs_of(d, a, b); t <- cor.test(z[[1]], z[[2]])
  put(setNames(c(t$estimate, t$p.value), paste(sub("_", " ", a), sub("_", " ", b), c("", "p")) |> trimws()))
}
