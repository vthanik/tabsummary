# Expected values for tabular_summary.stat.relation.
#
#   Rscript validation/derive/relation.R
#
# Only base R. This script never imports tabular_summary.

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

# ---- The cumulative distribution
age <- people$age[people$group == "Placebo"]
f <- ecdf(age)
r("cumulative", at("value", knots(f)), "stats::ecdf, knots")
r("cumulative", at("share", f(knots(f))), "stats::ecdf")

# ---- The normal QQ plot: Blom's places, limits from the beta distribution of a rank
qq <- function(name, x, level) {
  n <- length(x)
  p <- (1 - level) / 2
  r(name, at("expected", qnorm(ppoints(n, 3 / 8))),
    "stats::ppoints(a = 3/8)")
  low <- qnorm(qbeta(p, 1:n, n:1), mean(x), sd(x))
  high <- qnorm(qbeta(1 - p, 1:n, n:1), mean(x), sd(x))
  r(name, c(at("low", low), at("high", high)), "stats::qbeta")
}
qq("qq 0.95", age, 0.95)
qq("qq 0.90", head(age, 9), 0.90)

# ---- The smooth line
w <- labs[labs$week == 2 & labs$test == labs$test[1] & !is.na(labs$change), ]
start <- w$value - w$change
places <- c(8, 12.5, 17, 25, 40)
for (degree in 1:2) for (span in c(0.5, 0.75)) {
  fit <- loess(w$value ~ start, span = span, degree = degree,
    control = loess.control(surface = "direct"))
  r(sprintf("smooth %d %g", degree, span),
    at("y", predict(fit, places)), "stats::loess(surface = 'direct')", 1e-7)
}

write.csv(do.call(rbind, rows), file.path(root, "expected", "relation.csv"), row.names = FALSE, quote = c(1, 2, 6))
