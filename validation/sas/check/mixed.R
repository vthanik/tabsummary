# PROC MIXED again in R.
suppressPackageStartupMessages({library(mmrm); library(emmeans)})
options(contrasts = c("contr.sum", "contr.poly"))
tol <- 1e-5
# mmrm stops when the likelihood hardly moves. For six digits it has to go on longer.
longer <- function(...) mmrm(..., optimizer = "BFGS", optimizer_control = list(reltol = 1e-16, maxit = 2000))
d <- data_of("mixed_heights"); d$family <- factor(d$family); d$gender <- factor(d$gender); m <- lm(height ~ gender * family, d)
a <- car::Anova(m, type = 3); n <- c("gender", "family", "family*gender")
put(c("residual variance" = summary(m)$sigma^2, setNames(c(a$`F value`[2:4], a$`Pr(>F)`[2:4]), c(paste("type III F", n), paste("type III p", n)))), "car")
for (k in c("un", "cs")) {
  d <- data_of(paste0("mixed_growth_", k)); d$girl <- as.integer(d$gender == "F"); d$person <- factor(d$person); d$visit <- factor(d$age)
  m <- longer(if (k == "un") y ~ girl * age + us(visit | person) else y ~ girl * age + cs(visit | person), d, reml = FALSE)
  V <- component(m, "varcor"); b <- coef(m); s <- sqrt(diag(vcov(m))); i <- c(1, 2, 3, 4); n <- c("intercept", "girls", "age", "age*girls")
  put(setNames(c(b[i], s[i], (b / s)[c(2, 3, 4)]), c(n, paste(n, "se"), paste(n[-1], "t"))), "mmrm", tol)
  l <- -2 * as.numeric(logLik(m))
  put(c("-2 log likelihood" = l, "AIC" = l + 2 * (if (k == "un") 14 else 6)), "mmrm")
  if (k == "un") put(setNames(V[lower.tri(V, TRUE)], outer(1:4, 1:4, function(a, b) paste0("covariance ", a, b))[lower.tri(V, TRUE)]), "mmrm", tol)
  else put(c("covariance off the diagonal" = V[1, 2], "residual variance" = V[1, 1] - V[1, 2]), "mmrm", tol)
}
fev <- function(name) {
  d <- data_of(name); for (v in c("id", "visit", "race", "sex")) d[[v]] <- factor(d[[v]]); d$arm <- factor(d$arm, c("TRT", "PBO")); d
}
fit <- function(d, method, vcov) longer(fev1 ~ race + sex + arm * visit + us(visit | id), d, reml = TRUE, method = method, vcov = vcov)
means <- function(m) {
  e <- emmeans(m, "arm", by = "visit"); s <- as.data.frame(e)
  n <- paste(s$arm, s$visit)
  put(setNames(c(s$emmean, s$SE, s$lower.CL, s$upper.CL), c(paste(n, "mean"), paste(n, "se"), paste(n, "low"), paste(n, "high"))), "mmrm", tol)
  p <- as.data.frame(summary(pairs(e), infer = TRUE)); n <- paste(p$visit, "difference")
  put(setNames(c(p$estimate, p$SE, p$df, p$p.value, p$lower.CL, p$upper.CL), c(n, paste(n, "se"), paste(n, "df"), paste(n, "p"), paste(n, "low"), paste(n, "high"))), "mmrm", 1e-5)
  V <- component(m, "varcor")
  put(setNames(V[lower.tri(V, TRUE)], outer(1:4, 1:4, function(a, b) paste0("covariance ", a, b))[lower.tri(V, TRUE)]), "mmrm", 1e-5)
}
m <- fit(fev("camis_mmrm_kenward_roger"), "Kenward-Roger", "Kenward-Roger-Linear"); means(m)
e <- suppressMessages(emmeans(m, "arm")); s <- as.data.frame(e); p <- as.data.frame(summary(pairs(e), infer = TRUE))
put(c("TRT mean of the visits" = s$emmean[1], "PBO mean of the visits" = s$emmean[2], "difference of the visits" = p$estimate, "difference of the visits se" = p$SE,
  "difference of the visits low" = p$lower.CL, "difference of the visits high" = p$upper.CL), "mmrm", tol)
m <- fit(fev("mmrm_satterthwaite"), "Satterthwaite", "Asymptotic"); means(m)
a <- car::Anova(m, type = 3)
f <- function(r) a[[grep("^F", names(a), value = TRUE)[1]]][match(r, rownames(a))]
# The restricted likelihood depends on how a factor is written in numbers; SAS takes 0/1.
t <- fev("mmrm_satterthwaite"); for (v in c("race", "sex", "arm", "visit")) contrasts(t[[v]]) <- contr.treatment(nlevels(t[[v]]))
put(c("-2 log likelihood" = -2 * as.numeric(logLik(fit(t, "Satterthwaite", "Asymptotic")))), "mmrm", 1e-8)
put(c("type III F arm" = f("arm"), "type III F visit" = f("visit"), "type III F visit*arm" = f("arm:visit"), "type III F race" = f("race"), "type III F sex" = f("sex"),
  "type III p visit*arm" = a$`Pr(>F)`[rownames(a) == "arm:visit"], "type III p sex" = a$`Pr(>F)`[rownames(a) == "sex"]), "mmrm", 1e-5)
d <- fev("mmrm_structures"); contrasts(d$arm) <- contr.treatment(2, 2)
for (k in list(list("ar1", fev1 ~ arm + ar1(visit | id)), list("cs", fev1 ~ arm + cs(visit | id)), list("toeplitz", fev1 ~ arm + toep(visit | id)))) {
  m <- longer(k[[2]], d, method = "Kenward-Roger", vcov = "Kenward-Roger-Linear"); r <- df_1d(m, c(0, 1))
  put(setNames(c(r$df, r$se), paste(k[[1]], c("df", "se linear"))), "mmrm", 1e-5)
}
