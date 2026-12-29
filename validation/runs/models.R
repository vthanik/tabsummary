# The models of run_models and run_crossover again in R. Run it in this folder:
# Rscript models.R
# It writes its numbers into r_results.csv and leaves the others there.
local({
  extra <- Sys.getenv("R_LIBS_VALIDATION")
  if (nzchar(extra)) .libPaths(c(extra, .libPaths()))
})
suppressPackageStartupMessages({
  library(emmeans)
  library(survival)
})
found <- list()
example <- "run_models"
put <- function(values, package = "stats", tolerance = 1e-6) {
  values <- unlist(values)
  version <- if (package == "stats") {
    paste0("R ", getRversion(), " stats")
  } else {
    paste(package, packageVersion(package))
  }
  found[[length(found) + 1]] <<- data.frame(
    example = example, element = names(values),
    value = formatC(as.numeric(values), digits = 15, format = "g", width = 1),
    from = version, tolerance = format(tolerance)
  )
}
q <- qnorm(0.975)
line <- function(name, estimate, low, high, p = NULL, se = NULL) {
  c(
    setNames(c(estimate, low, high), paste0(name, c("", " low", " high"))),
    if (!is.null(p)) setNames(p, paste(name, "p")),
    if (!is.null(se)) setNames(se, paste(name, "se"))
  )
}
wald <- function(name, b, s) line(name, b, b - q * s, b + q * s, 2 * pnorm(-abs(b / s)), s)
ratio <- function(name, b, s) line(name, exp(b), exp(b - q * s), exp(b + q * s))
arms <- c("Placebo", "Low", "High")
pairs_of <- list(c("Low", "Placebo"), c("High", "Placebo"), c("Low", "High"), c("High", "Low"))
# Differences of the adjusted means in both directions; the package shows one of them.
differences <- function(e, start, ratios = FALSE, by = NULL, ...) {
  for (k in pairs_of) {
    weights <- list(as.numeric(arms == k[1]) - as.numeric(arms == k[2]))
    d <- as.data.frame(summary(contrast(e, weights, by = by), infer = TRUE, ...))
    names(d)[names(d) %in% c("asymp.LCL", "lower.CL")] <- "low"
    names(d)[names(d) %in% c("asymp.UCL", "upper.CL")] <- "high"
    for (i in seq_len(nrow(d))) {
      at <- if (is.null(by)) "" else paste0(d[[by]][i], " ")
      name <- paste0(start, ": ", at, k[1], " - ", k[2])
      x <- unlist(d[i, c("estimate", "low", "high")])
      if (ratios) x <- exp(x)
      put(line(name, x[1], x[2], x[3], d$p.value[i], if (!ratios) d$SE[i]), "emmeans", 1e-5)
    }
  }
}
means_of <- function(e, start, by = NULL, ...) {
  d <- as.data.frame(summary(e, infer = c(TRUE, FALSE), ...))
  est <- intersect(names(d), c("emmean", "prob", "rate", "response"))
  names(d)[names(d) %in% c("asymp.LCL", "lower.CL")] <- "low"
  names(d)[names(d) %in% c("asymp.UCL", "upper.CL")] <- "high"
  for (i in seq_len(nrow(d))) {
    at <- if (is.null(by)) "" else paste0(d[[by]][i], " ")
    put(line(paste0(start, ": ", at, d$arm[i]), d[[est]][i], d$low[i], d$high[i], se = d$SE[i]), "emmeans", 1e-5)
  }
}
tests <- function(start, statistic, p, names, package = "car", tolerance = 1e-5) {
  put(setNames(c(statistic, p), c(paste0(start, ": test ", names), paste0(start, ": test ", names, " p"))), package, tolerance)
}
sum_to_0 <- function(...) {
  names <- c(...)
  setNames(rep(list("contr.sum"), length(names)), names)
}

d <- read.csv("examples/run_models/data.csv")
d$arm <- factor(arms[d$trt], arms)
d$site <- factor(d$site)
d$sex <- factor(d$sex)
d$years <- d$days / 365.25

# Analysis of covariance
for (v in c(8, 16, 24)) {
  d$change <- d[[paste0("chg", v)]]
  m <- lm(change ~ arm + base + site, d)
  e <- emmeans(m, "arm")
  s <- as.data.frame(e)
  for (i in 1:3) {
    put(line(paste("ancova:", v, arms[i]), s$emmean[i], s$lower.CL[i], s$upper.CL[i], se = s$SE[i]), "emmeans")
  }
  observed <- as.data.frame(emmeans(m, "arm", weights = "proportional"))
  put(setNames(observed$emmean, paste("ancova observed:", v, arms)), "emmeans")
  for (k in pairs_of) {
    weights <- list(as.numeric(arms == k[1]) - as.numeric(arms == k[2]))
    x <- as.data.frame(summary(contrast(e, weights), infer = TRUE))
    name <- paste0("ancova: ", v, " ", k[1], " - ", k[2])
    put(line(name, x$estimate, x$lower.CL, x$upper.CL, x$p.value, x$SE), "emmeans")
    all <- ptukey(sqrt(2) * abs(x$t.ratio), 3, x$df, lower.tail = FALSE)
    put(setNames(all, paste0("ancova tukey: ", v, " ", k[1], " - ", k[2], " p")), tolerance = 1e-5)
  }
  exact <- mvtnorm::GenzBretz(maxpts = 5e6, abseps = 1e-8)
  set.seed(1)
  x <- as.data.frame(summary(contrast(e, "trt.vs.ctrl", ref = 1), adjust = "mvt", algorithm = exact))
  put(setNames(x$p.value, paste0("ancova dunnett: ", v, " ", arms[2:3], " - Placebo p")), "emmeans", 1e-4)
}
a <- car::Anova(lm(change ~ arm + base + site, d, contrasts = sum_to_0("arm", "site")), type = 3)
k <- c("arm", "base", "site")
tests("ancova 24", a[k, "F value"], a[k, "Pr(>F)"], k)
put(setNames(a[k, "Sum Sq"], paste("linear: sum of squares", k)), "car")
s <- summary(m)
f <- s$fstatistic
put(c("linear: R-square" = s$r.squared, "linear: root MSE" = s$sigma, "linear: F" = f[[1]],
  "linear: F p" = pf(f[[1]], f[[2]], f[[3]], lower.tail = FALSE)))
two <- droplevels(d[d$arm != "High", ])
x <- as.data.frame(summary(contrast(emmeans(lm(change ~ arm + base + site, two), "arm"), list(c(-1, 1))), infer = TRUE))
put(line("ancova pairs: Low - Placebo", x$estimate, x$lower.CL, x$upper.CL, x$p.value, x$SE), "emmeans")
m <- lm(change ~ arm * sex + base + age, d, contrasts = sum_to_0("arm", "sex"))
a <- car::Anova(m, type = 3)
k <- c("arm", "sex", "arm:sex", "base", "age")
tests("interaction", a[k, "F value"], a[k, "Pr(>F)"], sub(":", "*", k))
e <- suppressMessages(emmeans(m, "arm"))
means_of(e, "interaction mean")
differences(e, "interaction difference")
m <- lm(change ~ base + age, d)
put(setNames(car::vif(m), c("linear: vif base", "linear: vif age")), "car")
put(c("linear: adjusted R-square" = summary(m)$adj.r.squared))

# Plain groups
m <- lm(change ~ arm, d)
e <- emmeans(m, "arm")
f <- anova(m)
put(c("groups: F" = f[1, 4], "groups: F p" = f[1, 5]))
for (k in pairs_of) {
  x <- as.data.frame(contrast(e, list(as.numeric(arms == k[1]) - as.numeric(arms == k[2]))))
  put(setNames(ptukey(sqrt(2) * abs(x$t.ratio), 3, x$df, lower.tail = FALSE), paste0("groups tukey: ", k[1], " - ", k[2], " p")), tolerance = 1e-5)
}
set.seed(1)
x <- as.data.frame(summary(contrast(e, "trt.vs.ctrl", ref = 1), adjust = "mvt", algorithm = exact))
put(setNames(x$p.value, paste0("groups dunnett: ", arms[2:3], " - Placebo p")), "emmeans", 1e-4)
for (k in arms[2:3]) {
  w <- wilcox.test(d$severity[d$arm == k], d$severity[d$arm == "Placebo"], exact = FALSE, correct = FALSE)
  put(setNames(w$p.value, paste0("severity: ", k, " - Placebo wilcoxon p")))
}

# Logistic
tight <- glm.control(epsilon = 1e-14, maxit = 100)
all_terms <- function(m, start, ratios = "ratio", V = vcov(m), package = "stats", sign = 1) {
  b <- sign * coef(m)
  s <- sqrt(diag(V))
  for (k in c(armLow = "Low - Placebo", armHigh = "High - Placebo", age = "age", sexM = "M - F") |> as.list() |> (\(x) Map(c, names(x), x))()) {
    if (!k[1] %in% names(b)) next
    put(wald(paste0(start, ": ", k[2]), b[[k[1]]], s[[k[1]]]), package, 1e-5)
    if (!is.null(ratios)) put(ratio(paste0(start, " ", ratios, ": ", k[2]), b[[k[1]]], s[[k[1]]]), package, 1e-5)
  }
}
type3 <- function(b, V, start, package = "stats") {
  for (k in list(c("arm", "armLow", "armHigh"), c("age", "age"), c("sex", "sexM"))) {
    i <- k[-1]
    if (!all(i %in% names(b))) next
    x <- sum(b[i] * solve(V[i, i, drop = FALSE], b[i]))
    tests(start, x, pchisq(x, length(i), lower.tail = FALSE), k[1], package)
  }
}
m <- glm(stopped ~ arm + age + sex, binomial, d, control = tight)
all_terms(m, "logistic")
type3(coef(m), vcov(m), "logistic")
e <- emmeans(m, "arm")
means_of(e, "logistic mean", type = "response")
differences(e, "logistic difference", TRUE)
means_of(emmeans(m, "arm", weights = "proportional"), "logistic observed mean", type = "response")
empty <- glm(stopped ~ 1, binomial, d, control = tight)
change <- deviance(empty) - deviance(m)
put(c("logistic: AIC" = AIC(m), "logistic: SC" = BIC(m), "logistic: likelihood ratio" = change,
  "logistic: R-square" = 1 - exp(-change / nrow(d))))
put(c("logistic: c" = as.numeric(pROC::auc(pROC::roc(d$stopped, fitted(m), direction = "<", quiet = TRUE)))), "pROC")
for (one in list(stopped ~ arm, stopped ~ age, stopped ~ sex)) {
  x <- glm(one, binomial, d, control = tight)
  b <- coef(x)
  s <- sqrt(diag(vcov(x)))
  for (k in list(c("armLow", "Low - Placebo"), c("armHigh", "High - Placebo"), c("age", "age"), c("sexM", "M - F"))) {
    if (!k[1] %in% names(b)) next
    z <- wald("x", b[[k[1]]], s[[k[1]]])
    put(setNames(c(exp(z[1:3]), z[[4]]), paste0("logistic alone: ", k[2], c("", " low", " high", " p"))), tolerance = 1e-5)
  }
}
x <- suppressMessages(confint(m, level = 0.95))
for (k in list(c("armLow", "Low - Placebo"), c("armHigh", "High - Placebo"), c("age", "age"), c("sexM", "M - F"))) {
  put(line(paste("logistic profile:", k[2]), exp(coef(m)[[k[1]]]), exp(x[k[1], 1]), exp(x[k[1], 2])), tolerance = 1e-4)
}
m <- glm(stopped ~ arm * sex + age, binomial, d, control = tight, contrasts = sum_to_0("arm", "sex"))
a <- car::Anova(m, type = 3, test.statistic = "Wald")
k <- c("arm", "sex", "arm:sex", "age")
tests("logistic interaction", a[k, "Chisq"], a[k, "Pr(>Chisq)"], sub(":", "*", k))

# Ordered categories. clm takes the errors from the observed information, PROC LOGISTIC
# and this package from the expected one, which stands here from its definition.
m <- ordinal::clm(factor(severity) ~ arm + age + sex, data = d, control = ordinal::clm.control(gradTol = 1e-10))
X <- model.matrix(~ arm + age + sex, d)[, -1]
shares <- function(p) {
  e <- outer(-drop(X %*% p[-(1:3)]), p[1:3], "+")
  as.vector(cbind(plogis(e), 1) - cbind(0, plogis(e)))
}
J <- numDeriv::jacobian(shares, coef(m))
V <- solve(t(J) %*% (J / shares(coef(m))))
dimnames(V) <- dimnames(vcov(m))
all_terms(m, "ordinal", V = V, package = "ordinal")
type3(coef(m), V, "ordinal", "ordinal")
for (k in pairs_of) {
  w <- c(0, 0, 0, (k[1] == "Low") - (k[2] == "Low"), (k[1] == "High") - (k[2] == "High"), 0, 0)
  b <- sum(w * coef(m))
  e <- sqrt(drop(w %*% V %*% w))
  put(c(ratio(paste0("ordinal difference: ", k[1], " - ", k[2]), b, e),
    setNames(2 * pnorm(-abs(b / e)), paste0("ordinal difference: ", k[1], " - ", k[2], " p"))), "ordinal", 1e-5)
}

# Cox. What survival calls "exact" is "discrete" in SAS and here. The exact method of SAS
# is not in survival. In whole months there are many ties.
sharp <- coxph.control(eps = 1e-10, toler.chol = 1e-12, iter.max = 60)
d$months <- ceiling(d$days / 30.4375)
for (way in c("efron", "breslow", "discrete", "months discrete")) {
  time <- if (startsWith(way, "months")) d$months else d$days
  ties <- if (endsWith(way, "discrete")) "exact" else way
  m <- coxph(Surv(time, stopped) ~ arm + age + sex, d, ties = ties, control = sharp)
  start <- paste("cox", way)
  all_terms(m, start, package = "survival")
  type3(coef(m), vcov(m), start, "survival")
  differences(emmeans(m, "arm"), paste(start, "difference"), TRUE)
}
m <- coxph(Surv(days, stopped) ~ arm + age + strata(sex), d, control = sharp)
all_terms(m, "cox strata", package = "survival")

m <- coxph(Surv(days, stopped) ~ arm + age + sex, d, control = sharp)
for (k in list(c("armLow", "Low - Placebo"), c("armHigh", "High - Placebo"), c("age", "age"), c("sexM", "M - F"))) {
  # The limit is where twice the log likelihood falls by 3.84.
  x <- model.matrix(m)
  y <- Surv(d$days, d$stopped)
  use <- !is.na(d$days)
  i <- match(k[1], colnames(x))
  fall <- function(b) {
    z <- coxph(y[use] ~ x[, -i] + offset(b * x[, i]), control = sharp)
    2 * (m$loglik[2] - z$loglik[2]) - qchisq(0.95, 1)
  }
  b <- coef(m)[[i]]
  far <- 5 * sqrt(vcov(m)[i, i])
  limit <- function(...) uniroot(fall, c(...), tol = 1e-10)$root
  put(line(paste("cox profile:", k[2]), exp(b), exp(limit(b - far, b)), exp(limit(b, b + far))), "survival", 1e-5)
}

# Counts
known <- d[!is.na(d$years), ]
count <- function(m, start, V = vcov(m)) {
  package <- if (inherits(m, "negbin")) "MASS" else "stats"
  all_terms(m, start, NULL, V, package)
  type3(coef(m), V, start, package)
  e <- emmeans(m, "arm", offset = 0, vcov. = V)
  means_of(e, paste(start, "mean"), type = "response")
  differences(e, paste(start, "difference"), TRUE)
}
m <- glm(events ~ arm + age + sex + offset(log(years)), poisson, known, control = tight)
count(m, "poisson")
count(m, "poisson pearson", vcov(m) * sum(residuals(m, "pearson")^2) / df.residual(m))
count(m, "poisson deviance", vcov(m) * deviance(m) / df.residual(m))
means_of(emmeans(m, "arm", offset = 0, weights = "proportional"), "poisson observed mean", type = "response")
m <- MASS::glm.nb(events ~ arm + age + sex + offset(log(years)), known, control = glm.control(1e-12, 200))
# SAS takes the errors from the whole likelihood, the dispersion included; glm.nb does not.
X <- model.matrix(m)
like <- function(p) sum(dnbinom(known$events, 1 / p[6], mu = exp(drop(X %*% p[1:5]) + log(known$years)), log = TRUE))
V <- solve(-numDeriv::hessian(like, c(coef(m), 1 / m$theta)))[1:5, 1:5]
dimnames(V) <- dimnames(vcov(m))
count(m, "negative binomial", V)
means_of(emmeans(m, "arm", offset = 0, vcov. = V, weights = "proportional"), "negative binomial observed mean", type = "response")

# Repeated visits
long <- reshape(d[c("id", "arm", "sex", "age", "site", "base", "days", "chg8", "chg16", "chg24")],
  direction = "long", varying = c("chg8", "chg16", "chg24"), v.names = "chg", timevar = "visit", times = c(8, 16, 24), idvar = "id")
long <- long[!is.na(long$chg) & long$visit * 7 <= long$days + 28, ]
long <- long[!is.na(long$chg), ]
long$visit <- factor(long$visit)
long$id <- factor(long$id)
for (how in c("Kenward-Roger", "Satterthwaite", "Between-Within")) {
  m <- mmrm::mmrm(chg ~ arm * visit + base * visit + site + us(visit | id), long,
    control = mmrm::mmrm_control(method = how, optimizer = "nlminb",
      vcov = if (how == "Kenward-Roger") "Kenward-Roger-Linear" else NULL))
  e <- emmeans(m, ~ arm | visit)
  start <- paste("mmrm", tolower(how))
  a <- car::Anova(m, type = 3)
  tests(start, a[[3]], a[[4]], sub("visit:base", "base*visit", sub(":visit", "*visit", rownames(a))), "mmrm")
  means_of(e, paste(start, "mean"), "visit")
  differences(e, paste(start, "difference"), by = "visit")
}

# Exact limits of a rate, posterior of a proportion, correlations
for (k in arms) {
  one <- d[d$arm == k, ]
  x <- sum(one$stopped)
  n <- nrow(one)
  t <- poisson.test(x, sum(one$years, na.rm = TRUE))
  put(line(paste("rate", k), t$estimate, t$conf.int[1], t$conf.int[2]))
  put(line(paste("posterior", k), (x + 1) / (n + 2), qbeta(0.025, x + 1, n - x + 1), qbeta(0.975, x + 1, n - x + 1)))
  put(setNames(pbeta(0.5, x + 1, n - x + 1, lower.tail = FALSE), paste("posterior", k, "above")))
}
for (k in list(c("base", "age"), c("base", "chg24"), c("age", "chg24"))) {
  t <- cor.test(d[[k[1]]], d[[k[2]]])
  # SAS takes the bias r / 2 (n - 1) from the z of Fisher; cor.test does not.
  z <- atanh(t$estimate) - t$estimate / 2 / (t$parameter + 1) + c(-q, q) / sqrt(t$parameter - 1)
  put(line(paste("pearson:", k[1], "and", k[2]), t$estimate, tanh(z[1]), tanh(z[2]), t$p.value))
  put(setNames(cor(d[[k[1]]], d[[k[2]]], method = "spearman", use = "complete.obs"), paste("spearman:", k[1], "and", k[2])))
}

example <- "run_crossover"
d <- read.csv("examples/run_crossover/data.csv", stringsAsFactors = TRUE)
d$PERIOD <- factor(d$PERIOD)
for (v in c("AUC", "CMAX")) {
  m <- lm(log(d[[v]]) ~ SUBJECT + PERIOD + TREATMENT, d)
  x <- as.data.frame(summary(emmeans(m, "TREATMENT"), level = 0.9))
  for (i in 1:2) put(line(paste0(v, " mean: ", x$TREATMENT[i]), exp(x$emmean[i]), exp(x$lower.CL[i]), exp(x$upper.CL[i])), "emmeans")
  x <- summary(m)$coefficients["TREATMENTTest", ]
  s <- qt(0.95, m$df.residual) * x[[2]]
  put(line(paste0(v, " difference: Test - Reference"), exp(x[[1]]), exp(x[[1]] - s), exp(x[[1]] + s), x[[4]]))
}
out <- do.call(rbind, found)
# Each difference once, in the direction of our table.
tukey <- grepl("tukey", out$element)
twice <- ifelse(tukey, grepl("Low - High", out$element), grepl("High - Low", out$element))
out <- out[!twice & !grepl("^ancova: .*Low - High", out$element), ]
stopifnot(!anyDuplicated(out[c("example", "element")]))
old <- read.csv("r_results.csv", colClasses = "character")
out <- rbind(old[!old$example %in% out$example, ], out)
write.csv(out, "r_results.csv", row.names = FALSE)
cat(nrow(out), "numbers\n")
