# Expected values for tests/tables/test_survival.py, test_compare.py and
# test_subgroups.py, from R.
# Run from the root of the repository: Rscript validation/derive/tables.R
# Data: validation/data/lung.csv (R package survival) and models_adas_*.csv.
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
library(survival)
library(emmeans)

rows <- list()
add <- function(test, element, value, tolerance = 1e-7, source = "R",
                citation = "R script validation/derive/tables.R") {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value))),
    tolerance = tolerance, source = source, citation = citation
  )
}
lung <- read.csv("validation/data/lung.csv")
lung$sex <- factor(lung$sex, levels = c(1, 2), labels = c("Men", "Women"))
lung$old <- lung$age >= 65
both <- c("Men", "Women")

# ---- survival: the rows of the table ----
s <- survfit(Surv(time, event) ~ sex, lung, conf.type = "log-log")
q <- quantile(s, c(.25, .5, .75))
at <- summary(s, times = c(180, 365))
m <- summary(s, rmean = 365)$table
for (i in 1:2) {
  t <- paste("survival", both[i])
  for (k in 1:3) {
    name <- c("q1", "median", "q3")[k]
    add(t, name, q$quantile[i, k])
    add(t, paste(name, "ci low"), q$lower[i, k])
    add(t, paste(name, "ci high"), q$upper[i, k])
  }
  add(t, "events", m[i, "events"])
  add(t, "mean time", m[i, "rmean"])
  for (k in 1:2) {
    j <- (i - 1) * 2 + k
    day <- c(180, 365)[k]
    add(t, paste("event-free", day), 100 * at$surv[j])
    add(t, paste("event-free ci low", day), 100 * at$lower[j])
    add(t, paste("event-free ci high", day), 100 * at$upper[j])
    add(t, paste("at risk", day), at$n.risk[j])
  }
}

# ---- comparing times ----
ratio <- function(test, fit, term = "sexWomen") {
  b <- coef(fit)[[term]]
  se <- sqrt(vcov(fit)[term, term])
  add(test, "estimate", exp(b))
  add(test, "conf_low", exp(b - qnorm(.975) * se))
  add(test, "conf_high", exp(b + qnorm(.975) * se))
  add(test, "p_value", 2 * pnorm(-abs(b / se)))
}
p_of <- function(x) pchisq(x$chisq, length(x$n) - 1, lower.tail = FALSE)
ratio("hazard ratio", coxph(Surv(time, event) ~ sex, lung))
ratio("hazard ratio breslow", coxph(Surv(time, event) ~ sex, lung, ties = "breslow"))
ratio("hazard ratio strata", coxph(Surv(time, event) ~ sex + strata(ecog), lung))
ratio("hazard ratio adjust", coxph(Surv(time, event) ~ sex + age + ecog, lung))
ratio("hazard ratio both", coxph(Surv(time, event) ~ sex + age + strata(ecog), lung))
a <- survdiff(Surv(time, event) ~ sex, lung)
add("log-rank", "p_value", pchisq(a$chisq, 1, lower.tail = FALSE))
a <- survdiff(Surv(time, event) ~ sex + strata(ecog), lung)
add("log-rank strata", "p_value", pchisq(a$chisq, 1, lower.tail = FALSE))

# ---- survival in subgroups ----
for (old in c(FALSE, TRUE)) {
  d <- lung[lung$old == old, ]
  name <- paste("subgroup old", old)
  ratio(name, coxph(Surv(time, event) ~ sex, d))
  for (g in both) {
    add(name, paste("n", g), sum(d$sex == g))
    add(name, paste("events", g), sum(d$event[d$sex == g]))
  }
}
f <- coxph(Surv(time, event) ~ sex * old, lung)
z <- coef(f)[["sexWomen:oldTRUE"]] / sqrt(vcov(f)["sexWomen:oldTRUE", "sexWomen:oldTRUE"])
add("interaction cox", "p_value", 2 * pnorm(-abs(z)))

# Age has a slope in each part, and ties by Breslow.
wald <- function(test, fit, term) {
  z <- coef(fit)[[term]] / sqrt(vcov(fit)[term, term])
  add(test, "p_value", 2 * pnorm(-abs(z)))
}
for (old in c(FALSE, TRUE)) {
  ratio(paste("subgroup slope", old),
        coxph(Surv(time, event) ~ sex + age, lung[lung$old == old, ]))
}
wald("interaction slope", coxph(Surv(time, event) ~ sex * old + old * age, lung),
     "sexWomen:oldTRUE")
ratio("hazard ratio adjust breslow",
      coxph(Surv(time, event) ~ sex + age + ecog, lung, ties = "breslow"))
wald("interaction breslow", coxph(Surv(time, event) ~ sex * old, lung, ties = "breslow"),
     "sexWomen:oldTRUE")

# ---- shares: ECOG 0 or 1, in strata of age, and with a model ----
lung$good <- as.integer(lung$ecog <= 1)
lung$part <- cut(lung$age, c(0, 55, 65, 100), labels = c("a", "b", "c"))
tab <- table(factor(lung$sex, rev(both)), factor(lung$good, c(1, 0)), lung$part)
mh <- mantelhaen.test(tab, correct = FALSE)
add("odds ratio strata", "estimate", mh$estimate)
add("odds ratio strata", "conf_low", mh$conf.int[1])
add("odds ratio strata", "conf_high", mh$conf.int[2])
add("cmh", "p_value", mh$p.value)
n1 <- tab["Women", 1, ] + tab["Women", 2, ]
n2 <- tab["Men", 1, ] + tab["Men", 2, ]
w <- n1 * n2 / (n1 + n2)
p1 <- tab["Women", 1, ] / n1
p2 <- tab["Men", 1, ] / n2
d <- sum(w * (p1 - p2)) / sum(w)
P <- (n1^2 * tab["Men", 1, ] - n2^2 * tab["Women", 1, ] + n1 * n2 * (n2 - n1) / 2) /
  (n1 + n2)^2
Q <- (tab["Women", 1, ] * (n2 - tab["Men", 1, ]) +
  tab["Men", 1, ] * (n1 - tab["Women", 1, ])) / (2 * (n1 + n2))
se <- sqrt((d * sum(P) + sum(Q)) / sum(w)^2)
sato <- "Sato 1989, Biometrics 45:1323, by hand in validation/derive/tables.R"
add("difference strata", "estimate", 100 * d, citation = sato)
add("difference strata", "conf_low", 100 * (d - qnorm(.975) * se), citation = sato)
add("difference strata", "conf_high", 100 * (d + qnorm(.975) * se), citation = sato)
ratio("odds ratio adjust", glm(good ~ sex + age, binomial, lung,
                               control = list(epsilon = 1e-14)))
f <- glm(good ~ sex * old, binomial, lung, control = list(epsilon = 1e-14))
add("interaction logistic", "p_value", summary(f)$coefficients["sexWomen:oldTRUE", 4])

# ---- numbers: age, with ECOG in the model ----
difference <- function(test, fit, by, group, ref, weights = "equal") {
  e <- emmeans(fit, by, weights = weights)
  one <- as.data.frame(e)
  for (i in seq_len(nrow(one))) {
    add(test, paste("mean", one[[by]][i]), one$emmean[i])
    add(test, paste("se", one[[by]][i]), one$SE[i])
  }
  level <- list(ifelse(one[[by]] == group, 1, ifelse(one[[by]] == ref, -1, 0)))
  k <- as.data.frame(summary(contrast(e, level), infer = TRUE))
  add(test, "estimate", k$estimate)
  add(test, "conf_low", k$lower.CL)
  add(test, "conf_high", k$upper.CL)
  add(test, "p_value", k$p.value)
}
difference("ancova lung", lm(time ~ sex + age, lung), "sex", "Women", "Men")
difference("strata lung", lm(time ~ sex + part, lung), "sex", "Women", "Men")
f <- lm(log(time) ~ sex + age, lung)
k <- coef(summary(f))["sexWomen", ]
half <- qt(.975, f$df.residual) * k[[2]]
add("mean ratio adjust", "estimate", exp(k[[1]]))
add("mean ratio adjust", "conf_low", exp(k[[1]] - half))
add("mean ratio adjust", "conf_high", exp(k[[1]] + half))
add("mean ratio adjust", "p_value", k[[4]])
f <- lm(time ~ sex * old, lung)
add("interaction linear", "p_value", coef(summary(f))["sexWomen:oldTRUE", 4])

# van Elteren: the sum over the strata of (rank sum - expected) / (n + 1)
top <- 0
var <- 0
for (one in levels(lung$part)) {
  x <- lung[lung$part == one, ]
  r <- rank(x$time)
  n <- nrow(x)
  a <- x$sex == "Women"
  top <- top + (sum(r[a]) - sum(a) * (n + 1) / 2) / (n + 1)
  var <- var + sum(a) * sum(!a) / (n * (n - 1)) * sum((r - (n + 1) / 2)^2) / (n + 1)^2
}
add("van elteren", "p_value", pchisq(top^2 / var, 1, lower.tail = FALSE),
    citation = "van Elteren 1960, by hand in validation/derive/tables.R")

# ---- the tests of .p_values(), and effects without a model ----
adas <- read.csv("validation/data/models_adas_week24.csv")
adas$arm <- factor(adas$arm, levels = c("Placebo", "Low", "High"))
adas$better <- as.integer(adas$cibic <= 3)
W <- lung$sex == "Women"
hand <- "by hand in validation/derive/tables.R"
effect <- function(test, est, low, high, p = NULL, ...) {
  add(test, "estimate", est, ...)
  add(test, "conf_low", low, ...)
  add(test, "conf_high", high, ...)
  if (!is.null(p)) add(test, "p_value", p, ...)
}
f <- t.test(lung$time[W], lung$time[!W])
effect("t test", -diff(f$estimate), f$conf.int[1], f$conf.int[2], f$p.value)
f <- t.test(lung$time[W], lung$time[!W], var.equal = TRUE)
effect("t test equal variances", -diff(f$estimate), f$conf.int[1], f$conf.int[2],
       f$p.value)
f <- t.test(log(lung$time[W]), log(lung$time[!W]))
effect("mean ratio", exp(-diff(f$estimate)), exp(f$conf.int[1]), exp(f$conf.int[2]),
       f$p.value)
add("wilcoxon", "p_value", wilcox.test(time ~ sex, lung, exact = FALSE)$p.value)
add("anova", "p_value", anova(lm(change ~ arm, adas))["arm", "Pr(>F)"])
add("kruskal-wallis", "p_value", kruskal.test(change ~ arm, adas)$p.value)
type3 <- function(f) drop1(f, "arm", test = "F")["arm", "Pr(>F)"]
add("anova strata", "p_value", type3(lm(change ~ arm + factor(site), adas)))
add("ancova overall", "p_value", type3(lm(change ~ arm + base, adas)))
f <- glm(better ~ arm + base, binomial, adas, control = list(epsilon = 1e-14))
k <- 2:3
add("logistic overall", "p_value",
    pchisq(drop(coef(f)[k] %*% solve(vcov(f)[k, k], coef(f)[k])), 2, lower.tail = FALSE))

both <- tab[, , 1] + tab[, , 2] + tab[, , 3]
add("chi-square", "p_value", chisq.test(both, correct = FALSE)$p.value)
f <- fisher.test(both)
add("fisher", "p_value", f$p.value, tolerance = 1e-6)
add("fisher", "conf_low", f$conf.int[1], tolerance = 1e-4)
add("fisher", "conf_high", f$conf.int[2], tolerance = 1e-4)
add("fisher strata", "p_value", mantelhaen.test(tab, exact = TRUE)$p.value,
    tolerance = 1e-6)
n <- rowSums(both)
a <- both[, 1]
q <- a / n
se <- sqrt(sum(1 / a - 1 / n))
effect("risk ratio", q[1] / q[2], q[1] / q[2] * exp(-qnorm(.975) * se),
       q[1] / q[2] * exp(qnorm(.975) * se), citation = hand)
wilson <- function(a, n, z = qnorm(.975)) {
  (a + z^2 / 2 + c(-1, 1) * z * sqrt(a * (n - a) / n + z^2 / 4)) / (n + z^2)
}
i <- wilson(a[1], n[1])
j <- wilson(a[2], n[2])
d <- q[1] - q[2]
effect("difference newcombe", 100 * d,
       100 * (d - sqrt((q[1] - i[1])^2 + (j[2] - q[2])^2)),
       100 * (d + sqrt((i[2] - q[1])^2 + (q[2] - j[1])^2)), citation = hand)
se <- sqrt(sum(q * (1 - q) / n))
effect("difference wald", 100 * d, 100 * (d - qnorm(.975) * se),
       100 * (d + qnorm(.975) * se), citation = hand)
# Greenland and Robins 1985: the common risk ratio
R1 <- tab["Women", 1, ] * n2 / (n1 + n2)
R2 <- tab["Men", 1, ] * n1 / (n1 + n2)
m1 <- tab["Women", 1, ] + tab["Men", 1, ]
v <- (m1 * n1 * n2 - tab["Women", 1, ] * tab["Men", 1, ] * (n1 + n2)) / (n1 + n2)^2
se <- sqrt(sum(v) / (sum(R1) * sum(R2)))
r <- sum(R1) / sum(R2)
effect("risk ratio strata", r, r * exp(-qnorm(.975) * se), r * exp(qnorm(.975) * se),
       citation = "Greenland and Robins 1985, by hand in validation/derive/tables.R")

more <- table(lung$sex, lung$ecog, lung$part)
add("cmh levels", "p_value", mantelhaen.test(more)$p.value)
x <- table(adas$arm, adas$better)
add("trend", "p_value", prop.trend.test(x[, "1"], rowSums(x))$p.value)
top <- 0
var <- 0
for (one in split(adas, adas$site)) {
  if (nrow(one) < 2) next
  u <- as.integer(one$arm) - mean(as.integer(one$arm))
  w <- one$better - mean(one$better)
  top <- top + sum(u * w)
  var <- var + sum(u^2) * sum(w^2) / (nrow(one) - 1)
}
add("trend strata", "p_value", pchisq(top^2 / var, 1, lower.tail = FALSE),
    citation = paste("Mantel 1963,", hand))
top <- c(0, 0)
var <- matrix(0, 2, 2)
for (one in split(adas, adas$site)) {
  n <- nrow(one)
  if (n < 2) next
  r <- rank(one$change) / (n + 1)
  g <- outer(one$arm, c("Low", "High"), "==") * 1
  share <- colMeans(g)
  top <- top + colSums(g * (r - mean(r)))
  var <- var + (diag(share) - outer(share, share)) * n / (n - 1) * sum((r - mean(r))^2)
}
add("van elteren groups", "p_value",
    pchisq(drop(top %*% solve(var, top)), 2, lower.tail = FALSE),
    citation = paste("van Elteren 1960,", hand))

# ---- times without a model: at day 365, Women against Men ----
one <- summary(s, times = 365)
d <- one$surv[2] - one$surv[1]
se <- sqrt(sum(one$std.err^2))
effect("difference at 365", 100 * d, 100 * (d - qnorm(.975) * se),
       100 * (d + qnorm(.975) * se), 2 * pnorm(-abs(d / se)), tolerance = 1e-6)
u <- m[, "rmean"]
v <- m[, "se(rmean)"]
d <- u[2] - u[1]
se <- sqrt(sum(v^2))
effect("mean time difference", d, d - qnorm(.975) * se, d + qnorm(.975) * se,
       2 * pnorm(-abs(d / se)), tolerance = 1e-6)
d <- log(u[2] / u[1])
se <- sqrt(sum((v / u)^2))
effect("mean time ratio", exp(d), exp(d - qnorm(.975) * se), exp(d + qnorm(.975) * se),
       2 * pnorm(-abs(d / se)), tolerance = 1e-6)
f <- survfit(Surv(time, 1 - event) ~ sex, lung, conf.type = "log-log")
f <- quantile(f, .5)
for (i in 1:2) {
  add(paste("follow-up", names(m[, 1])[i]), "median", f$quantile[i, 1])
  add(paste("follow-up", names(m[, 1])[i]), "ci low", f$lower[i, 1])
  add(paste("follow-up", names(m[, 1])[i]), "ci high", f$upper[i, 1])
}

# ---- more subgroups: with a model, with strata, with three groups ----
tight <- list(epsilon = 1e-14)
for (old in c(FALSE, TRUE)) {
  d <- lung[lung$old == old, ]
  ratio(paste("subgroup odds ratio", old),
        glm(good ~ sex + ecog0 + age, binomial, transform(d, ecog0 = time > 200),
            control = tight))
  ratio(paste("subgroup strata", old),
        coxph(Surv(time, event) ~ sex + strata(ecog, part), d))
  a <- survdiff(Surv(time, event) ~ sex + strata(ecog, part), d)
  add(paste("subgroup strata", old), "log-rank",
      pchisq(a$chisq, 1, lower.tail = FALSE))
  difference(paste("subgroup mean", old), lm(time ~ sex + age, d), "sex", "Women", "Men")
}
f <- glm(good ~ sex * old + (time > 200) + age, binomial, lung, control = tight)
add("interaction logistic adjust", "p_value",
    summary(f)$coefficients["sexWomen:oldTRUE", 4])
f <- lm(log(time) ~ sex * old + age, lung)
add("interaction mean ratio", "p_value", coef(summary(f))["sexWomen:oldTRUE", 4])
ratio("hazard ratio two strata",
      coxph(Surv(time, event) ~ sex + age + strata(ecog, part), lung))
for (g in c("Low", "High")) {
  d <- adas[adas$arm %in% c("Placebo", g), ]
  d$large <- d$site %in% c(701, 710)
  add(paste("interaction arms", g), "p_value",
      anova(lm(change ~ arm + large + base, d), lm(change ~ arm * large + base, d))[2, 6])
  d <- adas[adas$site %in% c(701, 710), ]
  one <- as.data.frame(summary(contrast(emmeans(lm(change ~ arm + base, d), "arm"),
    list(ifelse(levels(adas$arm) == g, 1, ifelse(levels(adas$arm) == "Placebo", -1, 0)))),
    infer = TRUE))
  effect(paste("subgroup arms", g), one$estimate, one$lower.CL, one$upper.CL, one$p.value)
}

# Cochran's Q is what a weighted mean leaves over
heart <- as.data.frame(xtabs(~ part + sex + good, lung))
yes <- heart$Freq[heart$good == 1]
all <- yes + heart$Freq[heart$good == 0]
key <- heart[heart$good == 1, ]
men <- key$sex == "Men"
p <- yes / all
spread <- function(test, e, v) {
  q <- deviance(lm(e ~ 1, weights = 1 / v))
  add(test, "p_value", pchisq(q, length(e) - 1, lower.tail = FALSE))
}
v <- p * (1 - p) / all
spread("interaction risk difference", p[!men] - p[men], v[!men] + v[men])
v <- (1 - p) / yes
spread("interaction risk ratio", log(p[!men] / p[men]), v[!men] + v[men])

write.csv(do.call(rbind, rows), "validation/expected/tables.csv", row.names = FALSE)
