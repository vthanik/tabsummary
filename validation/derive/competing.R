# Expected values for tests/stat/test_competing.py.
# Run from the root of the repository: Rscript validation/derive/competing.R
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
library(survival)
library(cmprsk)

rows <- list()
add <- function(test, element, value, tolerance = 1e-9, source = "R cmprsk",
                citation = "R script validation/derive/competing.R") {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value))),
    tolerance = tolerance, source = source, citation = citation
  )
}
sas <- function(test, element, value, tolerance, citation) {
  add(test, element, value, tolerance, "SAS, printed", citation)
}

# 137 bone marrow transplants, Klein and Moeschberger (1997). The same numbers as
# the data set Bmt that the SAS manuals print: checked row by row.
data(bmt, package = "KMsurv")
b <- data.frame(
  disease = bmt$group, days = bmt$t2,
  status = ifelse(bmt$d2 == 1, 1, ifelse(bmt$d1 == 1, 2, 0)), male = bmt$z3
)
write.csv(b, "validation/data/bmt.csv", row.names = FALSE, quote = FALSE)
# The same with heavy ties: quarters.
b$quarter <- ceiling(b$days / 91)
# A trial of monoclonal gammopathy, 1384 subjects: package survival.
m <- survival::mgus2
m <- data.frame(time = with(m, ifelse(pstat == 1, ptime, futime)),
                kind = with(m, ifelse(pstat == 1, 1, 2 * death)),
                male = as.integer(m$sex == "M"), age = m$age,
                decade = floor(m$age / 10))
write.csv(m, "validation/data/mgus.csv", row.names = FALSE, quote = FALSE)

# ---- Cumulative incidence ----
LT <- "SAS/STAT 15.1 User's Guide, The LIFETEST Procedure"
at <- c(0.5, 1, 1.5, 2, 4)
printed <- list(
  "1" = rbind(c(0.1842, 0.2380, 0.2654, 0.3243, 0.3243),
              c(0.0639, 0.0705, 0.0733, 0.0791, 0.0791),
              c(0.0798, 0.1164, 0.1360, 0.1788, 0.1788),
              c(0.3224, 0.3836, 0.4140, 0.4787, 0.4787)),
  "2" = rbind(c(0, 0.0741, 0.1296, 0.1481, 0.1667),
              c(0, 0.0360, 0.0463, 0.0489, 0.0514),
              c(NA, 0.0234, 0.0563, 0.0685, 0.0813),
              c(NA, 0.1646, 0.2344, 0.2565, 0.2783)),
  "3" = rbind(c(0.2889, 0.3556, 0.4444, 0.4667, 0.4667),
              c(0.0686, 0.0726, 0.0757, 0.0761, 0.0761),
              c(0.1642, 0.2181, 0.2940, 0.3137, 0.3137),
              c(0.4259, 0.4955, 0.5844, 0.6059, 0.6059))
)
for (g in names(printed)) for (k in 1:4) {
  sas(paste("cif sas", g), paste(c("est", "se", "low", "high")[k], at),
      printed[[g]][k, ], 5.1e-5, paste(LT, "Outputs 74.4.2 to 74.4.4"))
}
# The variance as the SAS manual writes it, term by term. cmprsk takes the two kinds
# of events at the same time as independent, SAS as shares of one risk set. Without
# such ties ("apart": other events a quarter of a day later) both are the same.
sas_se <- function(t, s, cause, at) {
  u <- sort(unique(t[s > 0 & t <= at]))
  y <- sapply(u, function(x) sum(t >= x))
  d <- sapply(u, function(x) sum(t == x & s > 0))
  dj <- sapply(u, function(x) sum(t == x & s == cause))
  before <- c(1, cumprod(1 - d / y))[seq_along(u)]
  f <- cumsum(before * dj / y)
  gap <- f[length(u)] - f
  sqrt(sum(gap^2 * d / ((y - 1) * (y - d))) +
         sum(before^2 * dj * (y - dj) / (y^2 * (y - 1))) -
         2 * sum(gap * before * dj * (y - dj) / (y * (y - d) * (y - 1))))
}
b$apart <- b$days + 0.25 * (b$status == 2)
f <- cuminc(b$apart, b$status, b$disease)
p <- timepoints(f, c(100, 400, 2000))
for (g in 1:3) for (cause in 1:2) for (when in c(100, 400, 2000)) {
  key <- paste(g, cause)
  add("cif apart", paste(key, "est", when), p$est[key, as.character(when)])
  add("cif apart", paste(key, "se", when), sqrt(p$var[key, as.character(when)]))
}
for (name in c("days", "quarter")) {
  f <- cuminc(b[[name]], b$status, b$disease)
  when <- if (name == "days") c(100, 400, 2000) else c(1, 5, 20)
  p <- timepoints(f, when)
  for (g in 1:3) for (cause in 1:2) {
    key <- paste(g, cause)
    add(paste("cif", name), paste(key, "est", when), p$est[key, ])
    own <- b[b$disease == g, ]
    add(paste("cif", name), paste(key, "se", when),
        sapply(when, function(w) sas_se(own[[name]], own$status, cause, w)),
        source = "Formula in base R")
  }
  add(paste("gray", name), paste("cause", 1:2), f$Tests[, 1])
  s <- cuminc(b[[name]], b$status, b$disease, strata = b$male)
  add(paste("gray", name), paste("strata cause", 1:2), s$Tests[, 1])
  r <- cuminc(b[[name]], b$status, b$disease, rho = 1)
  add(paste("gray", name), paste("rho cause", 1:2), r$Tests[, 1])
}
f <- cuminc(m$time, m$kind, m$male)
add("gray mgus", paste("cause", 1:2), f$Tests[, 1])
f <- cuminc(m$time, m$kind, m$decade)
add("gray mgus", paste("decade cause", 1:2), f$Tests[, 1])
# Small made-up data: the pooled incidence passes 1 at the end, or most of those at
# risk have the event on one day.
split <- function(x) as.integer(strsplit(x, "")[[1]])
small <- function(time, kind, group) {
  cuminc(time, split(kind), split(group))$Tests["1", 1]
}
add("gray small", c("to the end", "same day", "few"), c(
  small(1:20, strrep("1", 20), "11330030321002101220"),
  small(rep(c(1, 2, 4), c(10, 7, 3)), "22121122011221111122", "12313133203202102012"),
  small(c(1, 1, 1, 2, 2), "11111", "01112")
))
sas("gray sas", c("disease", "strata gender"), c(11.9229, 11.7625), 5.1e-5,
    paste(LT, "Outputs 74.4.5 and 74.4.9"))

# ---- Fine-Gray ----
PH <- "SAS/STAT 15.1 User's Guide, The PHREG Procedure, Output 89.15.3"
sas("fine-gray sas", c("coef1", "coef2", "se1", "se2"),
    c(-0.80340, 0.50849, 0.42846, 0.36618), c(3e-5, 3e-5, 5.1e-6, 5.1e-6), PH)
# SAS stops one step early (GCONV=1E-8): the third step of Newton's method is
# -0.803395, 0.508494 as SAS prints, the fourth and last -0.803372, 0.508515.
crr2 <- function(test, t, s, x, cause) {
  f <- crr(t, s, x, failcode = cause, gtol = 1e-12, maxiter = 50)
  add(test, paste0("coef", seq_along(f$coef)), f$coef, 1e-7)
  add(test, paste0("se", seq_along(f$coef)), sqrt(diag(f$var)), 1e-7)
}
x <- cbind(b$disease == 2, b$disease == 3) + 0
for (cause in 1:2) {
  crr2(paste("fine-gray days", cause), b$days, b$status, x, cause)
  crr2(paste("fine-gray quarter", cause), b$quarter, b$status, x, cause)
  crr2(paste("fine-gray mgus", cause), m$time, m$kind, cbind(m$male, m$age), cause)
}
for (level in c(0.95, 0.9)) {
  s <- summary(crr(m$time, m$kind, m$male, gtol = 1e-12), conf.int = level)
  add(paste("ratio", level), c("est", "low", "high", "p"),
      c(s$conf.int[c(1, 3, 4)], 2 * pnorm(-abs(s$coef[1] / s$coef[3]))), 1e-7)
}

write.csv(do.call(rbind, rows), "validation/expected/competing.csv", row.names = FALSE)
