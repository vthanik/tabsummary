# Expected values for tests/stat/test_cox.py and test_survival.py, from R.
# Run from the root of the repository: Rscript validation/derive/survival.R
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
library(survival)

rows <- list()
add <- function(test, element, value, tolerance = 1e-7, source = "R survival",
                citation = "R script validation/derive/survival.R") {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value))),
    tolerance = tolerance, source = source, citation = citation
  )
}
save_data <- function(d, name) {
  write.csv(d, file.path("validation/data", paste0(name, ".csv")),
            row.names = FALSE, na = "", quote = FALSE)
}

# ---- Public data that ships with the package survival ----
lung <- survival::lung
lung <- lung[complete.cases(lung[c("time", "status", "sex", "age", "ph.ecog")]), ]
lung <- data.frame(time = lung$time, event = lung$status - 1, sex = lung$sex,
                   age = lung$age, ecog = lung$ph.ecog)
vet <- survival::veteran
vet <- data.frame(time = vet$time, event = vet$status, trt = vet$trt,
                  cell = as.integer(vet$celltype), karno = vet$karno,
                  age = vet$age)
heart <- survival::heart
heart <- data.frame(start = heart$start, stop = heart$stop, event = heart$event,
                    age = heart$age, surgery = heart$surgery,
                    transplant = as.integer(heart$transplant) - 1, id = heart$id)
bladder <- survival::bladder2
bladder <- data.frame(id = bladder$id, start = bladder$start, stop = bladder$stop,
                      event = bladder$event, rx = bladder$rx,
                      number = bladder$number, size = bladder$size)
save_data(lung, "lung")
save_data(vet, "veteran")
save_data(heart, "heart")
save_data(bladder, "bladder")

# Data printed in SAS documents, typed off by machine:
# exposed.csv      SAS/STAT 15.1 LIFETEST, Getting Started, data set Exposed
# rats.csv         SAS/STAT 15.1 PHREG, Getting Started, data set Rats
# birthweight.csv  SAS/STAT 15.1 PHREG, Example 89.5, data set LBW
# methadone.csv    SAS Usage Note 50516 (Caplehorn and Bell 1991)

# ---- Cox models ----
sharp <- coxph.control(eps = 1e-12, toler.chol = 1e-13, iter.max = 50)
cox <- function(test, f, tolerance = 1e-7) {
  k <- length(coef(f))
  for (i in 1:k) {
    add(test, paste0("coef", i), coef(f)[i], tolerance)
    for (j in 1:i) {
      v <- if (is.null(f$naive.var)) f$var else f$naive.var
      add(test, paste0("cov", i, j), v[i, j], tolerance)
      if (!is.null(f$naive.var)) {
        add(test, paste0("robust", i, j), f$var[i, j], tolerance)
      }
    }
  }
  add(test, "loglik0", f$loglik[1], 1e-6)
  add(test, "loglik", f$loglik[2], 1e-6)
  add(test, "score", f$score, 1e-6)
}
vet$month <- ceiling(vet$time / 30)
for (ties in c("efron", "breslow", "exact")) {
  cox(paste("cox veteran", ties),
      coxph(Surv(time, event) ~ trt + karno + age, vet, ties = ties, control = sharp))
  cox(paste("cox heavy ties", ties),
      coxph(Surv(month, event) ~ trt + karno, vet, ties = ties, control = sharp))
  cox(paste("cox strata", ties),
      coxph(Surv(month, event) ~ trt + karno + strata(cell), vet, ties = ties,
            control = sharp))
  cox(paste("cox intervals", ties),
      coxph(Surv(start, stop, event) ~ transplant + age + surgery, heart,
            ties = ties, control = sharp))
}
for (ties in c("efron", "breslow")) {
  cox(paste("cox cluster", ties),
      coxph(Surv(start, stop, event) ~ transplant + age, heart, ties = ties,
            cluster = id, control = sharp))
  vet$w <- 1 + (vet$age %% 3) / 2
  vet$shift <- vet$age / 100
  cox(paste("cox weights", ties),
      coxph(Surv(month, event) ~ trt + karno + offset(shift) + strata(cell), vet,
            ties = ties, weights = w, cluster = age, control = sharp))
}
# Two rare levels run to infinity together. Their difference does not, and it is
# uncertain, which makes the other errors wider.
rare <- data.frame(
  time = c(
    19, 1, 17, 33, 1, 34, 3, 1, 7, 22, 19, 6, 31, 2, 9, 5, 11, 12, 1, 33, 7, 19, 29,
    19, 41
  ),
  event = c(
    0, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 1, 0
  ),
  x = c(
    0.56, 0.67, -0.46, -0.59, 1.64, -0.07, -0.8, -1.27, 0.81, -1.19, -0.21, -1.98,
    -0.97, 1.02, 1.38, -1.4, -1.55, -2.42, -1.34, 0.08, -0.53, 1.59, 1.03, -0.66,
    1.04
  )
)
row <- seq_len(nrow(rare)) - 1
rare$a <- as.integer(row %in% c(4, 18))
rare$b <- as.integer(row %in% c(7, 13))
rare$c <- as.integer(row %in% c(12, 19))
f <- suppressWarnings(coxph(Surv(time, event) ~ a + b + c + x, rare, control = sharp))
add("cox two lost", c("coef c", "coef x"), coef(f)[3:4], 1e-5)
add("cox two lost", c("se c", "se x"), sqrt(diag(f$var))[3:4], 1e-5)

f <- coxph(Surv(time, event) ~ trt + karno + age, vet, control = sharp)
rest <- coxph(Surv(time, event) ~ karno + age, vet, control = sharp)
add("cox part", "wald", coef(f)[1]^2 / f$var[1, 1], 1e-6)
add("cox part", "likelihood ratio", 2 * (f$loglik[2] - rest$loglik[2]), 1e-6)
# The score test of trt, with the others at their estimate: one step from there.
at <- coxph(Surv(time, event) ~ trt + karno + age, vet, init = c(0, coef(rest)),
            control = coxph.control(iter.max = 0))
add("cox part", "score", at$score, 1e-6)
sasCOX <- "SAS/STAT 15.1 User's Guide, The PHREG Procedure"
sas <- function(test, element, value, tolerance, citation) {
  add(test, element, value, tolerance, "SAS, printed", citation)
}
# The Wald chi-squares are those of the last but one step of the fit in SAS, which
# stops early (GCONV=1E-8). R after 2 steps gives 2.925383 for the rats, after the
# last one 2.925325. Hence 1.5e-4 for them. See validation/FINDINGS.md.
sas("birthweight", c(paste0("coef", 1:4), paste0("se", 1:4), "likelihood ratio",
                     "score", "wald", "loglik0"),
    c(-0.01498, 0.80805, 1.75143, 0.88341, 0.00706, 0.36797, 0.73932, 0.48032,
      17.9613, 17.3152, 15.5577, -159.069 / 2),
    c(rep(5.1e-6, 8), 5.1e-5, 5.1e-5, 1.5e-4, 3e-4), paste(sasCOX, "Output 89.5.2"))
sas("rats", c("coef", "se", "likelihood ratio", "score", "wald", "est"),
    c(-0.59590, 0.34840, 2.8784, 3.0001, 2.9254, 0.551),
    c(5.1e-6, 5.1e-6, 5.1e-5, 5.1e-5, 1.5e-4, 5.1e-4), paste(sasCOX, "Figure 89.1"))
sas("bladder", c("coef", "se model", "se robust", "p model", "p robust", "est"),
    c(-0.45979, 0.19996, 0.25801, 0.0215, 0.0747, 0.631),
    c(rep(5.1e-6, 3), rep(5.1e-5, 2), 5.1e-4), paste(sasCOX, "Outputs 89.10.1, 89.10.2"))

# ---- Kaplan-Meier ----
for (type in c("log-log", "log", "plain")) for (level in c(0.95, 0.9)) {
  f <- survfit(Surv(time, event) ~ 1, lung, conf.type = type, conf.int = level)
  name <- paste("km", type, level)
  s <- summary(f, times = c(5, 100, 365, 500, 883))
  for (k in c("surv", "std.err", "lower", "upper", "n.risk")) {
    add(name, paste(k, s$time), s[[k]], 1e-9)
  }
  q <- quantile(f, c(0.25, 0.5, 0.75))
  for (k in names(q)) add(name, paste(k, c(25, 50, 75)), q[[k]], 1e-9)
}
f <- survfit(Surv(time, 1 - event) ~ 1, lung, conf.type = "log-log")
add("follow-up", c("quantile 50", "lower 50", "upper 50"),
    unlist(quantile(f, 0.5)), 1e-9)

# ---- Log-rank ----
sasLIFE <- "SAS/STAT 15.1 User's Guide, The LIFETEST Procedure"
note <- "SAS Usage Note 50516, http://support.sas.com/kb/50/516.html"
paper <- "SAS paper 2910-2018, page 1-31"
methods <- c("log-rank", "wilcoxon", "tarone-ware", "peto", "modified peto",
             "fleming-harrington")
sas("methadone by clinic", methods,
    c(27.8927, 11.6268, 17.5971, 15.6522, 15.4499, 15.7634), 5.1e-5, paper)
sas("methadone by clinic, variance", methods[c(1, 3:6)],
    c(34.6579, 4550.36, 15.7120, 15.4929, 15.9054),
    c(5.1e-5, 5.1e-3, 5.1e-5, 5.1e-5, 5.1e-5), paper)
sas("methadone by dose, strata clinic", methods,
    c(32.5521, 29.0559, 31.6461, 32.3585, 32.2222, 32.4501), 5.1e-5, note)
sas("exposed", c("log-rank", "wilcoxon", "log-rank strata", "wilcoxon strata"),
    c(5.6485, 5.0312, 7.2466, 5.9179), 5.1e-5, paste(sasLIFE, "Figures 74.8, 74.9"))
sas("VALung", c("log-rank", "wilcoxon"), c(25.4037, 19.4331), 5.1e-5,
    paste(sasLIFE, "Output 74.1.9"))
for (rho in c(0, 0.5, 1)) {
  d <- survdiff(Surv(time, event) ~ cell, vet, rho = rho)
  add("log-rank R", paste("rho", rho), d$chisq, 1e-9)
  d <- survdiff(Surv(time, event) ~ cell + strata(trt), vet, rho = rho)
  add("log-rank R", paste("strata rho", rho), d$chisq, 1e-9)
}
d <- survdiff(Surv(time, event) ~ cell, vet)
add("log-rank R", paste("observed", 1:4), d$obs, 1e-9)
add("log-rank R", paste("expected", 1:4), d$exp, 1e-9)
# Trend: Klein and Moeschberger section 7.4, from the vector and matrix of survdiff.
a <- 1:4
z <- sum(a * (d$obs - d$exp)) / sqrt(as.numeric(a %*% d$var %*% a))
add("log-rank R", "trend z", z, 1e-9)
d <- survdiff(Surv(time, event) ~ sex, lung)
z <- (d$obs[2] - d$exp[2]) / sqrt(d$var[2, 2])
add("log-rank R", c("one-sided z", "one-sided p"), c(z, pnorm(z)), 1e-9)
h <- log(2) * lung$time / 300
d <- survdiff(Surv(time, event) ~ offset(exp(-h)), data = cbind(lung, h = h))
add("one sample", c("observed", "expected", "chisq"), c(d$obs, d$exp, d$chisq), 1e-9)

# ---- SAS: quantiles, restricted mean ----
fig <- paste(sasLIFE, "Figures 74.2 and 74.4")
sas("exposed quantiles", paste("drug", c("25", "25 low", "25 high", "50", "50 low",
    "50 high", "75", "75 low", "75 high")),
    c(255, 171, 256, 256, 255, 319, 319, 256, 355), 1e-9, fig)
sas("exposed quantiles", paste("placebo", c("25", "25 low", "25 high", "50",
    "50 low", "50 high", "75", "75 low", "75 high")),
    c(207.5, 156, 229, 235.5, 206, 253, 257, 237, 323), 1e-9, fig)
sas("exposed mean", c("drug", "drug se", "placebo", "placebo se"),
    c(271.131, 11.877, 235.156, 10.211), 5.1e-4, fig)
rm_ <- paste(sasLIFE, "Outputs 74.5.2, 74.5.4, 74.5.8")
sas("VALung rmst 186", c("adeno", "large", "small", "squamous"),
    c(65.55556, 128.0370, 64.20647, 113.8040),
    c(5.1e-6, 5.1e-5, 5.1e-6, 5.1e-5), rm_)
sas("VALung rmst 186", paste(c("adeno", "large", "small", "squamous"), "se"),
    c(9.9303, 11.9858, 8.2859, 12.3703), 5.1e-5, rm_)
sas("VALung rmst 186", c("adeno large", "adeno large se", "adeno large chisq",
    "small squamous", "small squamous se", "small squamous chisq"),
    c(-62.4815, 15.5650, 16.1141, -49.5975, 14.8889, 11.0967), 5.1e-5, rm_)
sas("VALung rmtl 90", c("adeno", "large", "small", "squamous"),
    c(36.54321, 14.33333, 41.27083, 22.99365), 5.1e-6, rm_)

# ---- Restricted mean and difference, R ----
arm <- as.integer(lung$sex == 2)
for (level in c(0.95, 0.9)) {
  r <- survRM2::rmst2(lung$time, lung$event, arm, tau = 500, alpha = 1 - level)
  u <- r$unadjusted.result
  name <- paste("rmst", level)
  add(name, paste("difference", c("est", "low", "high", "p")), u[1, ], 1e-9, "R survRM2")
  add(name, paste("ratio", c("est", "low", "high", "p")), u[2, ], 1e-9, "R survRM2")
  s <- summary(survfit(Surv(time, event) ~ sex, lung), times = 365)
  d <- s$surv[2] - s$surv[1]
  se <- sqrt(sum(s$std.err^2))
  add(paste("difference 365", level), c("est", "se", "low", "high"),
      c(d, se, d + c(-1, 1) * qnorm((1 + level) / 2) * se), 1e-9)
}

# ---- Hazard ratio ----
for (level in c(0.95, 0.9)) for (ties in c("efron", "breslow", "exact")) {
  f <- coxph(Surv(time, event) ~ arm, lung, ties = ties, control = sharp)
  s <- summary(f, conf.int = level)
  add(paste("hr", ties, level), c("est", "low", "high"),
      s$conf.int[c(1, 3, 4)], 1e-7)
  add(paste("hr", ties, level), c("wald", "score", "likelihood ratio"),
      c(s$waldtest[3], s$sctest[3], s$logtest[3]), 1e-7)
}
f <- coxph(Surv(time, event) ~ arm + age + strata(ecog), lung, control = sharp)
add("hr adjusted", c("est", "low", "high"), summary(f)$conf.int[1, c(1, 3, 4)], 1e-7)

# ---- Proportional hazards ----
f <- coxph(Surv(time, event) ~ trt + karno + age, vet, control = sharp)
g <- coxph(Surv(time, event) ~ trt + karno + strata(cell), vet, ties = "breslow",
           control = sharp)
for (how in c("km", "rank", "identity", "log")) {
  add(paste("zph", how), c(1:3, "all"), cox.zph(f, how)$table[, 1], 1e-7)
  add(paste("zph strata", how), c(1:2, "all"), cox.zph(g, how)$table[, 1], 1e-7)
}

# ---- Life table ----
lt <- paste(sasLIFE, "Output 74.3.1")
half <- function(x) 0.51 * 10^-x
sas("life table", paste("failure", 0:4), c(0.1886, 0.1163, 0.0902, 0.1131, 0.1025),
    half(4), lt)
sas("life table", paste("failure_se", 0:4),
    c(0.00796, 0.00728, 0.00698, 0.00815, 0.00836), half(5), lt)
sas("life table", paste("effective", c(0, 1, 6, 15)), c(2418, 1942.5, 871.5, 15),
    1e-9, lt)
sas("life table", paste("survival", c(1, 5, 10, 15)),
    c(0.8114, 0.5193, 0.2987, 0.1429), half(4), lt)
sas("life table", paste("std_error", c(1, 2, 5, 15)),
    c(0.00796, 0.00918, 0.0103, 0.0133), half(c(5, 5, 4, 4)), lt)
sas("life table", paste("median_left", c(0, 1, 2, 5, 10, 11)),
    c(5.3313, 6.2499, 6.3432, 5.9077, 4.6888, NA), half(4), lt)
sas("life table", paste("median_left_se", c(0, 1, 2, 5, 10, 11)),
    c(0.1749, 0.2001, 0.2361, 0.1806, 0.4183, NA), half(4), lt)
sas("life table", paste("density", c(0, 1, 14, 15)), c(0.1886, 0.0944, 0.0207, NA),
    half(4), lt)
sas("life table", paste("density_se", c(0, 1, 14, 15)),
    c(0.00796, 0.00598, 0.00804, NA), half(5), lt)
sas("life table", paste("hazard", c(0, 1, 14, 15)),
    c(0.208219, 0.123531, 0.134831, NA), half(6), lt)
sas("life table", paste("hazard_se", c(0, 1, 14, 15)),
    c(0.009698, 0.008201, 0.054919, NA), half(6), lt)

# ---- Repeated events ----
f <- survfit(Surv(start, stop, event) ~ 1, bladder, id = id)
i <- match(c(1, 6, 12, 30, 59), f$time)
add("mean events", paste("mean", f$time[i]), f$cumhaz[i], 1e-9)
add("mean events", paste("se", f$time[i]), f$std.chaz[i], 1e-9)
for (ties in c("efron", "breslow")) for (level in c(0.95, 0.9)) {
  f <- coxph(Surv(start, stop, event) ~ I(rx == 2) + number, bladder, ties = ties,
             cluster = id, control = sharp)
  s <- summary(f, conf.int = level)
  add(paste("lwyy", ties, level), c("est", "low", "high", "p"),
      c(s$conf.int[1, c(1, 3, 4)], s$coefficients[1, 6]), 1e-7)
  s <- summary(coxph(Surv(start, stop, event) ~ I(rx == 2) + number, bladder,
                     ties = ties, control = sharp), conf.int = level)
  add(paste("andersen-gill", ties, level), c("est", "low", "high", "p"),
      c(s$conf.int[1, c(1, 3, 4)], s$coefficients[1, 5]), 1e-7)
}

# ---- Win ratio ----
suppressPackageStartupMessages(library(BuyseTest))
BuyseTest.options(order.Hprojection = 1, trace = 0)
w <- data.frame(arm = factor(lung$sex), time = lung$time + seq_len(nrow(lung)) / 1000,
                event = lung$event, better = -lung$ecog)
b <- BuyseTest(arm ~ tte(time, status = event) + cont(better), data = w,
               scoring.rule = "Gehan", method.inference = "u-statistic")
halves <- BuyseTest(arm ~ tte(time, status = event) + cont(better), data = w,
                    scoring.rule = "Gehan", method.inference = "u-statistic",
                    add.halfNeutral = TRUE)
for (level in c(0.95, 0.9)) {
  get <- function(x, what, log) {
    unlist(confint(x, statistic = what, conf.level = level,
                   transformation = log)[2, c("estimate", "lower.ci", "upper.ci")])
  }
  for (what in list(list("ratio", b, "winRatio", TRUE),
                    list("net benefit", b, "netBenefit", FALSE),
                    list("odds", halves, "winRatio", TRUE))) {
    add(paste("win", level), paste(what[[1]], c("est", "low", "high")),
        get(what[[2]], what[[3]], what[[4]]), 1e-8, "R BuyseTest")
  }
}

# ---- Difference of quantiles of two curves ----
# Kosorok (1999), Biometrika 86:909-921, section 4.2, formulas 3 and 4: Greenwood at the
# quantile over the density there, by a triangular kernel with a window of
# n^(-1/5) * 2 * (Q3 - Q1). The formula, written here from the paper.
at_quantile <- function(d, p) {
  f <- survfit(Surv(time, event) ~ 1, d)
  m <- quantile(f, p, conf.int = FALSE)
  spread <- diff(quantile(f, c(0.25, 0.75), conf.int = FALSE))
  window <- 2 * spread * nrow(d)^(-1 / 5)
  drop <- -diff(c(1, f$surv))
  height <- sum(pmax(1 - abs(m - f$time) / window, 0) * drop) / window
  c(m, summary(f, times = m)$std.err / height)
}
for (p in c(0.25, 0.5)) {
  a <- at_quantile(lung[lung$sex == 2, ], p)
  b <- at_quantile(lung[lung$sex == 1, ], p)
  se <- sqrt(a[2]^2 + b[2]^2)
  gap <- a[1] - b[1]
  add(paste("quantile difference", p), c("difference", "se", "low", "high"),
      c(gap, se, gap + c(-1, 1) * qnorm(0.975) * se), 1e-7,
      "R survival, formula of Kosorok 1999")
}

write.csv(do.call(rbind, rows), "validation/expected/survival.csv", row.names = FALSE)
