# Runs examples from the help pages of R itself and keeps their data and numbers.
# Run it with: Rscript validation/r/make.R
# It writes r/examples/<name>/ and r/r_results.csv. Sources and licences: README.md.
local({
  extra <- Sys.getenv("R_LIBS_VALIDATION")
  if (nzchar(extra)) .libPaths(c(extra, .libPaths()))
})
library(survival)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", commandArgs(FALSE), value = TRUE))))
found <- list()
manual <- "https://stat.ethz.ch/R-manual/R-patched/library/%s/html/%s.html"

example <- function(name, topic, what, help, data, values,
                    package = "stats", tolerance = 1e-6) {
  folder <- file.path(here, "examples", name)
  dir.create(folder, recursive = TRUE, showWarnings = FALSE)
  write.csv(data, file.path(folder, "data.csv"), row.names = FALSE, na = "")
  library_of_help <- if (package == "survival") "survival" else "stats"
  address <- if (grepl("^https", help)) help else sprintf(manual, library_of_help, help)
  write.csv(
    data.frame(example = name, procedure = topic, what = what, source = address, place = paste0("?", help)),
    file.path(folder, "about.csv"), row.names = FALSE
  )
  # SAS did not publish these examples, so this list is empty.
  writeLines("element,value,decimals,place", file.path(folder, "expected.csv"))
  version <- if (package == "stats") paste0("R ", getRversion(), " stats") else paste(package, packageVersion(package))
  values <- unlist(values)
  stopifnot(all(nzchar(names(values))), !anyNA(values))
  found[[name]] <<- data.frame(
    example = name, element = names(values),
    value = formatC(as.numeric(values), digits = 15, format = "g", width = 1),
    from = version, tolerance = tolerance
  )
}
test <- function(x, name = "") {
  start <- if (nzchar(name)) paste0(name, " ") else ""
  out <- c(statistic = unname(x$statistic), p = x$p.value)
  if (!is.null(x$parameter) && length(x$parameter) == 1) out <- c(out, df = unname(x$parameter))
  stats::setNames(out, paste0(start, names(out)))
}
ends <- function(x, name = "") stats::setNames(as.numeric(x)[1:2], trimws(paste(name, c("low", "high"))))
table_of <- function(m, row, column) {
  d <- as.data.frame(as.table(m), stringsAsFactors = FALSE)
  stats::setNames(d, c(row, column, "count"))
}

# t-tests

x <- sleep
a <- t.test(extra ~ group, data = x)
b <- t.test(Pair(extra[group == 1], extra[group == 2]) ~ 1, data = x)
example("sleep_t_test", "t-test", "Hours of extra sleep after two drugs, 10 patients", "t.test", x, c(
  test(a, "welch"), difference = a$estimate[[1]] - a$estimate[[2]], ends(a$conf.int, "welch"),
  test(b, "paired"), "paired difference" = b$estimate[[1]], ends(b$conf.int, "paired")
))

x <- mtcars[c("mpg", "am")]
a <- t.test(mpg ~ am, data = x, var.equal = TRUE)
w <- wilcox.test(mpg ~ am, data = x, exact = FALSE)
v <- var.test(mpg ~ am, data = x)
example("mtcars_two_groups", "t-test", "Miles per gallon of 32 cars, automatic and manual", "t.test", x, c(
  test(a, "pooled"), ends(a$conf.int, "pooled"),
  "rank sum W" = w$statistic[[1]], "rank sum p" = w$p.value, "variance p" = v$p.value
))

# Ranks

x <- data.frame(
  before = c(1.83, 0.50, 1.62, 2.48, 1.68, 1.88, 1.55, 3.06, 1.30),
  after = c(0.878, 0.647, 0.598, 2.05, 1.06, 1.29, 1.06, 3.14, 1.29)
)
w <- wilcox.test(x$before, x$after, paired = TRUE, exact = TRUE)
example("depression_signed_rank", "ranks", "Depression scores before and after, 9 patients", "wilcox.test", x, c(
  "V" = w$statistic[[1]], p = w$p.value
))

x <- na.omit(airquality[c("Ozone", "Month")])
example("airquality_kruskal", "ranks", "Ozone in five months", "kruskal.test", x, test(kruskal.test(Ozone ~ Month, data = x)))

x <- as.data.frame(matrix(c(
  5.40, 5.50, 5.55, 5.85, 5.70, 5.75, 5.20, 5.60, 5.50, 5.55, 5.50, 5.40, 5.90, 5.85, 5.70,
  5.45, 5.55, 5.60, 5.40, 5.40, 5.35, 5.45, 5.50, 5.35, 5.25, 5.15, 5.00, 5.85, 5.80, 5.70,
  5.25, 5.20, 5.10, 5.65, 5.55, 5.45, 5.60, 5.35, 5.45, 5.05, 5.00, 4.95, 5.50, 5.50, 5.40,
  5.45, 5.55, 5.50, 5.55, 5.55, 5.35, 5.45, 5.50, 5.55, 5.50, 5.45, 5.25, 5.65, 5.60, 5.40,
  5.70, 5.65, 5.55, 6.30, 6.30, 6.25
), ncol = 3, byrow = TRUE))
names(x) <- c("round_out", "narrow_angle", "wide_angle")
example("rounding_friedman", "ranks", "Three ways to run round first base, 22 players", "friedman.test", x, test(friedman.test(as.matrix(x))))

# Variances and one-way analysis

x <- InsectSprays
example("insect_sprays", "analysis of variance", "Insects left after six sprays", "bartlett.test", x, c(
  test(bartlett.test(count ~ spray, x), "bartlett"),
  test(oneway.test(count ~ spray, x), "welch")[1:2],
  test(oneway.test(count ~ spray, x, var.equal = TRUE), "equal variances")[1:2],
  test(kruskal.test(count ~ spray, x), "kruskal")
))

x <- PlantGrowth
f <- summary(aov(weight ~ group, x))[[1]]
k <- TukeyHSD(aov(weight ~ group, x))$group
example("plant_growth", "analysis of variance", "Weight of plants: control and two treatments",
  "https://stat.ethz.ch/R-manual/R-patched/library/datasets/html/PlantGrowth.html", x, c(
    "F" = f[1, 4], p = f[1, 5],
    unlist(lapply(rownames(k), function(n) stats::setNames(k[n, ], paste(n, c("difference", "low", "high", "p Tukey")))))
  ), tolerance = 1e-5)

x <- warpbreaks
m <- aov(breaks ~ wool + tension, data = x)
f <- summary(m)[[1]]
l <- summary(lm(breaks ~ wool + tension, x))$coefficients
example("warpbreaks_two_way", "linear model", "Breaks of yarn by wool and tension", "TukeyHSD", x, c(
  "wool F" = f[1, 4], "wool p" = f[1, 5], "tension F" = f[2, 4], "tension p" = f[2, 5],
  "B - A" = l[2, 1], "B - A se" = l[2, 2], "M - L" = l[3, 1], "M - L se" = l[3, 2],
  "H - L" = l[4, 1], "H - L se" = l[4, 2]
))

x <- ToothGrowth
l <- summary(lm(len ~ supp * dose, x))
example("tooth_growth", "linear model", "Length of teeth of 60 guinea pigs, vitamin C in two forms",
  "https://stat.ethz.ch/R-manual/R-patched/library/datasets/html/ToothGrowth.html", x, c(
    stats::setNames(l$coefficients[, 1], c("intercept", "VC - OJ", "dose", "VC*dose")),
    stats::setNames(l$coefficients[, 2], paste(c("intercept", "VC - OJ", "dose", "VC*dose"), "se")),
    stats::setNames(l$coefficients[, 4], paste(c("intercept", "VC - OJ", "dose", "VC*dose"), "p")),
    "R-square" = l$r.squared, "residual sd" = l$sigma
  ))

# Counts

m <- matrix(c(3, 1, 1, 3), 2)
f <- fisher.test(m)
example("tea_tasting", "tables", "A lady tastes tea, 8 cups", "fisher.test", table_of(m, "guess", "truth"), c(
  "p, one-sided" = fisher.test(m, alternative = "greater")$p.value, p = f$p.value
))

m <- matrix(c(1, 2, 1, 0, 3, 3, 6, 1, 10, 10, 14, 9, 6, 7, 12, 11), 4)
example("job_satisfaction", "tables", "Income and job satisfaction, 4 by 4", "fisher.test",
  table_of(m, "income", "satisfaction"), c("fisher p" = fisher.test(m)$p.value))

m <- as.matrix(rbind(c(762, 327, 468), c(484, 239, 477)))
example("party_gender", "tables", "Party and gender in a survey", "chisq.test", table_of(m, "gender", "party"),
  test(chisq.test(m)))

m <- matrix(c(794, 86, 150, 570), 2)
example("approval_mcnemar", "tables", "Approval of a president, asked twice", "mcnemar.test", table_of(m, "first", "second"), c(
  test(mcnemar.test(m), "corrected"), test(mcnemar.test(m, correct = FALSE), "plain")
)[c("corrected statistic", "corrected p", "plain statistic", "plain p")])

d <- as.data.frame(UCBAdmissions, stringsAsFactors = FALSE)
names(d) <- c("admit", "gender", "dept", "count")
a <- mantelhaen.test(UCBAdmissions, correct = FALSE)
example("admissions_cmh", "tables", "Admission and gender in six departments", "mantelhaen.test", d, c(
  test(a), "odds ratio" = a$estimate[[1]], ends(a$conf.int, "odds ratio")
))

x <- data.frame(smokers = c(83, 90, 129, 70), patients = c(86, 93, 136, 82))
a <- prop.test(x$smokers, x$patients)
b <- prop.trend.test(x$smokers, x$patients)
example("smokers_four_groups", "shares", "Smokers among lung cancer patients of four studies", "prop.test", x, c(
  test(a), test(b, "trend")
))

x <- data.frame(events = 682, n = 682 + 243)
a <- binom.test(682, 925, p = 3 / 4)
example("mendel_binomial", "shares", "Mendel's peas: 682 of 925 plants are giant", "binom.test", x, c(
  share = a$estimate[[1]], p = a$p.value, "p, smaller tail twice" = 2 * binom.test(682, 925, p = 3 / 4, alternative = "less")$p.value, ends(a$conf.int, "exact")
))

x <- data.frame(events = c(11, 6 + 8 + 7), years = c(800, 1083 + 1050 + 878))
a <- poisson.test(x$events, x$years)
example("rates_two_groups", "rates", "Events in two groups with different time at risk", "poisson.test", x, c(
  "rate ratio" = a$estimate[[1]], ends(a$conf.int, "exact")
))

x <- data.frame(
  lightness = c(44.4, 45.9, 41.9, 53.3, 44.7, 44.1, 50.7, 45.2, 60.1),
  score = c(2.6, 3.1, 2.5, 5.0, 3.6, 4.0, 5.2, 2.8, 3.8)
)
a <- cor.test(x$lightness, x$score)
example("tuna_correlation", "correlation", "Lightness and taste of canned tuna", "cor.test", x, c(
  pearson = a$estimate[[1]], "pearson p" = a$p.value, ends(a$conf.int, "pearson"),
  kendall = cor(x$lightness, x$score, method = "kendall"),
  spearman = cor(x$lightness, x$score, method = "spearman")
))

example("precipitation_normality", "distribution", "Rain in 70 cities", "shapiro.test", data.frame(rain = as.numeric(precip)), c(
  "shapiro-wilk W" = shapiro.test(precip)$statistic[[1]], "shapiro-wilk p" = shapiro.test(precip)$p.value,
  q1 = quantile(precip, 0.25, type = 2)[[1]], median = median(precip), q3 = quantile(precip, 0.75, type = 2)[[1]]
), tolerance = 1e-5)

# Models

x <- data.frame(counts = c(18, 17, 15, 20, 10, 20, 25, 13, 12), outcome = rep(1:3, 3), treatment = rep(1:3, each = 3))
g <- glm(counts ~ factor(outcome) + factor(treatment), family = poisson(), data = x, control = list(epsilon = 1e-14))
l <- summary(g)$coefficients
n <- c("intercept", "outcome 2", "outcome 3", "treatment 2", "treatment 3")
example("dobson_poisson", "count model", "Counts of a randomized trial (Dobson)", "glm", x, c(
  stats::setNames(l[1:3, 1], n[1:3]), stats::setNames(l[, 2], paste(n, "se")), "log likelihood" = as.numeric(logLik(g))
))

x <- infert[c("case", "spontaneous", "induced")]
g <- glm(case ~ spontaneous + induced, data = x, family = binomial(), control = list(epsilon = 1e-14))
l <- summary(g)$coefficients
n <- c("intercept", "spontaneous", "induced")
x2 <- infert[c("case", "spontaneous", "induced", "stratum")]
k <- clogit(case ~ spontaneous + induced + strata(stratum), data = infert, control = coxph.control(eps = 1e-14, iter.max = 50))
s <- summary(k)$coefficients
example("infert_logistic", "logistic model", "Infertility after abortion, matched cases and controls",
  "https://stat.ethz.ch/R-manual/R-patched/library/datasets/html/infert.html", x2, c(
    stats::setNames(l[, 1], n), stats::setNames(l[, 2], paste(n, "se")), stats::setNames(l[, 4], paste(n, "p")),
    stats::setNames(s[, 1], paste("matched", n[2:3])), stats::setNames(s[, 3], paste("matched", n[2:3], "se"))
  ))

# survival

survived <- function(fit, name) {
  q <- quantile(fit, c(0.25, 0.5, 0.75))
  out <- c(q$quantile, q$lower, q$upper)
  stats::setNames(out, paste0(name, c("q25", "median", "q75", "q25 low", "median low", "q75 low", "q25 high", "median high", "q75 high")))
}
exact <- coxph.control(eps = 1e-14, iter.max = 50)
cox <- function(fit, names) {
  s <- summary(fit)
  stats::setNames(
    c(s$coefficients[, 1], s$coefficients[, 3], s$conf.int[, 1], s$conf.int[, 3], s$conf.int[, 4], s$coefficients[, 5]),
    c(outer(names, c("", " se", " ratio", " ratio low", " ratio high", " p"), paste0))
  )
}

x <- lung[c("time", "status", "age", "sex")]
x$status <- x$status - 1
one <- function(k) survfit(Surv(time, status) ~ 1, data = x[x$sex == k, ], conf.type = "log-log")
d <- survdiff(Surv(time, status) ~ sex, data = x)
p <- survdiff(Surv(time, status) ~ sex, data = x, rho = 1)
z <- cox.zph(coxph(Surv(time, status) ~ age + sex, x, control = exact))
year <- summary(one(1), times = 365)
example("lung_survival", "survival", "228 patients with advanced lung cancer", "lung", x, c(
  survived(one(1), "men: "), survived(one(2), "women: "),
  "men: at 365 days" = year$surv, "men: se at 365 days" = year$std.err,
  "log-rank" = d$chisq, "log-rank p" = pchisq(d$chisq, 1, lower.tail = FALSE), "peto" = p$chisq,
  cox(coxph(Surv(time, status) ~ age + sex, x, control = exact), c("age", "sex")),
  "proportional age p" = z$table["age", "p"], "proportional sex p" = z$table["sex", "p"]
), "survival")

x <- ovarian[c("futime", "fustat", "age", "rx")]
d <- survdiff(Surv(futime, fustat) ~ rx, data = x)
example("ovarian_survival", "survival", "26 women with ovarian cancer, two treatments", "survdiff", x, c(
  "log-rank" = d$chisq, "log-rank p" = pchisq(d$chisq, 1, lower.tail = FALSE),
  "expected 1" = d$exp[1], "expected 2" = d$exp[2],
  cox(coxph(Surv(futime, fustat) ~ rx + age, x, control = exact), c("rx", "age"))
), "survival")

x <- veteran[c("time", "status", "trt", "celltype", "karno")]
d <- survdiff(Surv(time, status) ~ trt + strata(celltype), data = x)
example("veteran_strata", "survival", "137 men with lung cancer, strata of cell type", "veteran", x, c(
  "log-rank, strata cell" = d$chisq, "log-rank, strata cell p" = pchisq(d$chisq, 1, lower.tail = FALSE),
  cox(coxph(Surv(time, status) ~ trt + karno + strata(celltype), x, control = exact), c("trt", "karno"))
), "survival")

x <- heart[c("start", "stop", "event", "age", "surgery", "transplant", "id")]
x$transplant <- as.integer(as.character(x$transplant))
f <- coxph(Surv(start, stop, event) ~ age + surgery + transplant, x, control = exact)
example("heart_transplant", "survival", "Heart transplant as something that changes over time", "heart", x,
  cox(f, c("age", "surgery", "transplant")), "survival")

x <- mgus2[c("ptime", "pstat", "futime", "death", "sex")]
x$time <- ifelse(x$pstat == 0, x$futime, x$ptime)
x$kind <- ifelse(x$pstat == 0, 2 * x$death, 1)
x <- x[c("time", "kind", "sex")]
f <- survfit(Surv(time, factor(kind, 0:2)) ~ 1, data = x)
s <- summary(f, times = c(60, 120, 240))
example("mgus2_competing", "survival", "1384 patients: plasma cell disease, or death before it", "mgus2", x, c(
  stats::setNames(s$pstate[, 2], paste("disease at", c(60, 120, 240), "months")),
  stats::setNames(s$pstate[, 3], paste("death at", c(60, 120, 240), "months"))
), "survival")

out <- do.call(rbind, found)
write.csv(out, file.path(here, "r_results.csv"), row.names = FALSE)
cat(length(found), "examples,", nrow(out), "numbers\n")
