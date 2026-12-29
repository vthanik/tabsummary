# PROC STDRATE, MIANALYZE and MULTTEST again in R.
q <- qnorm(.975)
d <- data_of("stdrate_florida"); put(c("all rate" = 1e5 * sum(d$events) / sum(d$years))); d <- d[d$events > 0, ]
r <- 1e5 * d$events / d$years; s <- 1e5 * sqrt(d$events) / d$years
put(setNames(c(r, s, r - q * s, r + q * s), c(paste(d$age, "rate"), paste(d$age, "se"), paste(d$age, "low"), paste(d$age, "high"))))
d <- data_of("stdrate_two_states"); A <- d[d$state == "Alaska", ]; B <- d[d$state == "Florida", ]; n <- paste(A$sex, A$age)
stopifnot(identical(n, paste(B$sex, B$age)))
for (i in seq_along(n)) {
  m <- glm(events ~ c(1, 0) + offset(log(years)), poisson, rbind(A[i, ], B[i, ]), control = glm.control(1e-14, 100)); s <- summary(m)$coefficients[2, ]
  put(setNames(c(1000 * A$events[i] / A$years[i], 1000 * B$events[i] / B$years[i], exp(c(s[1], s[1] - q * s[2], s[1] + q * s[2]))), paste(n[i], c("Alaska rate", "Florida rate", "ratio", "ratio low", "ratio high"))))
}
d <- data_of("stdrate_school"); A <- d[d$smoking == "No", ]; B <- d[d$smoking == "Yes", ]
for (i in 1:6) { p <- c(A$cases[i] / A$children[i], B$cases[i] / B$children[i]); e <- p[1] - p[2]; s <- sqrt(p[1] * (1 - p[1]) / A$children[i] + p[2] * (1 - p[2]) / B$children[i])
  put(setNames(c(e, s, e - q * s, e + q * s), paste0("stratum", i, c(" difference", " difference se", " difference low", " difference high")))) }
w <- A$children * B$children / (A$children + B$children); pa <- A$cases / A$children; pb <- B$cases / B$children
m <- metafor::rma.mh(ai = A$cases, n1i = A$children, ci = B$cases, n2i = B$children, measure = "RD"); e <- sum(w * (pa - pb)) / sum(w)
# STDRATE takes the plain variance of each stratum, not the one of Sato that metafor uses.
s <- sqrt(sum(w^2 * (pa * (1 - pa) / A$children + pb * (1 - pb) / B$children))) / sum(w)
put(c("common difference" = m$beta[[1]]), "metafor")
put(c("common difference se" = s, "common difference low" = e - q * s, "common difference high" = e + q * s, "common difference z" = e / s, "common difference p" = 2 * pnorm(-abs(e / s))))
d <- data_of("mianalyze_fitness")
for (i in 1:3) { x <- d[i, ]; T <- x$within + (1 + 1 / x$sets) * x$between
  l <- (1 + 1 / x$sets) * x$between / T; nu <- (x$sets - 1) / l^2; k <- x$df_complete; o <- (k + 1) / (k + 3) * k * (1 - l); f <- 1 / (1 / nu + 1 / o); s <- sqrt(T)
  put(setNames(c(T, f, s, x$estimate - qt(.975, f) * s, x$estimate + qt(.975, f) * s), paste(x$variable, c("total variance", "df", "se", "low", "high")))) }
d <- data_of("multtest_pvalues")
for (k in list(c("holm", "Holm"), c("hochberg", "Hochberg"), c("BH", "false discovery"))) put(setNames(p.adjust(d$p, k[1]), paste("test", d$test, k[2])))
d <- data_of("multtest_trend"); g <- 0:2; n <- as.numeric(table(d$dose))
# MULTTEST takes the variance with n - 1, prop.trend.test takes n: a factor (n - 1) / n.
for (k in 1:10) {
  x <- suppressWarnings(prop.trend.test(as.numeric(tapply(d[[paste0("effect", k)]], d$dose, sum)), n, g))$statistic
  put(setNames(pchisq(x * (sum(n) - 1) / sum(n), 1, lower.tail = FALSE), paste("effect", k, "p")))
}
