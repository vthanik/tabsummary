# Expected values for tests/tables (test_quick_checks.py, test_model.py, test_compare.py),
# tests/figures/test_heatmap_figure.py and tests/stat/test_multiple.py, from
# the printed output of SAS and from R. It also writes the two data sets of SAS.
# Run from the root of the repository: Rscript validation/derive/fuller.R
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
suppressPackageStartupMessages({
  library(emmeans)
  library(mvtnorm)
})
here <- "R script validation/derive/fuller.R"
rows <- list()
put <- function(test, element, value, tolerance, source, citation) {
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element, value = value, tolerance = tolerance,
    source = source, citation = citation
  )
}
add <- function(test, element, value, source, tolerance = 1e-6) {
  value <- ifelse(is.na(value), "nan", sprintf("%.15g", as.numeric(value)))
  put(test, element, value, tolerance, source, here)
}
# Typed from the page: half of the last printed digit
printed <- function(test, element, value, citation) {
  digits <- ifelse(grepl("\\.", value), nchar(sub(".*\\.", "", value)), 0)
  put(test, element, value, 0.5001 * 10^-digits, "SAS", citation)
}

# ---- the expected counts of a cross table ----
freq <- "SAS/STAT 15.1 User's Guide, FREQ Procedure, Output 44.1.3"
hair <- c("black", "dark", "fair", "medium", "red")
want <- list(
  blue = c("6.409", "53.024", "66.425", "63.220", "32.921"),
  brown = c("9.845", "81.446", "102.031", "97.109", "50.568"),
  green = c("5.745", "47.530", "59.543", "56.671", "29.510")
)
for (eyes in names(want)) printed("eyes hair", paste(eyes, hair), want[[eyes]], freq)
freq <- "SAS/STAT 15.1 User's Guide, FREQ Procedure, Output 44.1.2"
printed("eyes hair", c("total blue", "total brown", "total green"),
        c("222", "341", "199"), freq)
printed("eyes hair", paste("total", hair), c("22", "182", "228", "217", "113"), freq)
printed("eyes hair", c("percent blue", "percent brown", "percent green"),
        c("29.13", "44.75", "26.12"), freq)
printed("eyes hair", paste("percent", hair),
        c("2.89", "23.88", "29.92", "28.48", "14.83"), freq)

# ---- correlations: the data of the package's own example, and cor.test ----
people <- read.csv("validation/sas/examples/corr_fitness/data.csv")
pairs <- combn(names(people), 2, simplify = FALSE)
for (p in pairs) {
  both <- people[complete.cases(people[p]), p]
  one <- cor.test(both[[1]], both[[2]])
  test <- paste("correlation", p[1], p[2])
  add(test, c("value", "p_value"), c(one$estimate, one$p.value), "stats::cor.test")
  # Fisher's limits with the bias taken off, as PROC CORR FISHER gives them
  n <- nrow(both)
  r <- unname(one$estimate)
  z <- atanh(r) - r / (2 * (n - 1)) + c(-1, 1) * qnorm(.975) / sqrt(n - 3)
  add(test, c("conf_low", "conf_high"), tanh(z), "R by the formula of PROC CORR")
}

# ---- linear models: sums of squares, R squared, variance inflation ----
two <- read.csv("validation/data/models_two_way.csv")
glm <- "SAS/STAT 15.1 User's Guide, GLM Procedure, Output 50.3.2"
printed("two way", c("model df", "model ss", "model ms", "model f"),
        c("11", "4259.338506", "387.212591", "3.51"), glm)
printed("two way", c("residual df", "residual ss", "residual ms"),
        c("46", "5080.816667", "110.452536"), glm)
printed("two way", c("total df", "total ss"), c("57", "9340.155172"), glm)
printed("two way", c("r_squared", "residual_sd"), c("0.456024", "10.50964"), glm)
printed("two way", paste(c("drug", "disease", "drug:disease"), "ss"),
        c("2997.471860", "415.873046", "707.266259"), glm)
printed("two way", paste(c("drug", "disease", "drug:disease"), "ms"),
        c("999.157287", "207.936523", "117.877710"), glm)

fitness <- read.table(text = "
44 89.47 44.609 11.37 62 178 182   40 75.07 45.313 10.07 62 185 185
44 85.84 54.297 8.65 45 156 168    42 68.15 59.571 8.17 40 166 172
38 89.02 49.874 9.22 55 178 180    47 77.45 44.811 11.63 58 176 176
40 75.98 45.681 11.95 70 176 180   43 81.19 49.091 10.85 64 162 170
44 81.42 39.442 13.08 63 174 176   38 81.87 60.055 8.63 48 170 186
44 73.03 50.541 10.13 45 168 168   45 87.66 37.388 14.03 56 186 192
45 66.45 44.754 11.12 51 176 176   47 79.15 47.273 10.60 47 162 164
54 83.12 51.855 10.33 50 166 170   49 81.42 49.156 8.95 44 180 185
51 69.63 40.836 10.95 57 168 172   51 77.91 46.672 10.00 48 162 168
48 91.63 46.774 10.25 48 162 164   49 73.37 50.388 10.08 67 168 168
57 73.37 39.407 12.63 58 174 176   54 79.38 46.080 11.17 62 156 165
52 76.32 45.441 9.63 48 164 166    50 70.87 54.625 8.92 48 146 155
51 67.25 45.118 11.08 48 172 172   54 91.63 39.203 12.88 44 168 172
51 73.71 45.790 10.47 59 186 188   57 59.08 50.545 9.93 49 148 155
49 76.32 48.673 9.40 56 186 188    48 61.24 47.920 11.50 52 170 176
52 82.78 47.467 10.50 53 170 172   NA NA NA NA NA NA NA
")
half <- c("age", "weight", "oxygen", "runtime", "restpulse", "runpulse", "maxpulse")
fitness <- rbind(setNames(fitness[1:7], half), setNames(fitness[8:14], half))
fitness <- fitness[!is.na(fitness$age), ]
stopifnot(nrow(fitness) == 31)
write.csv(fitness, "validation/data/models_fitness.csv", row.names = FALSE,
          quote = FALSE)
reg <- "SAS/STAT 15.1 User's Guide, REG Procedure, Figure 102.37"
printed("fitness", c("model df", "model ss", "model ms", "model f"),
        c("6", "722.54361", "120.42393", "22.43"), reg)
printed("fitness", c("residual df", "residual ss", "residual ms"),
        c("24", "128.83794", "5.36825"), reg)
printed("fitness", c("total df", "total ss"), c("30", "851.38154"), reg)
printed("fitness", c("residual_sd", "r_squared", "adjusted_r_squared"),
        c("2.31695", "0.8487", "0.8108"), reg)
printed("fitness vif",
        c("runtime", "age", "weight", "runpulse", "maxpulse", "restpulse"),
        c("1.59087", "1.51284", "1.15533", "8.43727", "8.74385", "1.41559"), reg)

# A category with three levels, and an interaction: generalized VIF of car
birth <- read.csv("validation/data/models_birth.csv")
birth$race <- relevel(factor(birth$race), "white")
fit <- lm(bwt ~ age + race + smoke, birth)
v <- car::vif(fit)
add("birth vif", rownames(v), v[, "GVIF"], "car::vif")
s <- summary(fit)
add("birth fit", c("r_squared", "adjusted_r_squared", "residual_sd"),
    c(s$r.squared, s$adj.r.squared, s$sigma), "stats::lm")
a <- car::Anova(fit, type = 3)
for (x in c("age", "race", "smoke")) {
  add("birth fit", paste(x, "ss"), a[x, "Sum Sq"], "car::Anova")
}
v <- car::vif(lm(y ~ factor(drug) + factor(disease), two))
add("two way vif", c("drug", "disease"), v[, "GVIF"], "car::vif")

# ---- logistic models: ROC area, R squared, Hosmer and Lemeshow ----
remission <- read.table(text = "
1 .8 .83 .66 1.9 1.1 .996
1 .9 .36 .32 1.4 .74 .992
0 .8 .88 .7 .8 .176 .982
0 1 .87 .87 .7 1.053 .986
1 .9 .75 .68 1.3 .519 .98
0 1 .65 .65 .6 .519 .982
1 .95 .97 .92 1 1.23 .992
0 .95 .87 .83 1.9 1.354 1.02
0 1 .45 .45 .8 .322 .999
0 .95 .36 .34 .5 0 1.038
0 .85 .39 .33 .7 .279 .988
0 .7 .76 .53 1.2 .146 .982
0 .8 .46 .37 .4 .38 1.006
0 .2 .39 .08 .8 .114 .99
0 1 .9 .9 1.1 1.037 .99
1 1 .84 .84 1.9 2.064 1.02
0 .65 .42 .27 .5 .114 1.014
0 1 .75 .75 1 1.322 1.004
0 .5 .44 .22 .6 .114 .99
1 1 .63 .63 1.1 1.072 .986
0 1 .33 .33 .4 .176 1.01
0 .9 .93 .84 .6 1.591 1.02
1 1 .58 .58 1 .531 1.002
0 .95 .32 .3 1.6 .886 .988
1 1 .6 .6 1.7 .964 .99
1 1 .69 .69 .9 .398 .986
0 1 .73 .73 .7 .398 .986
", col.names = c("remiss", "cell", "smear", "infil", "li", "blast", "temp"))
write.csv(remission, "validation/data/models_remission.csv", row.names = FALSE,
          quote = FALSE)
logistic <- "SAS/STAT 15.1 User's Guide, LOGISTIC Procedure, Output 76.1.6"
partition <- read.table(text = "
3 0 0.00 3 3.00
3 0 0.01 3 2.99
3 0 0.19 3 2.81
3 0 0.56 3 2.44
4 1 1.09 3 2.91
3 2 1.35 1 1.65
3 2 1.84 1 1.16
3 3 2.15 0 0.85
2 1 1.80 1 0.20
", colClasses = "character",
  col.names = c("rows", "events", "expected_events", "no_events",
                "expected_no_events"))
for (x in names(partition)) {
  printed("remission groups", paste(x, 1:9), partition[[x]], logistic)
}
printed("remission", c("statistic", "df", "p_value"), c("6.2983", "7", "0.5054"),
        logistic)
printed("remission", "roc_area", "0.889",
        "SAS/STAT 15.1 User's Guide, LOGISTIC Procedure, Example 76.1")

# The disease counts of Output 76.7: one row for each person
tight <- glm.control(epsilon = 1e-14, maxit = 100)
disease <- c(0, 0, 0, 7, 6, 17)
n <- c(14, 20, 19, 18, 12, 17)
age <- c(25, 35, 45, 55, 65, 75)
people <- data.frame(
  age = rep(age, n),
  sick = unlist(Map(function(d, n) rep(1:0, c(d, n - d)), disease, n))
)
write.csv(people, "validation/data/models_disease.csv", row.names = FALSE,
          quote = FALSE)
printed("disease", "r_squared", "0.5215",
        "SAS/STAT 15.1 User's Guide, LOGISTIC Procedure, Output 76.7.2")

# The same grouping as SAS, written from its text ("The Hosmer-Lemeshow
# Goodness-of-Fit Test"), for models with many tied probabilities
hosmer <- function(y, p, groups = 10) {
  p <- signif(p, 12)
  size <- as.vector(table(p))
  target <- floor(length(p) / groups + 0.5)
  group <- integer(0)
  now <- 1
  have <- 0
  for (f in size) {
    fits <- now == groups || have == 0 ||
      (have < target && have + floor(f / 2) <= target)
    if (!fits) {
      now <- now + 1
      have <- 0
    }
    have <- have + f
    group <- c(group, now)
  }
  last <- sum(size[group == now])
  if (now > 1 && last < length(p) / (2 * groups)) group[group == now] <- now - 1
  g <- group[match(p, sort(unique(p)))]
  o <- tapply(y, g, sum)
  e <- tapply(p, g, sum)
  m <- tapply(p, g, length)
  x <- sum((o - e)^2 / (e * (1 - e / m)))
  list(o = o, e = e, m = m, x = x, df = length(m) - 2)
}
logit <- function(name, formula, data, tolerance = 1e-6) {
  fit <- glm(formula, binomial, data, control = tight)
  p <- fitted(fit)
  y <- fit$y
  none <- glm(update(formula, . ~ 1), binomial, model.frame(fit), control = tight)
  r2 <- 1 - exp(2 * (as.numeric(logLik(none)) - as.numeric(logLik(fit))) / length(y))
  area <- as.numeric(pROC::auc(y, signif(p, 12), quiet = TRUE, direction = "<"))
  add(name, "roc_area", area, "pROC::auc")
  add(name, "r_squared", r2, "stats::glm, 1 - (L0 / L)^(2 / n)")
  h <- hosmer(y, p)
  source <- "R by the text of PROC LOGISTIC"
  add(name, c("statistic", "df", "p_value"),
      c(h$x, h$df, pchisq(h$x, h$df, lower.tail = FALSE)), source, tolerance)
  k <- seq_along(h$m)
  add(paste(name, "groups"), paste("rows", k), h$m, source)
  add(paste(name, "groups"), paste("events", k), h$o, source)
  add(paste(name, "groups"), paste("expected_events", k), h$e, source)
}
logit("remission R", remiss ~ cell + li + temp, remission)
logit("birth logistic", low ~ age + race + smoke, birth)
logit("birth ties", low ~ race + smoke, birth)
logit("disease R", sick ~ age, people)

# ---- Dunnett and Tukey for adjusted means ----
# The exact probability without random numbers: the normal integral of mvtnorm by
# Miwa's algorithm, averaged over the distribution of the standard deviation.
exact <- function(t, df, corr) {
  k <- ncol(corr)
  inside <- function(s) vapply(s, function(one) {
    as.numeric(pmvnorm(rep(-abs(t) * one, k), rep(abs(t) * one, k), corr = corr,
      algorithm = Miwa(steps = if (k <= 3) 2048 else 256)
    ))
  }, 0)
  density <- function(s) exp(log(2) + df / 2 * log(df / 2) - lgamma(df / 2) +
                               (df - 1) * log(s) - df * s^2 / 2)
  1 - integrate(function(s) inside(s) * density(s), 0, Inf, rel.tol = 1e-9,
                subdivisions = 500)$value
}
adjusted <- function(name, fit, term, how = "exact", tolerance = 1e-6) {
  means <- emmeans(fit, term)
  d <- contrast(means, "trt.vs.ctrl", ref = 1, adjust = "none")
  s <- as.data.frame(d)
  v <- vcov(d)
  corr <- cov2cor(v)
  dimnames(corr) <- NULL
  level <- levels(means)[[term]]
  for (i in seq_len(nrow(s))) {
    t <- s$t.ratio[i]
    value <- if (how == "exact") {
      exact(t, s$df[i], corr)
    } else {
      set.seed(1)
      k <- nrow(corr)
      1 - as.numeric(pmvt(rep(-abs(t), k), rep(abs(t), k), df = s$df[i], corr = corr,
                          algorithm = GenzBretz(maxpts = 2e7, abseps = 2e-7)))
    }
    source <- "emmeans and mvtnorm"
    add(paste(name, "dunnett"), level[i + 1], value, source, tolerance)
    add(paste(name, "plain"), level[i + 1], s$p.value[i], "emmeans")
  }
  all <- as.data.frame(pairs(means, adjust = "tukey"))
  pair <- combn(level, 2)
  add(paste(name, "tukey"), paste(pair[2, ], pair[1, ]), all$p.value,
      "emmeans, adjust = \"tukey\"")
}
two$drug <- factor(two$drug)
two$disease <- factor(two$disease)
adjusted("drug", lm(y ~ drug + disease, two), "drug")
adas <- read.csv("validation/data/models_adas_week24.csv")
adas$arm <- factor(adas$arm, c("Placebo", "Low", "High"))
adas$site <- factor(adas$site)
adjusted("arm", lm(change ~ arm + base + site, adas), "arm")
adjusted("arm base", lm(change ~ arm + base, adas), "arm")
# 6 groups of unequal size: 5 comparisons
six <- droplevels(subset(adas, site %in% names(sort(-table(site)))[1:6]))
adjusted("six sites", lm(change ~ site + base + arm, six), "site")
# Every site: 10 comparisons or more, by a simulation with a small error
adjusted("all sites", lm(change ~ site + base + arm, adas), "site", "simulation",
         2e-5)

out <- do.call(rbind, rows)
write.csv(out, "validation/expected/fuller.csv", row.names = FALSE)
cat(nrow(out), "numbers\n")
