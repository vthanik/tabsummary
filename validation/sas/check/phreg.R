# PROC PHREG again in R. Ties by Breslow, as SAS does if nothing is said.
library(survival)
full <- function(m, names, ratio = TRUE, prefix = "", package = "survival") {
  b <- coef(m); s <- sqrt(diag(vcov(m)))
  for (i in seq_along(names)) if (nzchar(names[i])) {
    v <- c("estimate" = b[[i]], "se" = s[[i]], "wald" = (b[[i]] / s[[i]])^2, "p" = 2 * pnorm(-abs(b[[i]] / s[[i]])), "hazard ratio" = exp(b[[i]]))
    if (!ratio) v <- v[-5]
    put(setNames(v, paste(names[i], names(v))), package, prefix = prefix)
  }
}
d <- data_of("phreg_rats"); m <- coxph(Surv(days, died) ~ group, d, ties = "breslow"); s <- summary(m)
put(c("-2 log likelihood without" = -2 * m$loglik[1], "-2 log likelihood with" = -2 * m$loglik[2], "likelihood ratio" = s$logtest[[1]], "likelihood ratio p" = s$logtest[[3]],
  "score" = s$sctest[[1]], "score p" = s$sctest[[3]], "wald" = (coef(m) / sqrt(m$var))[[1]]^2, "wald p" = s$coefficients[1, 5], "estimate" = coef(m)[[1]], "se" = sqrt(m$var[1]), "hazard ratio" = exp(coef(m))[[1]]), "survival")
d <- data_of("phreg_lung"); d$cell <- relevel(factor(d$cell), "large"); d$test <- as.integer(d$therapy == "test")
d$prior <- as.integer(d$prior > 0)
m <- coxph(Surv(days, died) ~ karnofsky + months + age + cell + prior * test, d, ties = "breslow")
full(m, c("karnofsky", "months", "age", "adeno", "small", "squamous", "prior", "test", "prior*test"), FALSE)
k <- 4:6; x <- sum(coef(m)[k] * solve(vcov(m)[k, k], coef(m)[k]))
put(c("cell, 3 df" = x, "cell, 3 df p" = pchisq(x, 3, lower.tail = FALSE)), "survival")
m <- coxph(Surv(days, died) ~ karnofsky + cell + prior * test, d, ties = "breslow")
r <- function(i, name, by = 1) { a <- coef(m)[[i]] * by; s <- sqrt(vcov(m)[i, i]) * abs(by); put(setNames(exp(c(a, a - qnorm(.975) * s, a + qnorm(.975) * s)), paste0("smaller model: ", name)), "survival") }
r(1, c("karnofsky 10 hazard ratio", "karnofsky 10 low", "karnofsky 10 high"), 10)
r(2, paste0("adeno against large", c("", " low", " high"))); r(6, paste0("test without prior", c("", " low", " high")))
if (requireNamespace("coxphf", quietly = TRUE)) {
  d <- data_of("phreg_firth"); d$contrived <- as.integer(d$time <= 65)
  m <- coxphf::coxphf(Surv(time, died) ~ log_bun + hgb + contrived, d, maxit = 500, maxstep = .5, epsilon = 1e-9, gconv = 1e-6)
  s <- sqrt(diag(m$var))
  for (i in 1:3) {
    n <- c("log_bun", "hgb", "contrived")[i]; b <- coef(m)[[i]]
    put(setNames(c(b, s[i], (b / s[i])^2, 2 * pnorm(-abs(b / s[i])), exp(b), m$ci.lower[[i]], m$ci.upper[[i]]),
      paste0(n, c(" estimate", " se", " wald", " p", " hazard ratio", " low, profile", " high, profile"))), "coxphf", 1e-4)
  }
}
d <- data_of("phreg_fine_gray"); q <- qnorm(.975)
X <- cbind(low = d$disease == 2, high = d$disease == 3) * 1
m <- cmprsk::crr(d$days, d$status, X, failcode = 1, cencode = 0, gtol = 1e-10); b <- m$coef; V <- m$var
x <- sum(b * solve(V, b)); put(c("disease, 2 df" = x, "disease, 2 df p" = pchisq(x, 2, lower.tail = FALSE)), "cmprsk", 1e-5)
for (i in 1:2) { n <- c("low risk", "high risk")[i]; s <- sqrt(V[i, i])
  put(setNames(c(b[[i]], s, (b[[i]] / s)^2, 2 * pnorm(-abs(b[[i]] / s)), exp(b[[i]]), exp(b[[i]] - q * s), exp(b[[i]] + q * s)), paste(n, c("estimate", "se", "wald", "p", "hazard ratio", "low", "high"))), "cmprsk", 1e-5) }
a <- b[[1]] - b[[2]]; s <- sqrt(V[1, 1] + V[2, 2] - 2 * V[1, 2])
put(setNames(exp(c(a, a - q * s, a + q * s)), c("low against high risk", "low against high risk low", "low against high risk high")), "cmprsk", 1e-5)
for (k in 1:2) {
  m <- coxph(Surv(days, status == k) ~ X, d, ties = "breslow"); s <- summary(m)$coefficients
  for (i in 1:2) put(setNames(s[i, c(1, 3, 5)], paste(c("low risk", "high risk")[i], c("estimate", "se", "p"))), "survival", prefix = c("relapse alone: ", "death alone: ")[k])
}
d <- data_of("phreg_recurrent"); d$gap <- d$stop - d$start; d <- d[d$gap > 0, ]
m <- coxph(Surv(start, stop, event) ~ treatment + number + size, d, ties = "breslow")
full(m, c("treatment", "number", "size"))
m <- coxph(Surv(start, stop, event) ~ treatment + number + size, d, ties = "breslow", cluster = patient)
s <- sqrt(diag(m$var)); b <- coef(m)
for (i in 1:3) put(setNames(c(s[i], (b[[i]] / s[i])^2, 2 * pnorm(-abs(b[[i]] / s[i]))), paste(names(b)[i], "robust", c("se", "wald", "p"))), "survival")
for (v in 1:4) {
  m <- coxph(Surv(gap, event) ~ treatment + number + size, d[d$visit == v, ], ties = "breslow")
  s <- sqrt(m$var[1, 1]); b <- coef(m)[[1]]
  put(setNames(c(b, s, 2 * pnorm(-abs(b / s))), paste0("treatment", v, " by visit, gap time ", c("estimate", "se", "p"))), "survival")
}
