# PROC LOGISTIC again in R.
suppressPackageStartupMessages(library(survival))
q <- qnorm(.975)
lines <- function(m, names, chi = TRUE, tolerance = 1e-5, package = "stats") {
  b <- coef(m); s <- sqrt(diag(vcov(m)))
  for (i in seq_along(names)) { z <- b[[i]] / s[[i]]
    put(setNames(c(b[[i]], s[[i]], z^2, 2 * pnorm(-abs(z))), paste0(names[i], c("", " se", " chi-square", " p"))), package, tolerance) }
}
tight <- glm.control(epsilon = 1e-14, maxit = 100)
d <- data_of("logistic_ingots"); lines(glm(cbind(events, n - events) ~ heat * soak, binomial, d, control = tight), c("intercept", "heat", "soak", "heat*soak"))
d <- data_of("logistic_neuralgia"); d$treatment <- relevel(factor(d$treatment), "P"); d$sex <- relevel(factor(d$sex), "M")
m <- glm(pain == "No" ~ treatment + sex + age, binomial, d, control = tight); b <- coef(m); V <- vcov(m); s <- sqrt(diag(V)); z <- b / s
put(setNames(c(b[1], s[1], 2 * pnorm(-abs(z[1])), b[5], s[5]), c("intercept", "intercept se", "intercept p", "age", "age se")), tolerance = 1e-5)
for (i in 2:4) put(setNames(c(b[i], s[i], z[i]^2, 2 * pnorm(-abs(z[i]))), paste0(c("", "A - P", "B - P", "F - M")[i], c("", " se", " chi-square", " p"))), tolerance = 1e-5)
x <- sum(b[2:3] * solve(V[2:3, 2:3], b[2:3]))
put(c("type III chi-square treatment" = x, "type III p treatment" = pchisq(x, 2, lower.tail = FALSE), "type III chi-square sex" = z[[4]]^2, "type III p sex" = 2 * pnorm(-abs(z[[4]])),
  "type III chi-square age" = z[[5]]^2, "type III p age" = 2 * pnorm(-abs(z[[5]]))), tolerance = 1e-5)
ratio <- function(k, name) { e <- sum(k * b); s <- sqrt(sum(k * (V %*% k))); put(setNames(exp(c(e, e - q * s, e + q * s)), paste0(name, c("", " low", " high"))), tolerance = 1e-5) }
ratio(c(0, 1, 0, 0, 0), "A / P"); ratio(c(0, 0, 1, 0, 0), "B / P"); ratio(c(0, 1, -1, 0, 0), "A / B"); ratio(c(0, 0, 0, 1, 0), "F / M"); ratio(c(0, 0, 0, 0, 1), "age ratio")
d <- data_of("logistic_cheese"); d$additive <- relevel(factor(d$additive), "4"); d$taste <- ordered(d$taste)
source(file.path(root, "check", "ordered.R"), local = TRUE); i <- 9:11
m <- ordinal::clm(taste ~ additive, data = d[d$count > 0, ], weights = count, control = ordinal::clm.control(gradTol = 1e-10)); b <- coef(m)
# clm writes the model as intercept minus effect, SAS as intercept plus effect.
put(c(setNames(c(b[1:8], -b[i]), c(paste("intercept", 1:8), paste("additive", 1:3))), "-2 log likelihood" = -2 * as.numeric(logLik(m))), "ordinal", 1e-5)
# PROC LOGISTIC takes the errors from the expected information, clm from the observed one.
m <- ordered_steps(xtabs(count ~ factor(additive, 1:4) + taste, d), rbind(diag(3), 0), 12); b <- m$b; s <- sqrt(diag(m$V))
put(setNames(c(s, (b / s)[i]^2), c(paste("intercept", 1:8, "se"), paste("additive", 1:3, "se"), paste("additive", 1:3, "chi-square"))), tolerance = 1e-5)
put(c("type III chi-square additive" = sum(b[i] * solve(m$V[i, i], b[i])), "proportional odds chi-square" = m$score, "proportional odds p" = pchisq(m$score, m$df, lower.tail = FALSE)), tolerance = 1e-5)
suppressPackageStartupMessages(library(pROC))
d <- data_of("logistic_roc"); r <- lapply(c("albumin", "protein", "score"), function(v) roc(d$outcome, d[[v]], direction = "<", quiet = TRUE)); names(r) <- c("albumin", "protein", "score")
for (n in names(r)) { a <- as.numeric(auc(r[[n]])); s <- sqrt(var(r[[n]])); put(setNames(c(a, s, a - q * s, a + q * s), paste(n, c("area", "area se", "area low", "area high"))), "pROC") }
for (n in c("albumin", "protein")) {
  e <- as.numeric(auc(r[[n]]) - auc(r$score)); s <- sqrt(var(r[[n]]) + var(r$score) - 2 * cov(r[[n]], r$score))
  put(setNames(c(e, s, e - q * s, e + q * s, (e / s)^2, 2 * pnorm(-abs(e / s))), paste0(n, " - score", c("", " se", " low", " high", " chi-square", " p"))), "pROC")
  m <- glm((outcome == 0) ~ d[[n]], binomial, d, control = tight); put(setNames(summary(m)$coefficients[2, 1:2], paste(n, c("slope", "slope se"))), tolerance = 1e-5)
}
d <- data_of("logistic_pairs"); m <- clogit(outcome ~ gall + strata(pair), d, method = "exact"); s <- summary(m)
b <- coef(m)[[1]]; e <- sqrt(vcov(m)[1])
put(c("gall" = b, "gall se" = e, "gall wald chi-square" = (b / e)^2, "gall wald p" = 2 * pnorm(-abs(b / e)), "score chi-square" = s$sctest[[1]], "score p" = s$sctest[[3]],
  "likelihood ratio chi-square" = s$logtest[[1]], "likelihood ratio p" = s$logtest[[3]], "gall ratio" = exp(b), "gall ratio low" = exp(b - q * e), "gall ratio high" = exp(b + q * e)), "survival", 1e-5)
w <- reshape(d[c("pair", "outcome", "gall")], idvar = "pair", timevar = "outcome", direction = "wide"); up <- sum(w$gall.1 > w$gall.0); dn <- sum(w$gall.1 < w$gall.0)
t <- binom.test(up, up + dn); odds <- function(p) p / (1 - p)
put(c("exact p" = t$p.value, "mid-p" = t$p.value - .5 * dbinom(up, up + dn, .5), "exact ratio low" = odds(t$conf.int[1]), "exact ratio high" = odds(t$conf.int[2])))
