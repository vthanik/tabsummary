# Expected values for tests/core/test_table_model.py, from R.
# Run from the root of the repository: Rscript validation/derive/model_tables.R
# Data: validation/data, and the tables of the public CDISC pilot study, which stay
# outside of this repository (set PILOT to their folder).
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
suppressPackageStartupMessages({
  library(survival)
  library(emmeans)
  library(mmrm)
})

rows <- list()
add <- function(test, element, value, source, tolerance = 1e-6) {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value))),
    tolerance = tolerance, source = source,
    citation = "R script validation/derive/model_tables.R"
  )
}
# One row of the table for each coefficient: names is c(coefficient = "column level")
effects <- function(test, fit, names, source, ratio = TRUE, step = 1, ...) {
  b <- if (inherits(fit, "mmrm")) component(fit, "beta_est") else coef(fit)
  v <- as.matrix(vcov(fit))
  for (one in names(names)) {
    k <- if (one %in% names(step)) step[[one]] else 1
    est <- k * b[[one]]
    se <- k * sqrt(v[one, one])
    df <- if (inherits(fit, "lm") && !inherits(fit, "glm")) fit$df.residual else Inf
    q <- qt(.975, df)
    f <- if (ratio) exp else identity
    t <- paste(test, names[[one]])
    add(t, "estimate", f(est), source, ...)
    add(t, "conf_low", f(est - q * se), source, ...)
    add(t, "conf_high", f(est + q * se), source, ...)
    add(t, "p_value", 2 * pt(-abs(est / se), df), source, ...)
  }
}
fits <- function(test, fit, source, ...) {
  add(paste(test, "fit"), "log_likelihood", logLik(fit), source, ...)
  add(paste(test, "fit"), "aic", AIC(fit), source, ...)
  add(paste(test, "fit"), "bic", BIC(fit), source, ...)
}
tight <- glm.control(epsilon = 1e-14, maxit = 100)

# ---- birth weight: logistic, each alone, an interaction, a missing value ----
birth <- read.csv("validation/data/models_birth.csv")
birth$race <- relevel(factor(birth$race), "white")
birth$smoke <- factor(birth$smoke, levels = c("no", "yes"))
all <- c(
  age = "age", raceblack = "race black", raceother = "race other",
  smokeyes = "smoke yes"
)
fit <- glm(low ~ age + race + smoke, binomial, birth, control = tight)
effects("birth", fit, all, "stats::glm", step = c(age = 5))
fits("birth", fit, "stats::glm")
tests <- car::Anova(fit, type = 3, test.statistic = "Wald")
lr <- car::Anova(fit, type = 3, test.statistic = "LR")
for (x in c("age", "race", "smoke")) {
  add(paste("birth", x), "test", tests[x, "Pr(>Chisq)"], "car::Anova")
  add(paste("birth", x), "lr test", lr[x, "Pr(>Chisq)"], "car::Anova")
}
for (x in c("age", "race", "smoke")) {
  one <- glm(reformulate(x, "low"), binomial, birth, control = tight)
  effects("birth alone", one, all[startsWith(names(all), x)], "stats::glm",
    step = c(age = 5)
  )
}
m <- as.data.frame(confint(emmeans(fit, "race", type = "response", level = .95)))
for (i in 1:3) {
  t <- paste("birth mean", m$race[i])
  add(t, "estimate", m$prob[i], "emmeans")
  add(t, "conf_low", m$asymp.LCL[i], "emmeans")
  add(t, "conf_high", m$asymp.UCL[i], "emmeans")
}
gone <- birth
gone$age[seq(1, 189, 10)] <- NA
effects("birth missing", glm(low ~ age + race + smoke, binomial, gone,
  control = tight
), all, "stats::glm")
both <- glm(low ~ race * smoke + age, binomial, birth, control = tight)
effects("birth interaction", both, c(
  raceblack = "race black", raceother = "race other", smokeyes = "smoke yes",
  "raceblack:smokeyes" = "race*smoke black*yes",
  "raceother:smokeyes" = "race*smoke other*yes", age = "age"
), "stats::glm")

# ---- lung cancer: Cox, with strata ----
lung <- read.csv("validation/data/lung.csv")
lung$sex <- factor(lung$sex, levels = c(1, 2), labels = c("Men", "Women"))
control <- coxph.control(eps = 1e-12, iter.max = 100, toler.chol = 1e-13)
names <- c(sexWomen = "sex Women", age = "age")
fit <- coxph(Surv(time, event) ~ sex + age, lung, control = control)
effects("lung", fit, names, "survival::coxph", step = c(age = 10))
add("lung fit", "log_likelihood", fit$loglik[2], "survival::coxph")
add("lung fit", "aic", AIC(fit), "survival::coxph")
effects(
  "lung strata",
  coxph(Surv(time, event) ~ sex + age + strata(ecog), lung, control = control),
  names, "survival::coxph"
)

# ---- numbers of claims: Poisson, and events in time: negative binomial ----
cars <- read.csv("validation/data/models_insure.csv")
cars$car <- factor(cars$car, levels = c("small", "medium", "large"))
fit <- glm(c ~ car + age + offset(log(n)), poisson, cars, control = tight)
effects("insure", fit, c(
  carmedium = "car medium", carlarge = "car large", age = "age"
), "stats::glm")
fits("insure", fit, "stats::glm")

# ---- wine: proportional odds ----
wine <- read.csv("validation/data/models_wine.csv")
wine$rating <- factor(wine$rating, ordered = TRUE)
wine$temp <- factor(wine$temp)
wine$contact <- factor(wine$contact)
# Not MASS::polr: its standard errors come from an approximate second derivative.
fit <- ordinal::clm(rating ~ temp + contact, data = wine,
  control = ordinal::clm.control(gradTol = 1e-12)
)
effects("wine", fit, c(tempwarm = "temp warm", contactyes = "contact yes"),
  "ordinal::clm"
)

# ---- ADAS-Cog: analysis of covariance and a mixed model for repeated measures ----
adas <- read.csv("validation/data/models_adas_week24.csv")
adas$arm <- factor(adas$arm, levels = c("Placebo", "Low", "High"))
fit <- lm(change ~ arm + base, adas)
effects("adas", fit, c(armLow = "arm Low", armHigh = "arm High", base = "base"),
  "stats::lm",
  ratio = FALSE
)
fits("adas", fit, "stats::lm")
m <- as.data.frame(emmeans(fit, "arm"))
for (i in 1:3) {
  t <- paste("adas mean", m$arm[i])
  add(t, "estimate", m$emmean[i], "emmeans")
  add(t, "conf_low", m$lower.CL[i], "emmeans")
  add(t, "conf_high", m$upper.CL[i], "emmeans")
}
visits <- read.csv("validation/data/models_adas_visits.csv")
visits$arm <- factor(visits$arm, levels = c("Placebo", "Low", "High"))
visits$visit <- factor(visits$visit)
visits$id <- factor(visits$id)
for (how in c("us", "toep")) {
  form <- as.formula(paste0("change ~ arm * visit + base + ", how, "(visit | id)"))
  # The linear form is the one of SAS. mmrm stops a little before the top.
  fit <- mmrm(form, visits, method = "Kenward-Roger", vcov = "Kenward-Roger-Linear")
  name <- paste("visits", how)
  means <- emmeans(fit, ~ arm | visit)
  a <- as.data.frame(means)
  d <- as.data.frame(confint(contrast(means, "trt.vs.ctrl", ref = 1), adjust = "none"))
  p <- as.data.frame(test(contrast(means, "trt.vs.ctrl", ref = 1), adjust = "none"))
  for (i in seq_len(nrow(a))) {
    t <- paste(name, "mean", a$visit[i], a$arm[i])
    add(t, "estimate", a$emmean[i], "mmrm and emmeans", 3e-4)
    add(t, "conf_low", a$lower.CL[i], "mmrm and emmeans", 3e-4)
    add(t, "conf_high", a$upper.CL[i], "mmrm and emmeans", 3e-4)
  }
  for (i in seq_len(nrow(d))) {
    arm <- sub(" - Placebo", "", d$contrast[i])
    t <- paste(name, d$visit[i], arm)
    add(t, "estimate", d$estimate[i], "mmrm and emmeans", 3e-4)
    add(t, "conf_low", d$lower.CL[i], "mmrm and emmeans", 3e-4)
    add(t, "conf_high", d$upper.CL[i], "mmrm and emmeans", 3e-4)
    add(t, "p_value", p$p.value[i], "mmrm and emmeans", 3e-4)
  }
}

# ---- who stopped the pilot study early ----
folder <- Sys.getenv("PILOT")
stopifnot("Set PILOT to the folder with adsl.xpt" = folder != "")
adsl <- as.data.frame(haven::read_xpt(file.path(folder, "adsl.xpt")))
adsl <- adsl[adsl$SAFFL == "Y", ]
adsl$stopped <- adsl$DISCONFL == "Y"
adsl$SEX <- factor(adsl$SEX)
adsl$arm <- relevel(factor(sub("Xanomeline ", "", adsl$TRT01A)), "Placebo")
all <- c(
  AGE = "AGE", SEXM = "SEX M", "armLow Dose" = "TRT01A Low Dose",
  "armHigh Dose" = "TRT01A High Dose"
)
fit <- glm(stopped ~ AGE + SEX + arm, binomial, adsl, control = tight)
effects("stopped", fit, all, "stats::glm", step = c(AGE = 10))
fits("stopped", fit, "stats::glm")
for (x in c("AGE", "SEX", "arm")) {
  one <- glm(reformulate(x, "stopped"), binomial, adsl, control = tight)
  effects("stopped alone", one, all[startsWith(names(all), x)], "stats::glm",
    step = c(AGE = 10)
  )
}

out <- do.call(rbind, rows)
write.csv(out, "validation/expected/model_tables.csv", row.names = FALSE)
cat(nrow(out), "numbers\n")
