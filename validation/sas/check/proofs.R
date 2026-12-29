# Why some numbers of SAS differ from all others in the last digit.
#
# A model is found in steps. PROC PHREG, LOGISTIC, GENMOD and MIXED stop a step or two
# earlier than R and than this package. Here R is stopped after the same step. If that
# gives every digit that SAS printed, the difference is explained: run.py compares it and
# does not take our word. Some proofs are a range, from low to high, because the manual
# only says how near SAS goes, or prints its own input with a few digits.
# Writes ../proofs.csv, not ../r_results.csv.
library(survival)
early <- list()
keep <- function(values, steps, prefix = "") {
  proof(values, values, paste("SAS stops at step", steps), prefix)
}
proof <- function(low, high, how, prefix = "") {
  g <- function(x) formatC(as.numeric(x), digits = 15, format = "g")
  early[[length(early) + 1]] <<- data.frame(example = now, element = paste0(prefix, names(low)), how = how, low = g(pmin(low, high)), high = g(pmax(low, high)))
}
after <- function(formula, data, steps) {
  one <- coxph(formula, data, ties = "breslow", control = coxph.control(iter.max = steps, eps = 1e-20))
  at <- suppressWarnings(coxph(formula, data, ties = "breslow", init = coef(one), control = coxph.control(iter.max = 0)))
  list(b = coef(one), V = at$var, like = at$loglik[2], score = at)
}
lines <- function(b, V, names, steps, prefix = "", extra = "") {
  s <- sqrt(diag(V)); w <- (b / s)^2
  for (i in seq_along(names)) if (nzchar(names[i])) {
    keep(setNames(c(b[[i]], s[[i]], w[[i]], 2 * pnorm(-sqrt(w[[i]])), exp(b[[i]])),
      paste0(names[i], " ", extra, c("estimate", "se", "wald", "p", "hazard ratio"))), steps, prefix)
  }
}
d <- data_of("phreg_rats"); m <- after(Surv(days, died) ~ group, d, 2)
keep(c("wald" = m$b[[1]]^2 / m$V[1], "estimate" = m$b[[1]], "se" = sqrt(m$V[1])), 2)
d <- data_of("phreg_lung"); d$cell <- relevel(factor(d$cell), "large"); d$test <- (d$therapy == "test") * 1; d$prior <- (d$prior > 0) * 1
m <- after(Surv(days, died) ~ karnofsky + months + age + cell + prior * test, d, 3)
lines(m$b, m$V, c("karnofsky", "months", "age", "adeno", "small", "squamous", "prior", "test", "prior*test"), 3)
k <- 4:6; keep(c("cell, 3 df" = sum(m$b[k] * solve(m$V[k, k], m$b[k]))), 3)
d <- data_of("phreg_recurrent"); d$gap <- d$stop - d$start; d <- d[d$gap > 0, ]
m <- after(Surv(start, stop, event) ~ treatment + number + size, d, 3)
lines(m$b, m$V, c("treatment", "number", "size"), 3)
r <- coxph(Surv(start, stop, event) ~ treatment + number + size, d, ties = "breslow", cluster = patient,
  control = coxph.control(iter.max = 3, eps = 1e-20))
lines(coef(r), r$var, c("treatment", "number", "size"), 3, extra = "robust ")
for (v in 1:4) {
  m <- after(Surv(gap, event) ~ treatment + number + size, d[d$visit == v, ], 3)
  lines(m$b, m$V, paste0("treatment", v, " by visit, gap time"), 3)
}
d <- data_of("phreg_fine_gray"); X <- cbind(d$disease == 2, d$disease == 3) * 1
m <- suppressWarnings(cmprsk::crr(d$days, d$status, X, failcode = 1, cencode = 0, gtol = 1e-20, maxiter = 3))
lines(m$coef, m$var, c("low risk", "high risk"), 3); keep(c("disease, 2 df" = sum(m$coef * solve(m$var, m$coef))), 3)
if (requireNamespace("coxphf", quietly = TRUE)) {
  d <- data_of("phreg_firth"); d$contrived <- as.integer(d$time <= 65)
  m <- suppressWarnings(coxphf::coxphf(Surv(time, died) ~ log_bun + hgb + contrived, d, maxit = 6, maxstep = 5, epsilon = 1e-9, pl = FALSE))
  lines(coef(m), m$var, c("log_bun", "hgb", "contrived"), 6)
}
if (file.exists(file.path(root, "cache", "whas500_survival.csv"))) {
  d <- data_of("whas500_survival"); d$group <- 1 - d$afb; m <- after(Surv(lenfol, fstat) ~ group, d, 3)
  keep(c("hazard ratio chi-square" = m$b[[1]]^2 / m$V[1], "log hazard ratio" = m$b[[1]]), 3)
}
d <- data_of("logistic_ingots"); X <- cbind(1, d$heat, d$soak, d$heat * d$soak); b <- c(qlogis(sum(d$events) / sum(d$n)), 0, 0, 0)
at <- lapply(1:5, function(s) {
  p <- plogis(drop(X %*% b)); b <<- b + drop(solve(crossprod(X, X * d$n * p * (1 - p)), crossprod(X, d$events - d$n * p)))
  p <- plogis(drop(X %*% b)); w <- b^2 / diag(solve(crossprod(X, X * d$n * p * (1 - p))))
  c("intercept" = b[1], "intercept chi-square" = w[1], "heat chi-square" = w[2])
})
proof(at[[4]], at[[5]], "SAS stops between step 4 and step 5")
source(file.path(root, "check", "ordered.R"), local = TRUE)
d <- data_of("logistic_cheese"); T <- xtabs(count ~ additive + taste, d); m <- ordered_steps(T, rbind(diag(3), 0), 5); s <- sqrt(diag(m$V)); i <- 9:11
keep(c(setNames(c(m$b[1:8], s[1:8]), c(paste("intercept", 1:8), paste("intercept", 1:8, "se"))),
  setNames(c(m$b[i], s[i], (m$b / s)[i]^2), c(paste("additive", 1:3), paste("additive", 1:3, "se"), paste("additive", 1:3, "chi-square"))),
  "type III chi-square additive" = sum(m$b[i] * solve(m$V[i, i], m$b[i])), "proportional odds chi-square" = m$score, "-2 log likelihood" = -2 * m$like), 5)
d <- data_of("genmod_icecream"); T <- xtabs(count ~ factor(brand, c("ice1", "ice2", "ice3")) + factor(taste, c("vg", "g", "m", "b", "vb")), d)
at <- lapply(2:3, function(k) { m <- ordered_steps(T, rbind(diag(2), 0), k, TRUE); c("ice1 - ice3 low" = m$b[5] - qnorm(.975) * sqrt(m$V[5, 5])) })
proof(at[[1]], at[[2]], "SAS stops between step 2 and step 3")
# SAS takes a profile limit as found when the likelihood is within 1e-4 (CICONV) of the goal.
d <- data_of("genmod_drug"); d$drug <- factor(d$drug, c("E", "A", "B", "C", "D")); tight <- glm.control(1e-14, 100)
m <- glm(cbind(events, n - events) ~ x + drug, binomial, d, control = tight); X <- model.matrix(m)
far <- function(v, more) 2 * as.numeric(logLik(m) - logLik(glm(cbind(d$events, d$n - d$events) ~ X[, -6] - 1 + offset(X[, 6] * v), family = binomial, control = tight))) - qchisq(.95, 1) - more
at <- sapply(c(-1e-4, 1e-4), function(e) uniroot(far, c(0, 1), more = e, tol = 1e-12)$root)
proof(c("D - E high" = at[1]), c("D - E high" = at[2]), "SAS stops within 1e-4 of the chi-square value (CICONV)")
# The manual prints the two parts of the variance with 6 decimals. The rest was cut off.
d <- data_of("mianalyze_fitness")[2, ]; off <- 5e-7 * (2 + 1 / d$sets); v <- d$within + (1 + 1 / d$sets) * d$between
proof(c("run time se" = sqrt(v - off)), c("run time se" = sqrt(v + off)), "The manual prints its input with 6 decimals")
# SAS finds the covariances with Newton's method, from the starting values MIVQUE0, and
# stops when the criterion is below 1e-8. For these data that is after two or three
# steps. The value of -2 log likelihood printed for each step shows that the place is not
# yet the lowest one. Here the same steps are made by hand, in plain R.
newton <- function(y, X, id, visit, steps, reml) {
  k <- nlevels(visit); pairs <- which(lower.tri(diag(k), TRUE), arr.ind = TRUE); v <- as.integer(visit); same <- outer(id, id, "==")
  D <- lapply(seq_len(nrow(pairs)), function(j) { a <- pairs[j, 1]; b <- pairs[j, 2]
    (same & ((outer(v, v, function(p, q) p == a & q == b)) | outer(v, v, function(p, q) p == b & q == a))) * 1 })
  n <- length(D); look <- function(theta) {
    V <- Reduce(`+`, Map(`*`, theta, D)); Vi <- chol2inv(chol(V)); XV <- crossprod(X, Vi); C <- solve(XV %*% X); P <- Vi - crossprod(XV, C %*% XV)
    Py <- drop(P %*% y); W <- if (reml) P else Vi; PD <- lapply(D, function(d) W %*% d); u <- sapply(D, function(d) d %*% Py)
    g <- sapply(1:n, function(i) sum(diag(PD[[i]])) - sum(Py * u[, i])); H <- 2 * t(u) %*% P %*% u
    for (i in 1:n) for (j in 1:n) H[i, j] <- H[i, j] - sum(PD[[i]] * t(PD[[j]]))
    like <- 2 * sum(log(diag(chol(V)))) + sum(y * Py) + (length(y) - reml * ncol(X)) * log(2 * pi) + if (reml) -as.numeric(determinant(C)$modulus) else 0
    list(theta = theta, V = V, Vi = Vi, C = C, b = drop(C %*% XV %*% y), g = g, H = H, like = like)
  }
  # MIVQUE0: the same equations with the unit matrix in the place of V.
  P <- diag(length(y)) - X %*% solve(crossprod(X), t(X)); Py <- drop(P %*% y); PD <- lapply(D, function(d) (if (reml) P else diag(length(y))) %*% d)
  A <- outer(1:n, 1:n, Vectorize(function(i, j) sum(PD[[i]] * t(PD[[j]])))); at <- look(solve(A, sapply(D, function(d) sum(Py * (d %*% Py)))))
  for (s in seq_len(steps)) at <- look(at$theta - solve(at$H, at$g))
  at$D <- D; at$pairs <- pairs; at
}
covariances <- function(m, steps) keep(setNames(m$theta, paste0("covariance ", m$pairs[, 1], m$pairs[, 2])), steps)
# The covariance of the means with the correction of Kenward and Roger, first order.
kenward_roger <- function(m, X) {
  W <- 2 * solve(m$H); n <- length(m$D); L <- lapply(m$D, function(d) -m$Vi %*% d %*% m$Vi); P <- lapply(L, function(l) t(X) %*% l %*% X); S <- 0
  for (i in 1:n) for (j in 1:n) S <- S + W[i, j] * (t(X) %*% L[[i]] %*% m$V %*% L[[j]] %*% X - P[[i]] %*% m$C %*% P[[j]])
  m$C + 2 * m$C %*% S %*% m$C
}
for (now in c("mmrm_satterthwaite", "camis_mmrm_kenward_roger")) {
  d <- data_of(now); d <- d[!is.na(d$fev1), ]; d$arm <- factor(d$arm, c("TRT", "PBO")); for (v in c("visit", "race", "sex")) d[[v]] <- factor(d[[v]])
  f <- ~ race + sex + arm * visit; X <- model.matrix(f, d, contrasts.arg = lapply(d[c("race", "sex", "arm", "visit")], function(x) contr.treatment(nlevels(x), nlevels(x))))
  colnames(X) <- NULL; m <- newton(d$fev1, X, d$id, d$visit, 2, TRUE); covariances(m, 2); keep(c("-2 log likelihood" = m$like), 2)
  kr <- now != "mmrm_satterthwaite"; C <- if (kr) kenward_roger(m, X) else m$C
  p <- expand.grid(race = levels(d$race), sex = levels(d$sex), arm = levels(d$arm), visit = levels(d$visit))
  L <- model.matrix(f, p, contrasts.arg = lapply(p, function(x) contr.treatment(nlevels(x), nlevels(x))))
  U <- lapply(m$D, function(D) m$C %*% t(X) %*% m$Vi %*% D %*% m$Vi %*% X %*% m$C)
  degrees <- function(l) { g <- sapply(U, function(u) sum(l * (u %*% l))); 2 * sum(l * (m$C %*% l))^2 / sum(g * (2 * solve(m$H, g))) }
  half <- function(l) qt(.975, degrees(l))
  say <- function(l, name) { e <- sum(l * m$b); s <- sqrt(sum(l * (C %*% l))); h <- half(l)
    keep(setNames(c(e, s, e - h * s, e + h * s), paste0(name, c(if (grepl("^(TRT|PBO)", name)) " mean" else "", " se", " low", " high"))), 2) }
  for (v in levels(d$visit)) { g <- lapply(levels(d$arm), function(a) colMeans(L[p$arm == a & p$visit == v, ])); say(g[[1]], paste("TRT", v)); say(g[[2]], paste("PBO", v)); say(g[[1]] - g[[2]], paste(v, "difference")) }
  if (!kr) for (v in c("visit", "race", "sex")) {
    g <- sapply(levels(d[[v]]), function(a) colMeans(L[p[[v]] == a, ])); g <- g[, -1, drop = FALSE] - g[, 1]; e <- drop(crossprod(g, m$b))
    F <- sum(e * solve(t(g) %*% C %*% g, e)) / length(e); keep(setNames(F, paste("type III F", v)), 2)
    if (v == "sex") keep(c("type III p sex" = 2 * pt(-sqrt(F), degrees(drop(g)))), 2)
  }
  if (kr) { g <- lapply(levels(d$arm), function(a) colMeans(L[p$arm == a, ])); e <- sapply(g, function(l) sum(l * m$b)); l <- g[[1]] - g[[2]]; s <- sqrt(sum(l * (C %*% l)))
    h <- half(l)
    keep(c("TRT mean of the visits" = e[1], "PBO mean of the visits" = e[2], "difference of the visits" = e[1] - e[2], "difference of the visits se" = s,
      "difference of the visits low" = e[1] - e[2] - h * s, "difference of the visits high" = e[1] - e[2] + h * s), 2) }
}
now <- "mixed_growth_un"; d <- data_of(now); girl <- (d$gender == "F") * 1; X <- cbind(1, girl, d$age, girl * d$age)
covariances(newton(d$y, X, d$person, factor(d$age), 2, FALSE), 2)
write.csv(do.call(rbind, early), file.path(root, "proofs.csv"), row.names = FALSE)
