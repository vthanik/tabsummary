# Expected values for the figures of points and distributions: scatter, and more below.
#
#   Rscript validation/derive/plot_points.R
#
# Only base R and stats. This script never imports tabular_summary.

here <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)))
root <- dirname(dirname(here))
people <- read.csv(file.path(root, "data", "plot_people.csv"))
labs <- read.csv(file.path(root, "data", "plot_labs.csv"))

rows <- list()
r <- function(test, values, citation, tolerance = 1e-9) {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = names(values),
    value = format(as.numeric(values), digits = 17, trim = TRUE),
    tolerance = format(pmax(tolerance * abs(as.numeric(values)), 1e-10), digits = 3),
    source = "R", citation = citation
  )
}
at <- function(name, values) setNames(values, paste0(name, seq_along(values)))

# ---- Scatter: ALT in week 2 against the start, with a line for each group
w <- labs[labs$week == 2 & grepl("^Alanine", labs$test) & !is.na(labs$change), ]
w$start <- w$value - w$change
for (g in c("Placebo", "Low dose", "High dose")) {
  one <- w[w$group == g, ]
  places <- seq(min(one$start), max(one$start), length.out = 101)[c(1, 40, 101)]
  for (log in c(FALSE, TRUE)) {
    d <- if (log) log10(one[c("value", "start")]) else one[c("value", "start")]
    x <- if (log) seq(min(d$start), max(d$start), length.out = 101)[c(1, 40, 101)] else places
    band <- predict(lm(value ~ start, d), data.frame(start = x), interval = "confidence")
    if (log) band <- 10^band
    name <- paste("scatter", if (log) "log" else "straight", g)
    r(name, c(at("line", band[, 1]), at("low", band[, 2]), at("high", band[, 3])),
      "stats::predict.lm(interval = 'confidence')")
    r(name, c(slope = unname(coef(lm(value ~ start, d))[2])), "stats::lm")
  }
  fit <- loess(value ~ start, one, control = loess.control(surface = "direct"))
  r(paste("scatter smooth", g), at("line", predict(fit, places)),
    "stats::loess(surface = 'direct')", 1e-7)
  for (method in c("pearson", "spearman", "kendall")) {
    r(paste("scatter r", g), setNames(cor(one$start, one$value, method = method), method),
      "stats::cor")
  }
}

# ---- Bland and Altman (1999): two measurements of ALT, mean difference and limits
agree <- function(name, d) {
  n <- length(d)
  half <- qt(0.975, n - 1) * sd(d) * sqrt(c(1, 1 + qnorm(0.975)^2 * n / (2 * (n - 1))) / n)
  middle <- mean(d) + qnorm(0.975) * sd(d) * c(-1, 0, 1)
  names(middle) <- c("lower", "bias", "upper")
  r(name, middle, "Bland and Altman 1999, Stat Methods Med Res 8:135")
  half <- half[c(2, 1, 2)]
  r(name, setNames(middle - half, paste(names(middle), "low")), "the same")
  r(name, setNames(middle + half, paste(names(middle), "high")), "the same")
}
agree("agree", w$value - w$start)
agree("agree percent", 200 * (w$value - w$start) / (w$value + w$start))
for (g in c("Placebo", "Low dose", "High dose")) {
  agree(paste("agree", g), with(w[w$group == g, ], value - start))
}

# ---- QQ plot: Blom's places as in PROC UNIVARIATE, line from mean and SD
for (g in c("Placebo", "Low dose", "High dose")) {
  y <- sort(w$change[w$group == g])
  n <- length(y)
  name <- paste("qq", g)
  i <- c(1, 20, n)
  x <- qnorm(ppoints(n, 3 / 8))
  r(name, c(at("expected", x[i]), at("value", y[i]), at("line", (mean(y) + sd(y) * x)[i])),
    "stats::ppoints(a = 3/8)")
  r(name, at("low", (mean(y) + sd(y) * qnorm(qbeta(0.025, 1:n, n:1)))[i]), "stats::qbeta")
}

# ---- ROC curve: area as the share of pairs in the right order, error of DeLong 1988
delong <- function(yes, ...) {
  scores <- cbind(...)
  a <- scores[yes, , drop = FALSE]
  b <- scores[!yes, , drop = FALSE]
  places <- lapply(seq_len(ncol(scores)), function(k) {
    outer(a[, k], b[, k], function(u, v) (u > v) + 0.5 * (u == v))
  })
  area <- vapply(places, mean, 0)
  v10 <- vapply(places, rowMeans, numeric(nrow(a)))
  v01 <- vapply(places, colMeans, numeric(nrow(b)))
  list(area = area, s = cov(v10) / nrow(a) + cov(v01) / nrow(b))
}
sex <- people$sex[match(w$id, people$id)] == "M"
d <- delong(sex, w$start, w$value)
for (k in 1:2) {
  half <- qnorm(0.975) * sqrt(d$s[k, k])
  r(paste("roc", c("start", "value")[k]),
    c(area = d$area[k], low = d$area[k] - half, high = d$area[k] + half),
    "DeLong, DeLong and Clarke-Pearson 1988, Biometrics 44:837")
}
apart <- d$area[1] - d$area[2]
se <- sqrt(d$s[1, 1] + d$s[2, 2] - 2 * d$s[1, 2])
r("roc difference", c(estimate = apart, low = apart - qnorm(0.975) * se,
  high = apart + qnorm(0.975) * se, p = 2 * pnorm(-abs(apart / se))), "the same")

# ---- dose response: t intervals, Wilson intervals, and the curve of nls()
curve <- read.csv(file.path(root, "data", "models_curve.csv"))
for (d in sort(unique(curve$dose))) {
  y <- curve$resp[curve$dose == d]
  t <- t.test(y)
  p <- prop.test(sum(y > 5), length(y), correct = FALSE)
  r(paste("dose_response mean", d), c(n = length(y), value = mean(y),
    low = t$conf.int[1], high = t$conf.int[2]), "stats::t.test")
  r(paste("dose_response percent", d), 100 * c(value = mean(y > 5),
    low = p$conf.int[1], high = p$conf.int[2]), "stats::prop.test(correct = FALSE)")
}
fit <- nls(resp ~ e0 + emax * dose / (ed50 + dose), curve,
  start = c(e0 = 0, emax = 10, ed50 = 30), control = nls.control(tol = 1e-7))
b <- coef(fit)
tq <- qt(0.975, df.residual(fit))
se <- sqrt(diag(vcov(fit)))[["ed50"]]
r("dose_response ed50", c(value = b[["ed50"]], low = b[["ed50"]] - tq * se,
  high = b[["ed50"]] + tq * se), "stats::nls, Wald interval")
for (d in c(0, 30, 100, 200)) {
  g <- c(1, d / (b[["ed50"]] + d), -b[["emax"]] * d / (b[["ed50"]] + d)^2)
  half <- tq * sqrt(drop(g %*% vcov(fit) %*% g))
  at <- b[["e0"]] + b[["emax"]] * d / (b[["ed50"]] + d)
  r(paste("dose_response curve", d), c(value = at, low = at - half, high = at + half),
    "stats::nls, delta method")
}

out <- do.call(rbind, rows)
write.csv(out, file.path(root, "expected", "plot_points.csv"), row.names = FALSE,
  quote = TRUE)
cat(nrow(out), "values\n")
