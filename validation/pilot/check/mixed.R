# Table 14-3.11, the model of repeated visits, with mmrm. It must go on longer than it
# does by itself, to be right in six digits.
suppressPackageStartupMessages({library(mmrm); library(emmeans)})
options(contrasts = c("contr.sum", "contr.poly"))
d <- data_of("pilot_adas_mmrm")
for (v in c("USUBJID", "SITEGR1")) d[[v]] <- factor(d[[v]])
d$arm <- factor(d$arm, c("placebo", "low", "high"))
d$visit <- factor(d$AVISITN)
# SAS and we use the first order of the correction, which mmrm calls "Linear".
longer <- function(d) mmrm(
  CHG ~ arm * visit + SITEGR1 + BASE * visit + us(visit | USUBJID), d,
  method = "Kenward-Roger", vcov = "Kenward-Roger-Linear", optimizer = "BFGS",
  optimizer_control = list(reltol = 1e-16, maxit = 2000)
)
# The likelihood of REML has a constant that depends on how the groups are written as
# columns. SAS writes them as 0 and 1. The tests of type 3 need columns that sum to 0.
t <- d
for (v in c("arm", "visit", "SITEGR1")) contrasts(t[[v]]) <- contr.treatment(nlevels(t[[v]]))
m <- longer(t)
l <- -2 * as.numeric(logLik(m))
put(c("-2 log likelihood" = l, "AIC" = AIC(m), "BIC" = BIC(m)), "mmrm")
plain <- logLik(lm(CHG ~ arm * visit + SITEGR1 + BASE * visit, t), REML = TRUE)
m <- longer(d)
V <- m$cov
put(setNames(V[lower.tri(V, TRUE)], outer(1:3, 1:3, function(a, b) paste0("covariance ", a, b))[lower.tri(V, TRUE)]), "mmrm", 1e-5)
put(c("test of the covariance" = -2 * as.numeric(plain) - l, "test of the covariance p" = pchisq(-2 * as.numeric(plain) - l, 5, lower.tail = FALSE)), "mmrm", 1e-5)
g <- suppressMessages(emmeans(m, ~arm, data = d))
s <- summary(g, infer = TRUE)
for (i in 1:3) {
  put(setNames(c(s$emmean[i], s$SE[i], s$t.ratio[i], s$p.value[i], s$lower.CL[i], s$upper.CL[i]),
    paste0(s$arm[i], " mean", c("", " se", " t", " p", " low", " high"))), "mmrm", 1e-5)
}
s <- summary(pairs(g, adjust = "none"), infer = TRUE)
for (i in 1:3) {
  put(setNames(c(s$estimate[i], s$SE[i], s$t.ratio[i], s$p.value[i], s$lower.CL[i], s$upper.CL[i]),
    paste0(gsub("[()]", "", s$contrast[i]), c("", " se", " t", " p", " low", " high"))), "mmrm", 1e-5)
}
a <- car::Anova(m, type = 3, test.statistic = "F")
n <- c("arm" = "arm", "SITEGR1" = "site", "visit" = "visit", "arm:visit" = "arm*visit", "BASE" = "baseline", "visit:BASE" = "baseline*visit")
for (k in intersect(rownames(a), names(n))) {
  put(setNames(unlist(a[k, ]), paste("type III", c("df", "df2", "F", "p"), n[[k]])), "mmrm", 1e-5)
}
