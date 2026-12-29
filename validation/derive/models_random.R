# Expected values for tests/tables/test_model_random.py: what random data showed.
# Run from the root of the repository: Rscript validation/derive/models_random.R
suppressMessages({
  library(survival)
  library(MASS)
})
rows <- list()
add <- function(test, element, value, tolerance = 1e-6, source) {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element, value = sprintf("%.15g", as.vector(value)),
    tolerance = tolerance, source = paste("R", source),
    citation = "R script validation/derive/models_random.R"
  )
}
save_data <- function(d, name) {
  write.csv(d, file.path("validation/data", paste0("models_random_", name, ".csv")),
            row.names = FALSE, quote = FALSE)
}

# ---- Counts that vary a little more than Poisson allows ----
counts <- data.frame(
  arm = rep(c("A", "B"), each = 18),
  n = c(0, 1, 0, 0, 0, 1, 0, 0, 0, 4, 0, 2, 0, 0, 2, 1, 0, 0,
        1, 2, 1, 0, 1, 2, 3, 4, 2, 1, 1, 1, 1, 0, 2, 0, 1, 3)
)
save_data(counts, "counts")
m <- glm.nb(n ~ arm, counts, control = glm.control(epsilon = 1e-14, maxit = 200))
b <- coef(m)
# The errors allow for not knowing the dispersion, as PROC GENMOD.
minus <- function(p) {
  mu <- exp(p[1] + p[2] * (counts$arm == "B"))
  -sum(dnbinom(counts$n, size = 1 / p[3], mu = mu, log = TRUE))
}
h <- optimHess(c(b, 1 / m$theta), minus, control = list(ndeps = rep(1e-4, 3)))
add("weak overdispersion", "dispersion", 1 / m$theta, 1e-5, "MASS::glm.nb")
add("weak overdispersion", "log_likelihood", logLik(m), 1e-9, "MASS::glm.nb")
add("weak overdispersion", "estimate", b[2], 1e-6, "MASS::glm.nb")
add("weak overdispersion", "std_error", sqrt(solve(h)[2, 2]), 1e-5, "optimHess")

# ---- A Cox model with a year near 2000 ----
set.seed(20261229)
years <- data.frame(arm = rep(c("A", "B"), 15), year = 2000 + sample(0:11, 30, TRUE),
                    days = sample(1:39, 30, TRUE), died = rbinom(30, 1, 0.7))
save_data(years, "years")
exactly <- coxph.control(eps = 1e-13, toler.chol = 1e-16, iter.max = 200)
years$b <- as.numeric(years$arm == "B")
years$from <- years$year - 2005 # the same model, without numbers near 2000
years$by <- years$b * years$from
loglik <- function(...) coxph(..., data = years, control = exactly)$loglik
full <- loglik(Surv(days, died) ~ b + from + by)
test <- function(name, below) {
  chi <- 2 * (full[2] - below)
  add("cox years", paste(name, "statistic"), chi, 1e-6, "survival::coxph")
}
# Type 3: no difference in the year 0, no slope on average, one slope for both.
years$away <- years$b * (years$from + 2005)
test("arm", loglik(Surv(days, died) ~ from + away)[2])
years$half <- (years$b - 0.5) * years$from
test("year", loglik(Surv(days, died) ~ b + half)[2])
test("arm*year", loglik(Surv(days, died) ~ b + from)[2])

# Limits from the likelihood for the interaction.
drop <- function(x) {
  below <- loglik(Surv(days, died) ~ b + from + offset(x * by))
  2 * (full[2] - below[length(below)]) - qchisq(0.95, 1)
}
at <- coef(coxph(Surv(days, died) ~ b + from + by, years, control = exactly))[3]
low <- uniroot(drop, c(at - 3, at), tol = 1e-12)$root
high <- uniroot(drop, c(at, at + 3), tol = 1e-12)$root
add("cox years", "conf_low", exp(low), 1e-6, "survival::coxph and uniroot")
add("cox years", "conf_high", exp(high), 1e-6, "survival::coxph and uniroot")

# ---- 15 coefficients from 24 rows, some without a finite value ----
few <- data.frame(
  year = c(1998.5, 2001.1, 1998.9, 1999.4, 1999.6, 1997.5, 1998.9, 1998.7, 2000.3,
           1999, 1999.8, 1998.6, 2001.9, 1998.9, 2001.8, 1999.9, 2000, 2000.5,
           2000.1, 1998.8, 2001.1, 1999.9, 1999.7, 2000.1),
  weight = c(50.9, 48.5, 50.7, 52.2, 51.1, 51.3, 50, 49.7, 48.3, 48.6, 49.9, 49.7,
             49.3, 49.7, 49.8, 50.2, 49.2, 49.2, 51.1, 49.3, 50.6, 48.3, 50.7, 50.3),
  dose = c(10, 100, 100, 10, 10, 0, 100, 10, 100, 100, 10, 10, 10, 10, 100, 20, 100,
           10, 10, 10, 10, 10, 20, 100),
  days = c(1, 2, 2, 17, 5, 1, 3, 1, 28, 1, 6, 1, 14, 1, 70, 5, 3, 21, 1, 2, 7, 1, 5,
           28),
  died = c(1, 0, 0, 1, 1, 1, 1, 1, 0, 1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1),
  site = c(1, 3, 2, 3, 2, 3, 2, 3, 3, 2, 1, 3, 2, 1, 1, 2, 1, 3, 1, 2, 3, 2, 2, 1)
)
save_data(few, "few")
few$dose <- factor(few$dose)
few$year <- few$year - 2000 # the same model, without numbers near 2000
few$weight <- few$weight - 50
m <- suppressWarnings(coxph(
  Surv(days, died) ~ year * weight * dose + strata(site), few, ties = "breslow",
  control = coxph.control(eps = 1e-12, toler.chol = 1e-14, iter.max = 60)
))
add("cox few", "log_likelihood", m$loglik[2], 1e-6, "survival::coxph")
# Type 3 of year*weight*dose: only dose 10 and dose 100 have enough rows for it.
x <- model.matrix(~ year * weight * relevel(dose, "10"), few)[, -1]
x <- x[, c(1:6, 8, 9, 12, 15)] # one column for each thing the rows can tell
m <- suppressWarnings(coxph(
  Surv(days, died) ~ x + strata(site), few, ties = "breslow",
  control = coxph.control(eps = 1e-12, toler.chol = 1e-14, iter.max = 60)
))
last <- ncol(x)
add("cox few", "statistic", coef(m)[last]^2 / vcov(m)[last, last], 1e-3,
    "survival::coxph")

# ---- A Cox model whose reference has no event ----
set.seed(3)
silent <- data.frame(arm = rep(c("A", "B", "C"), c(8, 20, 20)), age = sample(40:70, 48, TRUE))
silent$days <- sample(1:90, 48)
silent$died <- ifelse(silent$arm == "A", 0, rbinom(48, 1, 0.6))
save_data(silent, "silent")
# A says nothing about C against B: its hazard falls to 0.
m <- coxph(Surv(days, died) ~ (arm == "C") + age, subset(silent, arm != "A"),
           control = coxph.control(eps = 1e-14, toler.chol = 1e-15, iter.max = 60))
z <- qnorm(0.975) * sqrt(diag(vcov(m)))
for (j in 1:2) {
  test <- paste("cox silent", c("C against B", "age")[j])
  add(test, "estimate", exp(coef(m)[j]), 1e-6, "survival::coxph")
  add(test, "conf_low", exp(coef(m)[j] - z[j]), 1e-6, "survival::coxph")
  add(test, "conf_high", exp(coef(m)[j] + z[j]), 1e-6, "survival::coxph")
}

# ---- An ordered answer that one level tells exactly ----
set.seed(7)
pain <- data.frame(arm = rep(c("A", "B", "C"), c(24, 24, 6)),
                   sex = sample(c("F", "M"), 54, TRUE))
pain$pain <- ifelse(pain$arm == "C", 3, sample(0:3, 54, TRUE))
save_data(pain, "pain")
# C has the highest answer only. It says nothing about the others.
rest <- droplevels(subset(pain, arm != "C"))
m <- polr(factor(pain) ~ arm + sex, rest, control = list(reltol = 1e-15), Hess = TRUE)
x <- cbind(rest$arm == "B", rest$sex == "M") + 0
# The expected information, from which PROC LOGISTIC takes its errors.
info <- matrix(0, 5, 5)
for (i in seq_len(nrow(rest))) {
  shares <- function(p) diff(c(0, plogis(p[3:5] - sum(x[i, ] * p[1:2])), 1))
  at <- c(coef(m), m$zeta)
  slope <- sapply(1:5, function(j) {
    h <- replace(numeric(5), j, 1e-5)
    (shares(at + h) - shares(at - h)) / 2e-5
  })
  info <- info + t(slope) %*% (slope / shares(at))
}
error <- sqrt(diag(solve(info)))
add("ordinal told exactly", "log_likelihood", logLik(m), 1e-8, "MASS::polr")
for (j in 1:2) {
  name <- c("B", "M")[j]
  add("ordinal told exactly", paste(name, "estimate"), coef(m)[j], 1e-5, "MASS::polr")
  add("ordinal told exactly", paste(name, "std_error"), error[j], 1e-5,
      "MASS::polr, expected information")
}

# ---- Counts with a wider scale, and an arm without an event ----
falls <- data.frame(arm = rep(c("A", "B", "C"), c(12, 12, 5)),
                    sex = rep(c("F", "M"), length.out = 29),
                    falls = c(0, 3, 1, 6, 0, 2, 4, 9, 1, 0, 2, 5,
                              1, 1, 0, 7, 3, 2, 0, 4, 8, 1, 1, 3, 0, 0, 0, 0, 0))
save_data(falls, "falls")
rest <- subset(falls, arm != "C") # C adds rows, but nothing to a sum of squares
m <- glm(falls ~ arm + sex, poisson, rest, control = list(epsilon = 1e-14))
wide <- sum(resid(m, "pearson")^2) / (nrow(falls) - 4)
one <- glm(falls ~ arm, poisson, rest, control = list(epsilon = 1e-14))
add("scaled counts", "sex statistic", (deviance(one) - deviance(m)) / wide, 1e-6,
    "glm")

write.csv(do.call(rbind, rows), "validation/expected/models_random.csv",
          row.names = FALSE)
