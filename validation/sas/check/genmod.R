# PROC GENMOD again in R.
q <- qnorm(.975); tight <- glm.control(epsilon = 1e-14, maxit = 100)
wald <- function(b, s, name, what = c("", " se", " low", " high", " chi-square", " p"), package = "stats", tolerance = 1e-5) {
  v <- c(b, s, b - q * s, b + q * s, (b / s)^2, 2 * pnorm(-abs(b / s)))
  put(setNames(v, paste0(name, c("", " se", " low", " high", " chi-square", " p")))[match(what, c("", " se", " low", " high", " chi-square", " p"))], package, tolerance)
}
four <- c("", " se", " low", " high"); five <- c(four, " chi-square")
d <- data_of("genmod_insurance"); d$car <- factor(d$car, c("small", "large", "medium")); d$age <- factor(d$age, 2:1)
m <- glm(claims ~ car + age + offset(log(policies)), poisson, d, control = tight); s <- summary(m)$coefficients
for (i in 1:4) wald(s[i, 1], s[i, 2], c("intercept", "large - small", "medium - small", "age 1 - 2")[i], if (i == 1) four else five)
put(c("log likelihood" = as.numeric(logLik(m)), "AIC" = AIC(m)))
d <- data_of("genmod_drug"); d$drug <- factor(d$drug, c("E", "A", "B", "C", "D")); m <- glm(cbind(events, n - events) ~ x + drug, binomial, d, control = tight)
s <- summary(m)$coefficients; n <- c("intercept", "x", paste(c("A", "B", "C", "D"), "- E"))
f <- as.numeric(logLik(m))
limit <- function(i, side) {
  X <- model.matrix(m); y <- cbind(d$events, d$n - d$events)
  g <- function(v) 2 * (f - as.numeric(logLik(glm(y ~ X[, -i] - 1 + offset(X[, i] * v), family = binomial, control = tight)))) - qchisq(.95, 1)
  uniroot(g, sort(s[i, 1] + side * c(0, 4) * s[i, 2]), tol = 1e-10)$root
}
for (i in 1:6) put(setNames(c(s[i, 1:2], limit(i, -1), limit(i, 1)), paste0(n[i], four)), tolerance = 1e-5)
put(c("x p" = s[2, 4], "log likelihood of the counts" = f), tolerance = 1e-5)
d <- data_of("genmod_icecream"); d$brand <- factor(d$brand, c("ice3", "ice1", "ice2")); d$taste <- ordered(d$taste, c("vg", "g", "m", "b", "vb"))
m <- ordinal::clm(taste ~ brand, data = d, weights = count, control = ordinal::clm.control(gradTol = 1e-10)); b <- coef(m); V <- vcov(m); s <- sqrt(diag(V))
for (i in 1:4) wald(b[[i]], s[[i]], paste("intercept", i), four[1:2], "ordinal")
wald(-b[[5]], s[[5]], "ice1 - ice3", c(four, " p"), "ordinal"); wald(-b[[6]], s[[6]], "ice2 - ice3", four, "ordinal")
o <- function(e, s, n) put(setNames(exp(c(e, e - q * s, e + q * s)), paste0(n, c("", " low", " high"))), "ordinal", 1e-5)
o(b[[6]] - b[[5]], sqrt(V[5, 5] + V[6, 6] - 2 * V[5, 6]), "ice1 / ice2"); o(-b[[5]], s[[5]], "ice1 / ice3"); o(-b[[6]], s[[6]], "ice2 / ice3")
d <- data_of("camis_polyps_poisson"); d$treatment <- factor(d$treatment, c("placebo", "drug")); m <- glm(polyps ~ treatment + age, poisson, d, control = tight)
all <- function(m, package, V = vcov(m)) {
  b <- coef(m); s <- sqrt(diag(V)); for (i in 1:3) wald(b[[i]], s[[i]], c("intercept", "drug - placebo", "age")[i], if (i == 1) four else if (package == "MASS") c(five, " p") else five, package)
  # The option OM: the average age of these patients, as in the sample.
  for (k in 0:1) { x <- c(1, k, mean(d$age)); put(setNames(c(sum(x * b), sqrt(sum(x * (V %*% x)))), paste0(c("placebo", "drug")[k + 1], c(" mean of the log", " mean of the log se"))), package, 1e-5) }
}
all(m, "stats")
d <- data_of("camis_polyps_negative_binomial"); d$treatment <- factor(d$treatment, c("placebo", "drug")); m <- MASS::glm.nb(polyps ~ treatment + age, d, control = glm.control(epsilon = 1e-14, maxit = 200))
# SAS takes the errors from the whole likelihood, the dispersion included; glm.nb does not.
X <- model.matrix(m); l <- function(p) sum(dnbinom(d$polyps, size = 1 / p[4], mu = exp(X %*% p[1:3]), log = TRUE))
all(m, "MASS", solve(-numDeriv::hessian(l, c(coef(m), 1 / m$theta)))[1:3, 1:3]); put(c("dispersion" = 1 / m$theta), "MASS", 1e-5)
