# Expected values for tabular_summary.stat.multiple.
#
#   Rscript validation/derive/multiple.R <library with multcomp>
#
# Rows with source "SAS" are read by eye from printed output. Rows with source "R"
# are calculated below. This script never imports tabular_summary.

args <- commandArgs(trailingOnly = TRUE)
if (length(args)) .libPaths(c(args[1], .libPaths()))
here <- normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE)))
root <- dirname(dirname(here))
out <- file.path(root, "expected", "multiple.csv")
example <- function(name, file) {
  read.csv(
    file.path(root, "sas", "examples", name, file),
    colClasses = if (file == "expected.csv") "character" else NA
  )
}

rows <- list()
add <- function(test, element, value, tolerance, source, citation) {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element, value = format(value, digits = 17),
    tolerance = format(tolerance, digits = 8), source = source, citation = citation
  )
}
r <- function(test, values, tolerance, citation) {
  for (e in names(values)) {
    v <- as.numeric(unname(values[[e]]))
    add(test, e, v, max(tolerance * abs(v), 1e-12), "R", citation)
  }
}
sas <- function(test, values, citation) {
  for (e in names(values)) {
    v <- values[[e]]
    digits <- nchar(sub("^[^.]*\\.?", "", v))
    add(test, e, as.numeric(v), 0.5 * 10^-digits * 1.0001, "SAS", citation)
  }
}

# ---- Data -------------------------------------------------------------------

raw <- example("multtest_pvalues", "data.csv")$p
few <- c(0.01, 0.02, 0.03, 0.5, 0.02, 0.0004, 0.049, 1)
clover <- list(
  `3DOK1` = c(19.4, 32.6, 27.0, 32.1, 33.0), `3DOK5` = c(17.7, 24.8, 27.9, 25.2, 24.3),
  `3DOK4` = c(17.0, 19.4, 9.1, 11.9, 15.8), `3DOK7` = c(20.7, 21.0, 20.5, 18.8, 18.6),
  `3DOK13` = c(14.3, 14.4, 11.8, 11.6, 14.2), COMPOS = c(17.3, 19.4, 19.1, 16.9, 20.8)
)
blood <- list(
  A = c(9.76, 8.80, 7.68, 9.36), B = c(12.80, 9.68, 12.16, 9.20, 10.55),
  Control = c(7.40, 8.50, 7.20, 8.24, 9.84, 8.32)
)
calves <- example("npar1way_gossypol", "data.csv")
calves <- split(calves$gain, factor(calves$dose, unique(calves$dose)))

# ---- Printed by SAS ---------------------------------------------------------

printed <- example("multtest_pvalues", "expected.csv")
method <- c(Holm = "holm", Hochberg = "hochberg", `false discovery` = "fdr")
for (i in seq_len(nrow(printed))) {
  part <- regmatches(printed$element[i], regexec("^test (\\d+) (.*)$", printed$element[i]))[[1]]
  sas(paste("adjust 24", method[[part[3]]]), setNames(list(printed$value[i]), part[2]),
    paste("SAS/STAT 15.1 User's Guide, MULTTEST,", printed$place[i]))
}
probmc <- "SAS 9.3 Functions and CALL Routines, PROBMC,"
sas("largest t of 5", list(tail = "0.835976894684"),
  paste(probmc, "Example 1: 1 - 0.164023105316"))
# SAS prints the limits for a mean difference and an SD that are rounded, 0.65 and
# 1.175. The factor is taken back from the width. The page gives the precision of such
# a critical value as "O(10^-5)". See validation/FINDINGS.md.
half <- (2.5564081095 + 1.256408109) / 2 / (1.175 * sqrt(1 / 4 + 1 / 6))
add("largest t blood", "critical", half, 5e-5, "SAS",
  paste(probmc, "Example 5: from the limits -1.256408109 and 2.5564081095"))
half <- (4.4183693283 - 0.8416306717) / 2 / (1.175 * sqrt(1 / 5 + 1 / 6))
add("largest t blood", "critical", half, 5e-5, "SAS",
  paste(probmc, "Example 5: from the limits 0.8416306717 and 4.4183693283"))
guide <- "SAS/STAT 15.1 User's Guide, ANOVA, Figure 26.4"
sas("range of 6, df 24", list(critical = "4.37265"), guide)
sas("tukey clover", list(half_width = "6.7142"), guide)

# ---- Adjusted p-values ------------------------------------------------------

for (m in c("bonferroni", "holm", "hochberg", "hommel", "fdr", "BY")) {
  for (d in c("24", "8")) {
    p <- if (d == "24") raw else few
    fixed <- p.adjust(p, m)
    r(paste("adjust", d, tolower(m)), setNames(as.list(fixed), seq_along(p)), 1e-12,
      paste("stats::p.adjust", m))
  }
}
r("adjust 24 sidak", setNames(as.list(1 - (1 - raw)^24), 1:24), 1e-10, "1 - (1 - p)^m")
r("adjust 8 sidak", setNames(as.list(1 - (1 - few)^8), 1:8), 1e-10, "1 - (1 - p)^m")

# ---- Tukey ------------------------------------------------------------------

frame <- function(groups) {
  data.frame(
    y = unlist(groups, use.names = FALSE),
    g = factor(rep(names(groups), lengths(groups)), names(groups))
  )
}
# ptukey is good to about 1e-5 and qtukey to 1e-4. So the range is calculated here with
# two integrals, the adaptive rule of stats::integrate, and ptukey is the second check.
worst <- 0
range_tail <- function(q, k, df) {
  known <- function(s) {
    integrate(function(z) k * dnorm(z) * (1 - (1 - pnorm(z - q * s) / pnorm(z))^(k - 1)) *
      pnorm(z)^(k - 1), -9, 9, rel.tol = 1e-11, subdivisions = 2000)$value
  }
  p <- if (is.infinite(df)) {
    known(1)
  } else {
    integrate(function(s) {
      vapply(s, known, 0) * 2 * df * s * dchisq(df * s^2, df)
    }, 0, sqrt(qchisq(1e-14, df, lower.tail = FALSE) / df), rel.tol = 1e-10,
    subdivisions = 2000)$value
  }
  worst <<- max(worst, abs(p - ptukey(q, k, df, lower.tail = FALSE)))
  stopifnot(abs(p - ptukey(q, k, df, lower.tail = FALSE)) < 1e-5)
  p
}
range_critical <- function(level, k, df) {
  uniroot(function(q) range_tail(q, k, df) - (1 - level),
    qtukey(level, k, df) + c(-0.01, 0.01), tol = 1e-11)$root
}
for (k in c(2, 3, 6, 20)) {
  for (df in c(3, 24, 300, Inf)) {
    r(sprintf("range of %d, df %s", k, df),
      list(tail = range_tail(3.3, k, df), critical = range_critical(0.95, k, df)),
      1e-8, "two stats::integrate, stats::ptukey to 1e-5")
  }
}
tukey <- function(name, groups) {
  d <- frame(groups)
  fit <- aov(y ~ g, d)
  hsd <- TukeyHSD(fit)$g
  df <- fit$df.residual
  s2 <- sum(fit$residuals^2) / df
  k <- length(groups)
  at <- 0
  for (i in 1:(k - 1)) {
    for (j in (i + 1):k) {
      at <- at + 1
      diff <- -hsd[at, "diff"]
      se <- sqrt(s2 * (1 / length(groups[[i]]) + 1 / length(groups[[j]])))
      pair <- paste(names(groups)[i], names(groups)[j])
      stopifnot(rownames(hsd)[at] == paste0(names(groups)[j], "-", names(groups)[i]))
      values <- list(diff, se, diff / se)
      names(values) <- paste(pair, c("estimate", "std_error", "statistic"))
      r(name, values, 1e-9, "stats::TukeyHSD")
      p <- range_tail(abs(diff / se) * sqrt(2), k, df)
      stopifnot(abs(p - hsd[at, "p adj"]) < 1e-5)
      add(name, paste(pair, "p_value"), p, 1e-7 * p + 1e-13, "R",
        "two stats::integrate, stats::TukeyHSD to 1e-5")
      for (level in c(0.95, 0.90)) {
        w <- range_critical(level, k, df) / sqrt(2) * se
        values <- list(diff - w, diff + w)
        names(values) <- paste(pair, c("low", "high"), level * 100)
        r(name, values, 1e-7, "difference and two stats::integrate, solved")
        # The same from TukeyHSD, which is good to 1e-4 only.
        rough <- TukeyHSD(fit, conf.level = level)$g[at, ]
        stopifnot(abs(rough[["upr"]] - (w - diff)) < 1e-3)
      }
    }
  }
}
tukey("tukey clover", clover)
tukey("tukey calves", calves)
tukey("tukey blood", blood)

# ---- Dunnett ----------------------------------------------------------------

# Two integrals with the adaptive rule of stats::integrate: over the mean of the
# control, and over the SD.
below <- function(t, df, share) {
  rest <- sqrt(1 - share^2)
  known <- function(s) {
    integrate(function(z) {
      p <- dnorm(z)
      for (i in seq_along(share)) {
        p <- p * (pnorm((share[i] * z + t * s) / rest[i]) -
          pnorm((share[i] * z - t * s) / rest[i]))
      }
      p
    }, -9, 9, rel.tol = 1e-11, subdivisions = 2000)$value
  }
  if (is.infinite(df)) return(known(1))
  integrate(function(s) {
    vapply(s, known, 0) * 2 * df * s * dchisq(df * s^2, df)
  }, 0, sqrt(qchisq(1e-14, df, lower.tail = FALSE) / df), rel.tol = 1e-10,
  subdivisions = 2000)$value
}
critical <- function(level, df, share) {
  uniroot(function(t) below(t, df, share) - level, c(1, 12), tol = 1e-11)$root
}
shares <- list(
  `even 3` = rep(sqrt(0.5), 3), `uneven 4` = c(0.95, 0.3, 0.6, 0.8), `one 1` = 0.7
)
for (n in names(shares)) {
  for (df in c(3, 24, 300, Inf)) {
    r(sprintf("largest t %s, df %s", n, df),
      list(tail = 1 - below(2.2, df, shares[[n]]), critical = critical(0.95, df, shares[[n]])),
      1e-7, "two stats::integrate")
  }
}
stopifnot(abs(critical(0.95, 24, 0.7) - qt(0.975, 24)) < 1e-8)

set.seed(1)
dunnett <- function(name, groups, control) {
  d <- frame(groups)
  d$g <- relevel(d$g, control)
  fit <- aov(y ~ g, d)
  df <- fit$df.residual
  s2 <- sum(fit$residuals^2) / df
  others <- setdiff(names(groups), control)
  n0 <- length(groups[[control]])
  n <- lengths(groups[others])
  share <- sqrt(n / (n + n0))
  many <- summary(
    multcomp::glht(fit, linfct = multcomp::mcp(g = "Dunnett")),
    test = multcomp::adjusted("single-step", abseps = 1e-6, maxpts = 1e6)
  )$test
  factors <- list(`95` = critical(0.95, df, share), `90` = critical(0.90, df, share))
  for (i in seq_along(others)) {
    diff <- mean(groups[[others[i]]]) - mean(groups[[control]])
    se <- sqrt(s2 * (1 / n[i] + 1 / n0))
    p <- 1 - below(abs(diff / se), df, share)
    # multcomp takes random points, so it is a second check with a wide limit.
    stopifnot(
      abs(many$coefficients[i] - diff) < 1e-10, abs(many$tstat[i] - diff / se) < 1e-9,
      abs(many$pvalues[i] - p) < 2e-5
    )
    values <- list(diff, se, diff / se)
    names(values) <- paste(others[i], c("estimate", "std_error", "statistic"))
    r(name, values, 1e-9, "multcomp::glht mcp Dunnett")
    add(name, paste(others[i], "p_value"), p, max(1e-7 * p, 1e-9), "R",
      "two stats::integrate, multcomp::glht to 2e-5")
    for (level in names(factors)) {
      values <- list(diff - factors[[level]] * se, diff + factors[[level]] * se)
      names(values) <- paste(others[i], c("low", "high"), level)
      r(name, values, 1e-7, "two stats::integrate")
    }
  }
}
dunnett("dunnett blood", blood, "Control")
dunnett("dunnett clover", clover, "COMPOS")
dunnett("dunnett calves", calves, "0")

rows <- do.call(rbind, rows)
rows$value <- trimws(rows$value)
write.csv(rows, out, row.names = FALSE, quote = c(1, 2, 6))
cat(nrow(rows), "rows\n")
cat("largest difference to ptukey:", worst, "\n")
