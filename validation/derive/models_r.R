# Expected values for the models (tests/stat/test_linear.py, test_logistic.py,
# test_count.py, test_mmrm.py, test_cox_model.py, test_other_models.py), from R.
# Run from the root of the repository:
#   TS_RLIB=<folder with logistf, lmerTest, PowerTOST, DoseFinding> \
#   Rscript validation/derive/models_r.R
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
suppressMessages({
  library(survival)
  library(mmrm)
  library(emmeans)
  library(car)
  library(MASS)
})
emm_options(msg.interaction = FALSE, msg.nesting = FALSE)

rows <- list()
add <- function(test, element, value, tolerance = 1e-6, source) {
  value <- as.vector(value)
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", value)),
    tolerance = tolerance, source = paste("R", source),
    citation = "R script validation/derive/models_r.R"
  )
}
save_data <- function(d, name) {
  write.csv(d, file.path("validation/data", paste0("models_", name, ".csv")),
            row.names = FALSE, na = "", quote = FALSE)
}
read_data <- function(name) {
  read.csv(file.path("validation/data", paste0("models_", name, ".csv")),
           na.strings = "")
}
coefs <- function(test, b, se, lo, hi, tolerance = 1e-6, source) {
  n <- names(b)
  add(test, paste(n, "estimate"), b, tolerance, source)
  add(test, paste(n, "std_error"), se, tolerance, source)
  add(test, paste(n, "conf_low"), lo, tolerance, source)
  add(test, paste(n, "conf_high"), hi, tolerance, source)
}

# ---- Public data ----
birth <- MASS::birthwt
birth <- data.frame(low = birth$low, age = birth$age, lwt = birth$lwt,
                    race = c("white", "black", "other")[birth$race],
                    smoke = c("no", "yes")[birth$smoke + 1], ptl = birth$ptl,
                    ht = birth$ht, bwt = birth$bwt)
save_data(birth, "birth")
save_data(longley, "longley")
wine <- ordinal::wine
save_data(data.frame(rating = as.integer(wine$rating), temp = wine$temp,
                     contact = wine$contact, judge = wine$judge), "wine")
if (requireNamespace("DoseFinding", quietly = TRUE)) {
  data(IBScovars, package = "DoseFinding")
  save_data(IBScovars, "dose")
}
IBScovars <- read_data("dose") # the saved copy also does

# ---- Made-up data ----
set.seed(20261229)
n <- 240
made <- data.frame(
  arm = sample(c("Placebo", "Low", "High"), n, TRUE, c(.45, .3, .25)),
  sex = sample(c("F", "M"), n, TRUE, c(.6, .4)),
  region = sample(c("East", "North", "West"), n, TRUE, c(.5, .3, .2)),
  age = round(rnorm(n, 62, 9)), time = round(runif(n, .2, 1), 3)
)
made$score <- round(10 + .1 * made$age + 2 * (made$arm == "High") +
                      1.5 * (made$arm == "High" & made$sex == "M") + rnorm(n, 0, 4), 2)
made$events <- rpois(n, rgamma(n, 1.3, 1.3) * made$time *
                       ifelse(made$arm == "High", 1.2, 2.4))
save_data(made, "made")
curve <- data.frame(dose = rep(c(0, 5, 10, 25, 50, 100, 200), each = 12))
curve$resp <- round(2 + 9 * curve$dose^1.8 / (30^1.8 + curve$dose^1.8) +
                      rnorm(nrow(curve), 0, 2), 2)
save_data(curve, "curve")

big <- do.call(rbind, lapply(1:250, function(i) {
  arm <- c("Placebo", "Low", "High")[(i * 7 + i %/% 12) %% 3 + 1]
  base <- round(rnorm(1, 20, 5), 1)
  e <- cumsum(rnorm(9)) * .6 + rnorm(9, 0, 1.5) + rnorm(1, 0, 2)
  last <- if (runif(1) < .6) 9 else sample(9, 1)
  d <- data.frame(id = i, arm = arm, site = sprintf("S%02d", i %% 12), visit = 1:9,
                  base = base,
                  change = round(e - .2 * (1:9) * (arm == "High") - .1 * base, 3))
  d[d$visit <= last & (runif(9) < .95 | d$visit == 1), ]
}))
save_data(big, "nine_visits")

# ---- Linear ----
f <- function(x, ref) relevel(factor(x), ref)
made <- transform(made, arm = f(arm, "Placebo"), sex = f(sex, "F"),
                  region = f(region, "East"))
old <- options(contrasts = c("contr.sum", "contr.poly"))
type3 <- function(test, fit, source = "car::Anova", tolerance = 1e-6, ...) {
  a <- as.data.frame(Anova(fit, type = 3, ...))
  a <- a[!rownames(a) %in% c("(Intercept)", "Residuals"), ]
  s <- if ("LR Chisq" %in% names(a)) a[["LR Chisq"]] else
    if ("Chisq" %in% names(a)) a$Chisq else a[["F value"]]
  add(test, paste(rownames(a), "type3"), s, tolerance, source)
}
type3("linear", lm(score ~ arm * sex + age * arm + region, made))
options(old)
fit <- lm(score ~ arm * sex + age * arm + region, made)
for (level in c(.95, .90)) {
  ci <- confint(fit, level = level)
  coefs(paste("linear", level), coef(fit), summary(fit)$coef[, 2], ci[, 1], ci[, 2],
        source = "stats::lm")
}
add("linear", "loglik", logLik(fit), source = "stats::lm")
add("linear", "aic", AIC(fit), source = "stats::lm")
add("linear", "bic", BIC(fit), source = "stats::lm")
means <- function(test, fit, spec, names, level = .95, source = "emmeans",
                  tolerance = 1e-6, ...) {
  e <- emmeans(fit, spec, ...)
  m <- as.data.frame(confint(e, level = level))
  key <- do.call(paste, c(m[names], sep = ":"))
  add(test, paste("mean", key), m$emmean, tolerance, source)
  add(test, paste("mean", key, "std_error"), m$SE, tolerance, source)
  d <- contrast(e, "trt.vs.ctrl1", adjust = "none")
  d <- merge(as.data.frame(confint(d, level = level)),
             as.data.frame(d)[c("contrast", "p.value")], sort = FALSE)
  for (v in list(c("estimate", "estimate"), c("SE", "std_error"),
                 c("lower.CL", "conf_low"), c("upper.CL", "conf_high"),
                 c("p.value", "p_value"), c("df", "df")))
    add(test, paste("difference", d$contrast, v[2]), d[[v[1]]], tolerance, source)
}
means("linear equal", fit, "arm", "arm")
means("linear observed", fit, "arm", "arm", weights = "proportional")
means("linear equal 0.9", fit, "arm", "arm", level = .9)
# An empty cell: no man in the high dose group of the west. SAS type III.
part <- subset(made, !(arm == "High" & region == "West") &
                 !(arm == "Low" & region == "North"))
save_data(part, "empty_cells")
g <- lm(score ~ arm * region + age, part)
L <- lmerTest:::get_contrasts_type3(g)
for (term in c("arm", "region", "age", "arm:region")) {
  l <- L[[term]]
  keep <- !is.na(coef(g))
  if (ncol(l) == length(keep)) l <- l[, keep, drop = FALSE]
  l <- l[rowSums(abs(l)) > 1e-10, , drop = FALSE]
  b <- l %*% coef(g)[keep]
  v <- l %*% vcov(g, complete = FALSE) %*% t(l)
  add("linear empty cells", paste(term, "type3"), sum(b * solve(v, b)) / nrow(l),
      source = "lmerTest, contrasts of SAS type III")
  add("linear empty cells", paste(term, "df"), nrow(l),
      source = "lmerTest, contrasts of SAS type III")
}

# ---- Logistic ----
birth <- transform(birth, race = f(race, "white"), smoke = f(smoke, "no"))
fit <- glm(low ~ race + smoke + age + lwt, binomial, birth,
           control = glm.control(1e-14, 100))
for (level in c(.95, .90)) {
  ci <- confint.default(fit, level = level)
  coefs(paste("logistic wald", level), coef(fit), summary(fit)$coef[, 2], ci[, 1],
        ci[, 2], source = "stats::glm")
  # Solved to full accuracy; confint() interpolates between a few points.
  pl <- sapply(seq_along(coef(fit))[-1], function(j) {
    X <- model.matrix(fit)
    at <- function(b) deviance(glm.fit(X[, -j], birth$low, family = binomial(),
                                       offset = X[, j] * b, control =
                                         glm.control(1e-14, 100))) -
      deviance(fit) - qchisq(level, 1)
    s <- 8 * summary(fit)$coef[j, 2]
    b <- coef(fit)[j]
    c(uniroot(at, c(b - s, b), tol = 1e-12)$root,
      uniroot(at, c(b, b + s), tol = 1e-12)$root)
  })
  nm <- names(coef(fit))[-1]
  add(paste("logistic profile", level), paste(nm, "conf_low"), pl[1, ],
      source = "stats::glm.fit, solved with uniroot")
  add(paste("logistic profile", level), paste(nm, "conf_high"), pl[2, ],
      source = "stats::glm.fit, solved with uniroot")
}
add("logistic", "loglik", logLik(fit), source = "stats::glm")
add("logistic", "aic", AIC(fit), source = "stats::glm")
add("logistic", "bic", BIC(fit), source = "stats::glm")
type3("logistic lr", fit, test.statistic = "LR")
type3("logistic wald", fit, test.statistic = "Wald")
e <- as.data.frame(emmeans(fit, "race", type = "response"))
add("logistic", paste("mean", e$race), e$prob, source = "emmeans")
add("logistic", paste("mean", e$race, "std_error"), e$SE, source = "emmeans")
add("logistic", paste("mean", e$race, "conf_low"), e$asymp.LCL, source = "emmeans")
# Nobody of race other has the event: the others as if those rows were not there.
some <- subset(birth, race != "other")
fit <- glm(low ~ race + smoke + age + lwt, binomial, some,
           control = glm.control(1e-14, 100))
ci <- confint.default(fit)
coefs("logistic separated", coef(fit), summary(fit)$coef[, 2], ci[, 1], ci[, 2],
      source = "stats::glm without the rows that are told exactly")
add("logistic separated", "loglik", logLik(fit), source = "stats::glm")
zero <- transform(birth, low = ifelse(race == "other", 0, low))
ctl <- logistf::logistf.control(maxit = 1000, maxstep = 5, lconv = 1e-12,
                                gconv = 1e-12, xconv = 1e-12)
pctl <- logistf::logistpl.control(maxit = 1000, maxstep = 5, lconv = 1e-12,
                                  xconv = 1e-12)
for (level in c(.95, .90)) {
  fit <- logistf::logistf(low ~ race + smoke + age + lwt, zero, alpha = 1 - level,
                          control = ctl, plcontrol = pctl)
  # As SAS: errors from the information of the plain likelihood. vcov() of logistf
  # weighs the rows with the penalty too.
  X <- model.matrix(~ race + smoke + age + lwt, zero)
  p <- plogis(drop(X %*% coef(fit)))
  se <- sqrt(diag(solve(crossprod(X * sqrt(p * (1 - p))))))
  coefs(paste("firth", level), coef(fit), se, fit$ci.lower,
        fit$ci.upper, 1e-5, "logistf::logistf")
}

# ---- Ordered answers ----
fit <- ordinal::clm(rating ~ temp + contact, data = wine,
                    control = ordinal::clm.control(gradTol = 1e-12))
add("ordinal", names(coef(fit)), coef(fit), source = "ordinal::clm")
add("ordinal", "loglik", logLik(fit), source = "ordinal::clm")
pc <- confint(ordinal::clm(rating ~ temp + contact, data = wine), type = "profile",
              level = .90)
add("ordinal", paste(rownames(pc), "conf_low 0.9"), pc[, 1], 1e-3,
    "ordinal::confint, interpolated")
add("ordinal", paste(rownames(pc), "conf_high 0.9"), pc[, 2], 1e-3,
    "ordinal::confint, interpolated")
for (v in c("temp", "contact")) {
  small <- update(fit, paste("~ . -", v))
  add("ordinal", paste(v, "lr"), 2 * (logLik(fit) - logLik(small)),
      source = "ordinal::clm")
}
p <- predict(fit, data.frame(temp = "cold", contact = "yes"), se.fit = TRUE)
add("ordinal", paste("share", 1:5), p$fit, source = "ordinal::clm")

# ---- Counts ----
fit <- glm(events ~ arm + age + offset(log(time)), poisson, made,
           control = glm.control(1e-14, 100))
for (level in c(.95, .90)) {
  ci <- confint.default(fit, level = level)
  coefs(paste("poisson", level), coef(fit), summary(fit)$coef[, 2], ci[, 1], ci[, 2],
        source = "stats::glm")
}
type3("poisson lr", fit, test.statistic = "LR")
add("poisson", "loglik", logLik(fit), source = "stats::glm")
add("poisson", "pearson", sum(residuals(fit, "pearson")^2), source = "stats::glm")
add("poisson", "deviance", deviance(fit), source = "stats::glm")
q <- glm(events ~ arm + age + offset(log(time)), quasipoisson, made,
         control = glm.control(1e-14, 100))
add("poisson", paste(names(coef(q)), "scaled std_error"), summary(q)$coef[, 2],
    source = "stats::glm, quasipoisson")
fit <- glm.nb(events ~ arm + age + offset(log(time)), made,
              control = glm.control(1e-14, 200))
ll <- function(p) {
  mu <- exp(drop(model.matrix(fit) %*% p[1:4]) + log(made$time))
  -sum(dnbinom(made$events, size = 1 / p[5], mu = mu, log = TRUE))
}
b <- c(coef(fit), k = 1 / fit$theta)
se <- sqrt(diag(solve(numDeriv::hessian(ll, b))))
for (level in c(.95, .90)) {
  z <- qnorm((1 + level) / 2)
  coefs(paste("negative binomial", level), b[1:4], se[1:4], b[1:4] - z * se[1:4],
        b[1:4] + z * se[1:4], source = "MASS::glm.nb, errors by numDeriv::hessian")
}
add("negative binomial", "k", b[5], source = "MASS::glm.nb")
add("negative binomial", "k std_error", se[5], 1e-5, "numDeriv::hessian")
add("negative binomial", "loglik", logLik(fit), source = "MASS::glm.nb")
add("negative binomial", "deviance", deviance(fit), source = "MASS::glm.nb")
small <- glm.nb(events ~ age + offset(log(time)), made,
                control = glm.control(1e-14, 200))
add("negative binomial", "arm lr", 2 * (logLik(fit) - logLik(small)),
    source = "MASS::glm.nb")

# ---- MMRM ----
adas <- read_data("adas_visits")
adas <- transform(adas, arm = f(arm, "Placebo"), site = factor(site),
                  visit = factor(visit), id = factor(id))
# mmrm stops a little before the top of the likelihood. So these are looser.
near <- 3e-4
mm <- function(test, structure, data, group = NULL, method = "Kenward-Roger",
               level = .95) {
  form <- as.formula(sprintf("change ~ arm * visit + site + base * visit + %s(visit | %sid)",
                             structure, if (is.null(group)) "" else paste0(group, " / ")))
  args <- list(form, data = data, method = method)
  if (method == "Kenward-Roger") args$vcov <- "Kenward-Roger-Linear"
  fit <- do.call(mmrm, args)
  add(test, "minus2", -2 * logLik(fit), 1e-7, "mmrm::mmrm")
  source <- paste("mmrm::mmrm,", method)
  for (what in c("over all", "by visit")) {
    e <- if (what == "over all") emmeans(fit, "arm") else emmeans(fit, ~ arm | visit)
    d <- contrast(e, "trt.vs.ctrl1", adjust = "none")
    d <- merge(as.data.frame(confint(d, level = level)), as.data.frame(d)[
      c("contrast", if (what == "by visit") "visit", "p.value")], sort = FALSE)
    key <- if (what == "over all") as.character(d$contrast) else
      paste(d$contrast, d$visit)
    for (v in list(c("estimate", "estimate"), c("SE", "std_error"), c("df", "df"),
                   c("lower.CL", "conf_low"), c("upper.CL", "conf_high")))
      add(test, paste(key, v[2]), d[[v[1]]], near, source)
  }
  fit
}
codes <- c(unstructured = "us", "heterogeneous toeplitz" = "toeph", toeplitz = "toep",
           "heterogeneous ar(1)" = "ar1h", "ar(1)" = "ar1",
           "heterogeneous compound symmetry" = "csh", "compound symmetry" = "cs")
for (name in names(codes)) {
  fit <- mm(paste("mmrm", name), codes[[name]], adas)
  a <- as.data.frame(Anova(fit, type = "III"))
  add(paste("mmrm", name), paste(rownames(a), "type3"), a[["F value"]] %||% a$F, 1e-3,
      "car::Anova, mmrm::mmrm")
  add(paste("mmrm", name), paste(rownames(a), "df2"), a$Res.Df, 1e-3,
      "car::Anova, mmrm::mmrm")
  invisible(mm(paste("mmrm satterthwaite", name), codes[[name]], adas, method = "Satterthwaite"))
}
invisible(mm("mmrm 0.9", "us", adas, level = .9))
invisible(mm("mmrm by group", "toeph", adas, group = "arm"))
fit <- mm("mmrm satterthwaite", "us", adas, method = "Satterthwaite")
nm <- names(coef(fit))
L <- matrix(0, 2, length(nm), dimnames = list(NULL, nm))
arms <- paste0("arm", levels(adas$arm)[-1])
for (i in 1:2) L[i, c(arms[i], paste0(arms[i], ":visit", c(16, 24)))] <- c(1, 1/3, 1/3)
add("mmrm satterthwaite", "arm df2", df_md(fit, L)$denom_df, 1e-3, "mmrm::df_md")
add("mmrm satterthwaite", "arm type3", df_md(fit, L)$f_stat, 1e-3, "mmrm::df_md")
big <- transform(big, arm = f(arm, "Placebo"), site = factor(site),
                 visit = factor(visit), id = factor(id))
invisible(mm("mmrm nine visits", "us", big))

# ---- Cox ----
lung <- read.csv("validation/data/lung.csv")
lung <- transform(lung, sex = factor(sex), ecog = factor(ecog))
tight <- coxph.control(eps = 1e-12, iter.max = 100, toler.chol = 1e-13)
for (ties in c("efron", "breslow", "exact")) {
  fit <- coxph(Surv(time, event) ~ sex * age + ecog, lung, ties = ties, control = tight)
  for (level in c(.95, .90)) {
    ci <- confint(fit, level = level)
    coefs(paste("cox", ties, level), coef(fit), sqrt(diag(vcov(fit))), ci[, 1],
          ci[, 2], source = "survival::coxph")
  }
  add(paste("cox", ties), "loglik", fit$loglik[2], source = "survival::coxph")
}
fit <- coxph(Surv(time, event) ~ age + ecog + strata(sex), lung, control = tight)
ci <- confint(fit)
coefs("cox strata", coef(fit), sqrt(diag(vcov(fit))), ci[, 1], ci[, 2],
      source = "survival::coxph")
add("cox strata", "ecog lr", 2 * (fit$loglik[2] - coxph(
  Surv(time, event) ~ age + strata(sex), lung, control = tight)$loglik[2]),
  source = "survival::coxph")
add("cox strata", "aic", AIC(fit), source = "survival::coxph")
add("cox strata", "bic", BIC(fit), source = "survival::coxph")
for (level in c(.95, .90)) {
  at <- function(b) 2 * (fit$loglik[2] - coxph(
    Surv(time, event) ~ ecog + strata(sex) + offset(age * b), lung,
    control = tight)$loglik[2]) - qchisq(level, 1)
  b <- coef(fit)["age"]
  add("cox strata", paste("age profile", c("low", "high"), level),
      c(uniroot(at, c(b - .1, b), tol = 1e-12)$root,
        uniroot(at, c(b, b + .1), tol = 1e-12)$root),
      source = "survival::coxph, solved with uniroot")
}
heart <- read.csv("validation/data/heart.csv")
fit <- coxph(Surv(start, stop, event) ~ age + transplant, heart, cluster = id,
             control = tight)
ci <- confint(fit)
coefs("cox intervals", coef(fit), sqrt(diag(vcov(fit))), ci[, 1], ci[, 2],
      source = "survival::coxph, robust")

# Made-up data where a level is so rare that the first step of Newton goes too far.
# models_rare.csv is one of 1500 random data sets, and models_rare2.csv another one,
# with two coefficients that have no finite value.
rare <- read_data("rare")
fit <- coxph(Surv(time, event) ~ a + b + c + x + strata(centre), rare, control = tight)
ci <- confint(fit)
coefs("cox rare", coef(fit), sqrt(diag(vcov(fit))), ci[, 1], ci[, 2],
      source = "survival::coxph")

# ---- Other models ----
for (hill in c(FALSE, TRUE)) {
  form <- if (hill) resp ~ e0 + em * ifelse(dose > 0, 1 / (1 + (ed / dose)^h), 0) else
    resp ~ e0 + em * dose / (ed + dose)
  dose <- if (hill) curve else IBScovars
  start <- list(e0 = .2, em = .4, ed = .7)
  if (hill) start <- list(e0 = 2, em = 10, ed = 30, h = 2)
  fit <- nls(form, dose, start = start,
             control = nls.control(tol = 1e-9, maxiter = 500, minFactor = 1e-12))
  s <- summary(fit)$coef
  test <- if (hill) "emax hill" else "emax"
  add(test, paste(rownames(s), "estimate"), s[, 1], 1e-5, "stats::nls")
  add(test, paste(rownames(s), "std_error"), s[, 2], 1e-5, "stats::nls")
  q <- qt(.95, df.residual(fit))
  add(test, paste(rownames(s), "conf_low 0.9"), s[, 1] - q * s[, 2], 1e-5, "stats::nls")
  add(test, "loglik", logLik(fit), source = "stats::nls")
  add(test, "at 2", predict(fit, data.frame(dose = 2)), source = "stats::nls")
}
auc <- data.frame(
  id = rep(1:10, each = 2), period = rep(1:2, 10),
  product = c("T", "R", "R", "T", "T", "R", "R", "T", "T", "R", "R", "T", "T", "R",
              "R", "T", "T", "R", "T", "R"),
  auc = c(101, 110, 88, 95, 140, 128, 60, 71, 99, 105, 120, 117, 77, 80, 132, 150, 94,
          90, 105, 99))
save_data(auc, "auc")
auc$order <- ifelse(ave(auc$product == "T" & auc$period == 1, auc$id, FUN = any),
                    "TR", "RT")
fit <- lm(log(auc) ~ order + factor(id) + factor(period) + product, auc)
for (level in c(.90, .95)) {
  ci <- exp(confint(fit, "productT", level = level))
  add("crossover", paste(c("conf_low", "conf_high"), level), ci, source = "stats::lm")
}
add("crossover", "ratio", exp(coef(fit)["productT"]), source = "stats::lm")
add("crossover", "period", coef(fit)["factor(period)2"], source = "stats::lm")
add("crossover", "std_error", summary(fit)$coef["productT", 2], source = "stats::lm")
add("crossover", "cv", sqrt(exp(sigma(fit)^2) - 1), source = "stats::lm")
a <- anova(lm(log(auc) ~ order + factor(id), auc), fit)
totals <- aggregate(log(auc) ~ id + order, auc, sum)
names(totals)[3] <- "total"
add("crossover", "sequence F", t.test(total ~ order, totals, var.equal = TRUE)$statistic^2,
    source = "stats::t.test of the subject totals")
ci <- exp(confint(fit, "productT", level = .9))
add("crossover", "cv from limits", PowerTOST::CVfromCI(
  lower = ci[1], upper = ci[2], n = c(sum(totals$order == "TR"), sum(totals$order == "RT")),
  design = "2x2"), source = "PowerTOST::CVfromCI")
q <- c(-1.2, -.9, -1.4, -1.05, -1.31)
se <- c(.50, .52, .61, .49, .55)
for (df in c(80, Inf)) {
  p <- mice::pool.scalar(q, se^2, n = df + 1, k = 1)
  test <- paste("pool", df)
  add(test, c("estimate", "variance_total", "df", "relative_increase"),
      c(p$qbar, p$t, p$df, p$r), source = "mice::pool.scalar")
}

out <- do.call(rbind, rows)
write.csv(out, "validation/expected/models_r.csv", row.names = FALSE)
cat(nrow(out), "values\n")
