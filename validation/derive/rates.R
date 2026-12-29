# Expected values for tests/stat/test_rates.py.
# Run from the root of the repository: Rscript validation/derive/rates.R
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
rows <- list()
add <- function(test, element, value, tolerance = 1e-8, source = "R stats",
                citation = "R script validation/derive/rates.R") {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value))),
    tolerance = pmax(tolerance, 0), source = source, citation = citation
  )
}
ends <- c("low", "high")
near <- function(v, k = 1e-9) ifelse(is.finite(v), pmax(abs(v), 1e-3) * k, k)

# ---- One rate ----
for (level in c(0.95, 0.9)) for (d in c(0, 1, 5, 28, 1200)) {
  years <- 310
  z <- qnorm((1 + level) / 2)
  key <- paste(d, level)
  v <- 100 * poisson.test(d, years, conf.level = level)$conf.int
  add("rate exact", paste(key, ends), v, near(v))
  # Breslow and Day (1987), Statistical Methods in Cancer Research, volume II.
  v <- c(d * (1 - 1 / (9 * d) - z / 3 / sqrt(d))^3,
         (d + 1) * (1 - 1 / (9 * (d + 1)) + z / 3 / sqrt(d + 1))^3)
  # Below 0 the cube has no meaning as a limit: 0.
  v <- if (d == 0) c(0, v[2]) else pmax(v, 0)
  add("rate byar", paste(key, ends), 100 * v / years, near(v), "Formula in base R")
  if (d > 0) {
    # Intercept of a Poisson model.
    f <- glm(d ~ 1 + offset(log(years)), family = poisson, epsilon = 1e-14)
    v <- 100 * exp(coef(f) + c(-1, 1) * z * sqrt(vcov(f)[1]))
    add("rate log", paste(key, ends), v, near(v, 1e-8))
  }
}
for (rate in c(5, 9, 15)) {
  p <- function(...) poisson.test(28, 310, r = rate / 100, ...)$p.value
  add("one group", paste(rate, "exact by likelihood"), p())
  add("one group", paste(rate, c("greater", "less")),
      c(p(alternative = "greater"), p(alternative = "less")))
  for (mid in c(TRUE, FALSE)) {
    v <- exactci::poisson.exact(28, 310, rate / 100, midp = mid, tsmethod = "central")
    add("one group", paste(rate, if (mid) "mid-p" else "exact"), v$p.value,
        1e-8, "R exactci")
  }
}

add("one group", "10400 of 10000", poisson.test(10400, 1000, r = 10)$p.value, 1e-9)

# ---- Two rates ----
cases <- list(a = list(c(28, 12), c(310, 295)), b = list(c(3, 11), c(40.5, 80)),
              c = list(c(0, 6), c(50, 45)), d = list(c(7, 0), c(50, 45)),
              e = list(c(450, 380), c(1000, 1100)))
for (k in names(cases)) for (level in c(0.95, 0.9)) {
  x <- cases[[k]][[1]]
  t <- cases[[k]][[2]]
  key <- paste(k, level)
  r <- poisson.test(x, t, conf.level = level)
  add("ratio exact", paste(key, c(ends, "likelihood p")), c(r$conf.int, r$p.value),
      near(c(r$conf.int, 1)))
  for (mid in c(TRUE, FALSE)) {
    m <- exactci::poisson.exact(x, t, midp = mid, tsmethod = "central",
                                conf.level = level)
    # uniroot in exactci stops at about 1e-4 of the limit of the share.
    if (mid) {
      n <- sum(x)
      a <- (1 - level) / 2
      f <- function(p, above) {
        pbinom(x[1], n, p, lower.tail = !above) +
          c(1, -1)[2 - above] * dbinom(x[1], n, p) / 2 - a
      }
      s <- c(if (x[1]) uniroot(f, c(1e-12, 1 - 1e-12), above = TRUE, tol = 1e-15)$root
             else 0,
             if (x[2]) uniroot(f, c(1e-12, 1 - 1e-12), above = FALSE, tol = 1e-15)$root
             else 1)
      v <- s / (1 - s) * t[2] / t[1]
      stopifnot(all.equal(v[is.finite(v)], m$conf.int[is.finite(v)], tolerance = 2e-3))
      add("ratio mid-p", paste(key, ends), v, near(v, 1e-8), "Formula in base R")
    }
    add(if (mid) "ratio mid-p" else "ratio exact", paste(key, "p"), m$p.value,
        1e-8, "R exactci")
  }
  if (all(x > 0)) {
    f <- glm(x ~ c(1, 0) + offset(log(t)), family = poisson, epsilon = 1e-14)
    s <- summary(f)$coefficients[2, ]
    v <- exp(s[1] + c(0, -1, 1) * qnorm((1 + level) / 2) * s[2])
    add("ratio log", paste(key, c("est", ends, "p")), c(v, s[4]), near(c(v, s[4]), 1e-7))
  }
  s <- ratesci::scoreci(x[1], t[1], x[2], t[2], distrib = "poi", contrast = "RD",
                        skew = FALSE, level = level, precis = 10)
  add("difference", paste(key, c(ends, "p")),
      c(100 * s$estimates[1, c("lower", "upper")], s$pval[1, "pval2sided"]),
      c(1e-6, 1e-6, 1e-8), "R ratesci")
}

# ---- Strata ----
strata <- data.frame(d1 = c(8, 20, 0, 5), d2 = c(3, 9, 2, 5),
                     t1 = c(90, 220, 14, 33.5), t2 = c(85, 210, 21, 60))
write.csv(strata, "validation/data/rate_strata.csv", row.names = FALSE, quote = FALSE)
for (level in c(0.95, 0.9)) {
  f <- metafor::rma.mh(measure = "IRR", x1i = d1, x2i = d2, t1i = t1, t2i = t2,
                       data = strata, level = 100 * level)
  add("strata", paste(level, c("est", ends, "se", "z", "p")),
      c(exp(c(f$beta, f$ci.lb, f$ci.ub)), f$se, f$zval, f$pval), 1e-9, "R metafor")
}

# ---- Printed by SAS ----
ST <- "SAS/STAT 15.1 User's Guide, The STDRATE Procedure"
florida <- data.frame(
  age = c("00-04", "05-14", "15-24", "25-34", "35-44", "45-54", "55-64", "65-74",
          "75-84", "85+"),
  events = c(0, 0, 4, 14, 43, 72, 70, 126, 136, 73),
  years = c(953785, 1997935, 1885014, 1957573, 2356649, 2088000, 1548371, 1447432,
            1087524, 335944)
)
write.csv(florida, "validation/data/florida_skin_cancer.csv", row.names = FALSE,
          quote = FALSE)
printed <- cbind(
  est = c(0, 0, 0.2122, 0.7152, 1.8246, 3.4483, 4.5209, 8.7051, 12.5055, 21.7298),
  se = c(0, 0, 0.10610, 0.19114, 0.27825, 0.40638, 0.54035, 0.77551, 1.07234, 2.54328),
  low = c(0, 0, 0.0042, 0.3405, 1.2793, 2.6518, 3.4618, 7.1851, 10.4037, 16.7451),
  high = c(0, 0, 0.4202, 1.0898, 2.3700, 4.2448, 5.5799, 10.2250, 14.6072, 26.7146)
)
for (k in colnames(printed)) {
  v <- printed[, k]
  # SAS prints the limits 0 to 0 where there is no event. We say: no interval.
  if (k %in% ends) v[1:2] <- NA
  add("sas rate", paste(florida$age, k), v, if (k == "se") 5.1e-6 else 5.1e-5,
      "SAS, printed", paste(ST, "Figure 113.2"))
}
states <- data.frame(
  group = c("F 00-14", "F 15-34", "F 35-54", "F 55-74", "F 75+",
            "M 00-14", "M 15-34", "M 35-54", "M 55-74", "M 75+"),
  d1 = c(78, 181, 395, 555, 479, 37, 68, 206, 369, 556),
  t1 = c(77203, 85412, 100386, 32118, 7701, 81205, 93662, 108615, 35139, 5491),
  d2 = c(906, 1234, 5630, 18309, 53489, 1189, 2962, 10279, 26354, 42443),
  t2 = c(1445831, 1870430, 2246737, 1612270, 868838, 1505889, 1972157, 2197912,
         1383533, 554632)
)
write.csv(states, "validation/data/two_states.csv", row.names = FALSE, quote = FALSE)
printed <- cbind(
  est = c(1.61231, 3.21208, 1.57025, 1.52166, 1.01033, 0.57707, 0.48339, 0.40554,
          0.55129, 1.32319),
  low = c(1.27940, 2.74812, 1.41795, 1.39844, 0.92341, 0.41604, 0.38010, 0.35330,
          0.49746, 1.21699),
  high = c(2.03185, 3.75437, 1.73889, 1.65574, 1.10542, 0.80044, 0.61476, 0.46552,
           0.61094, 1.43866)
)
for (k in colnames(printed)) {
  add("sas ratio", paste(states$group, k), printed[, k], 5.1e-6, "SAS, printed",
      paste(ST, "Output 113.1.3"))
}
write.csv(do.call(rbind, rows), "validation/expected/rates.csv", row.names = FALSE)
