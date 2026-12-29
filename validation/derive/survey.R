# Expected values for tests/stat/test_survey.py and tests/tables/test_weights.py.
# Run from the root of the repository: Rscript validation/derive/survey.R
# R package survey (Lumley): only run, nothing copied. Its public data: api (schools of
# California) and nhanes (a part of NHANES 2009-2010).
.libPaths(c(Sys.getenv("TS_RLIB"), .libPaths()))
suppressMessages(library(survey))
options(survey.lonely.psu = "fail")
data(api)
data(nhanes)
rows <- list()
here <- "R script validation/derive/survey.R"
add <- function(test, element, value, tolerance = NULL, source = "R survey",
                citation = here) {
  value <- as.numeric(value)
  if (is.null(tolerance)) tolerance <- pmax(abs(value), 1e-3) * 1e-8
  rows[[length(rows) + 1]] <<- data.frame(
    test = test, element = element,
    value = ifelse(is.na(value), "nan", sprintf("%.15g", value)),
    tolerance = tolerance, source = source, citation = citation
  )
}
save <- function(data, name) {
  write.csv(data, file.path("validation/data", paste0("survey_", name, ".csv")),
            row.names = FALSE, quote = FALSE, na = "")
}

# ---- Data ----
pick <- c("stype", "dnum", "snum", "api99", "api00", "meals", "awards", "sch.wide",
          "pw", "fpc")
names_of <- sub(".", "_", pick, fixed = TRUE)
strat <- setNames(apistrat[pick], names_of)
clus1 <- setNames(apiclus1[pick], names_of)
clus2 <- setNames(apiclus2[c(setdiff(pick, "fpc"), "fpc1", "fpc2")],
                  c(setdiff(names_of, "fpc"), "fpc1", "fpc2"))
people <- setNames(nhanes[c("SDMVSTRA", "SDMVPSU", "WTMEC2YR", "race", "agecat",
                            "RIAGENDR", "HI_CHOL")],
                   c("stratum", "psu", "wt", "race", "age", "sex", "high_chol"))
people$age <- c("0-19", "20-39", "40-59", "60+")[as.integer(people$age)]
save(strat, "apistrat")
save(clus1, "apiclus1")
save(clus2, "apiclus2")
save(people, "nhanes")

designs <- list(
  apistrat = svydesign(~1, strata = ~stype, weights = ~pw, data = strat),
  `apistrat fpc` = svydesign(~1, strata = ~stype, weights = ~pw, fpc = ~fpc, data = strat),
  apiclus1 = svydesign(~dnum, weights = ~pw, data = clus1),
  `apiclus1 fpc` = svydesign(~dnum, weights = ~pw, fpc = ~fpc, data = clus1),
  # Only the first stage counts here, as in SAS.
  `apiclus2 fpc` = svydesign(~dnum, weights = ~pw, fpc = ~fpc1, data = clus2)
)

# ---- Numbers, for all rows and for the subgroup of elementary schools ----
levels <- c(0.95, 0.9)
numbers <- function(d, key, y, df = degf(d), sas = TRUE) {
  f <- reformulate(y)
  m <- svymean(f, d, na.rm = TRUE)
  s <- svytotal(f, d, na.rm = TRUE)
  add(key, c("mean", "se", "total", "total se", "sd", "df"),
      c(coef(m), SE(m), coef(s), SE(s), sqrt(svyvar(f, d, na.rm = TRUE)[1]), df))
  for (level in levels) {
    add(key, paste(c("low", "high"), level), confint(m, level = level, df = df))
    add(key, paste("total", c("low", "high"), level), confint(s, level = level, df = df))
    q <- svyquantile(f, d, c(0.25, 0.5, 0.75), ci = TRUE, alpha = 1 - level,
                     df = df, na.rm = TRUE)[[1]]
    for (i in 1:3) {
      p <- rownames(q)[i]
      add(key, paste("step", p, c("low", "high"), level), q[i, 2:3])
      if (level == 0.95) add(key, paste("step", p, c("value", "se")), q[i, c(1, 4)])
    }
    # The rule of SAS from its manual: a line through the points of the distribution
    # function, with one point for each different value. For svyquantile that is
    # qrule = "hf4" when no value stands twice, which is checked below.
    if (sas) for (p in c(0.25, 0.5, 0.75)) {
      x <- d$variables[[y]]
      w <- weights(d)
      ok <- !is.na(x) & w > 0
      size <- tapply(w[ok], x[ok], sum)
      at <- as.numeric(names(size))
      reach <- cumsum(size) / sum(size)
      find <- approxfun(reach, at, rule = 2, ties = "ordered")
      v <- find(p)
      d$variables$below <- ifelse(is.na(x), NA, as.numeric(x <= v))
      b <- svymean(~below, d, na.rm = TRUE)
      t <- qt((1 + level) / 2, df)
      half <- (find(coef(b) + t * SE(b)) - find(coef(b) - t * SE(b))) / 2
      add(key, paste("interpolated", p, c("low", "high"), level), v + c(-1, 1) * half,
          source = "SAS/STAT 15.1 formula, errors from R survey",
          citation = "SURVEYMEANS, Details, Quantiles, p. 9832")
      if (level == 0.95) {
        add(key, paste("interpolated", p, c("value", "se")), c(v, half / t),
            source = "SAS/STAT 15.1 formula, errors from R survey",
            citation = "SURVEYMEANS, Details, Quantiles, p. 9832")
      }
    }
  }
}
for (name in names(designs)) {
  d <- designs[[name]]
  numbers(d, paste("numbers", name), "api00")
  if (name != "apistrat" && name != "apistrat fpc") {
    numbers(subset(d, stype == "E"), paste("numbers", name, "E"), "api00", degf(d))
  } else {
    numbers(subset(d, awards == "Yes"), paste("numbers", name, "Yes"), "api00", degf(d))
  }
}
nh <- svydesign(~psu, strata = ~stratum, weights = ~wt, nest = TRUE, data = people)
# api00 with a tiny step, so that no value stands twice: then hf4 is the SAS rule.
strat$single <- strat$api00 + seq_len(nrow(strat)) / 1e4
d <- svydesign(~1, strata = ~stype, weights = ~pw, data = strat)
q <- svyquantile(~single, d, c(0.1, 0.25, 0.5, 0.9), qrule = "hf4", ci = FALSE)
add("quantile single", c(0.1, 0.25, 0.5, 0.9), q[[1]], 1e-6)

# ---- Percents ----
share <- function(d, key, y, df = degf(d), overall = 0) {
  f <- reformulate(y)
  m <- svymean(f, d, na.rm = TRUE)
  p <- coef(m)
  se <- as.numeric(SE(m))
  add(key, c("share", "se"), c(p, se))
  n <- sum(!is.na(d$variables[[y]]) & weights(d) > 0)
  for (level in levels) {
    add(key, paste("wald", c("low", "high"), level), confint(m, level = level, df = df))
    v <- svyciprop(f, d, method = "logit", level = level, df = df, na.rm = TRUE)
    add(key, paste("logit", c("low", "high"), level), attr(v, "ci"), 1e-7)
    # SURVEYFREQ, Details, Confidence Limits for Proportions, p. 9532.
    t <- function(k) qt((1 + level) / 2, k)
    e <- n / (se^2 / ((1 - overall) * p * (1 - p) / (n - 1))) * (t(n - 1) / t(df))^2
    e <- min(e, n)
    a <- (1 - level) / 2
    v <- c(qbeta(a, p * e, e - p * e + 1), qbeta(1 - a, p * e + 1, e - p * e))
    add(key, paste("exact", c("low", "high"), level), v,
        source = "SAS/STAT 15.1 formula, errors from R survey",
        citation = "SURVEYFREQ, Details, Confidence Limits for Proportions, p. 9532")
    v <- suppressWarnings(prop.test(p * e, e, conf.level = level, correct = FALSE))$conf.int
    add(key, paste("wilson", c("low", "high"), level), v,
        source = "SAS/STAT 15.1 formula, errors from R survey",
        citation = "SURVEYFREQ, Details, Confidence Limits for Proportions, p. 9532")
  }
}
yes <- function(d) update(d, yes = as.numeric(awards == "Yes"))
share(yes(designs$apistrat), "share apistrat", "yes")
share(yes(designs$`apistrat fpc`), "share apistrat fpc", "yes", overall = 200 / 6194)
share(yes(designs$apiclus1), "share apiclus1", "yes")
share(subset(yes(designs$apiclus1), stype == "E"), "share apiclus1 E", "yes", 14)
share(nh, "share nhanes", "high_chol")
# R keeps the rows without a value for the error. Without them it is the way of SAS.
share(svydesign(~psu, strata = ~stratum, weights = ~wt, nest = TRUE,
                data = people[!is.na(people$high_chol), ]),
      "share nhanes left out", "high_chol")
share(subset(nh, race == 2), "share nhanes race 2", "high_chol", degf(nh))

# ---- Two groups ----
for (name in names(designs)) {
  d <- yes(designs[[name]])
  key <- paste("two groups", name)
  full <- svyttest(api00 ~ awards, d)
  gap <- as.numeric(full$estimate)
  se <- gap / as.numeric(full$statistic)
  add(key, c("difference", "se", "t"), c(gap, se, full$statistic))
  add(key, "p, one df less", full$p.value)
  for (level in levels) {
    add(key, paste(c("low", "high"), level), gap + c(-1, 1) * se * qt((1 + level) / 2, degf(d)))
  }
  add(key, "p", 2 * pt(-abs(full$statistic), degf(d)))
  both <- svyby(~I(sch_wide == "Yes"), ~awards, d, svymean, covmat = TRUE)
  k <- length(coef(both))
  v <- svycontrast(both, c(0, 0, -1, 1))
  add(key, c("share difference", "share difference se"), c(coef(v), SE(v)))
  # One place for each value in the population, and then the t test of the places.
  place <- function(d, y) {
    x <- d$variables[[y]]
    w <- weights(d)
    vapply(x, function(v) sum(w * ((x < v) + (x == v) / 2)), 0) / sum(w)
  }
  d$variables$place <- place(d, "api00")
  r <- svyttest(place ~ awards, d)
  add(key, c("rank difference", "rank t", "rank p, one df less"),
      c(r$estimate, r$statistic, r$p.value))
  r <- regTermTest(svyglm(api00 ~ stype, d), ~stype)
  add(key, c("anova F", "anova p, two df less"), c(r$Ftest, r$p))
  r <- regTermTest(svyglm(place ~ stype, d), ~stype)
  add(key, c("kruskal F", "kruskal p, two df less"), c(r$Ftest, r$p))
}
# svyranktest itself: where all weights are equal, or no value stands twice.
r <- svyranktest(api00 ~ awards, designs$apiclus1)
add("svyranktest", c("apiclus1 t", "apiclus1 p"), c(r$statistic, r$p.value))
r <- svyranktest(api00 ~ stype, designs$apiclus1)
# The chi-square stands in $parameter, the 2 in $statistic.
add("svyranktest", c("apiclus1 three F", "apiclus1 three p"),
    c(r$parameter[1] / 2, r$p.value))
r <- svyranktest(single ~ awards, svydesign(~1, strata = ~stype, weights = ~pw, data = strat))
add("svyranktest", c("single t", "single p"), c(r$statistic, r$p.value))

# ---- Rao and Scott ----
chi <- function(d, key, a, b, overall = 0) {
  f <- reformulate(c(a, b))
  r <- svychisq(f, d)
  add(key, c("second F", "second df", "second df2", "second p"),
      c(r$statistic, r$parameter, r$p.value), 1e-7 * pmax(1, c(1, 1, r$parameter[2], 1)))
  # The first order test: formula of the SAS manual, with the errors of svymean.
  x <- d$variables
  ok <- !is.na(x[[a]]) & !is.na(x[[b]])
  d <- d[ok, ]
  n <- sum(ok)
  d <- update(d, r = factor(get(a)), c = factor(get(b)), rc = interaction(get(a), get(b)))
  part <- function(f) {
    m <- svymean(f, d)
    p <- coef(m)
    v <- SE(m)^2
    sum(ifelse(p > 0, (1 - p) * v / ((1 - overall) * p * (1 - p) / (n - 1)), 0), na.rm = TRUE)
  }
  k <- (nlevels(d$variables$r) - 1) * (nlevels(d$variables$c) - 1)
  effect <- (part(~rc) - part(~r) - part(~c)) / k
  pearson <- suppressWarnings(chisq.test(svytable(~r + c, d, Ntotal = n), correct = FALSE))$statistic
  q <- pearson / effect
  add(key, c("pearson", "correction", "chi-square", "chi-square p", "F", "p"),
      c(pearson, effect, q, pchisq(q, k, lower.tail = FALSE), q / k,
        pf(q / k, k, k * degf(d), lower.tail = FALSE)),
      source = "SAS/STAT 15.1 formula, errors from R survey",
      citation = "SURVEYFREQ, Details, Rao-Scott Chi-Square Test, p. 9549")
}
for (name in names(designs)) {
  overall <- c(apistrat = 0, `apistrat fpc` = 200 / 6194, apiclus1 = 0,
               `apiclus1 fpc` = 15 / 757, `apiclus2 fpc` = 40 / 757)[[name]]
  chi(designs[[name]], paste("chi", name, "awards"), "stype", "awards", overall)
  chi(designs[[name]], paste("chi", name, "wide"), "sch_wide", "awards", overall)
}
chi(svydesign(~psu, strata = ~stratum, weights = ~wt, nest = TRUE,
              data = people[!is.na(people$high_chol), ]),
    "chi nhanes", "race", "high_chol")

# ---- What a table shows: groups as subgroups of the design ----
d <- update(designs$apistrat, wide = as.numeric(sch_wide == "Yes"), one = 1)
for (g in c("No", "Yes")) {
  part <- subset(d, awards == g)
  m <- svymean(~wide, part)
  add(paste("table awards", g), c("N", "n wide", "percent", "low", "high", "median"),
      c(coef(svytotal(~one, part)), coef(svytotal(~wide, part)), 100 * coef(m),
        100 * confint(m, df = degf(d)), svyquantile(~api00, part, 0.5, ci = FALSE)[[1]]))
}
# Rows without a value are left out of the design first, as SAS does.
known <- svydesign(~psu, strata = ~stratum, weights = ~wt, nest = TRUE,
                   data = people[!is.na(people$high_chol), ])
part <- subset(known, race == 2)
m <- svymean(~high_chol, part)
add("table race 2", c("N", "n high", "percent", "low", "high", "missing"),
    c(sum(people$wt[people$race == 2]), coef(svytotal(~high_chol, part)), 100 * coef(m),
      100 * confint(m, df = degf(known)),
      sum(people$wt[people$race == 2 & is.na(people$high_chol)])))
gap <- svyttest(high_chol ~ I(race == 2), subset(known, race %in% 1:2))
se <- gap$estimate / gap$statistic
add("table race 2", c("difference", "difference low", "difference high"),
    100 * (as.numeric(gap$estimate) + c(0, -1, 1) * as.numeric(se) * qt(0.975, degf(known))))

# Every row is a cluster here, so a row that is left out changes the error.
d <- update(d, wide = ifelse(api00 > 700, NA, wide), known = api00 <= 700,
            wide_all = ifelse(api00 > 700, 0, wide))
known <- svydesign(~1, strata = ~stype, weights = ~pw, data = d$variables[d$variables$known, ])
ways <- list(known = svymean(~wide, subset(known, awards == "No")),
             group = svymean(~wide_all, subset(d, awards == "No")))
for (way in names(ways)) {
  add(paste("table missing", way), c("percent", "low", "high"),
      100 * c(coef(ways[[way]]),
              confint(ways[[way]], df = degf(if (way == "known") known else d))))
}

# ---- Printed in the SAS manual ----
sas <- function(test, element, value, place, book = "surveymeans") {
  digits <- nchar(sub("^[^.]*\\.?", "", value))
  add(test, element, value, 0.5000001 * 10^-digits, "SAS/STAT 15.1",
      paste0("https://support.sas.com/documentation/onlinedoc/stat/151/", book, ".pdf ", place))
}
ice <- c("mean", "se", "low", "high")
sas("ice cream simple", ice, c("8.750000", "0.845139", "7.04054539", "10.4594546"), "Figure 118.1")
sas("ice cream simple", paste("less", ice), c("0.575000", "0.078761", "0.41568994", "0.7343101"), "Figure 118.1")
sas("ice cream strata", ice, c("9.141298", "0.531799", "8.06377052", "10.2188254"), "Figure 118.5")
sas("ice cream strata", paste("less", ice), c("0.544555", "0.058424", "0.42617678", "0.6629323"), "Figure 118.5")
sas("ice cream strata", paste("more", ice), c("0.455445", "0.058424", "0.33706769", "0.5738232"), "Figure 118.5")
sas("ice cream clusters", ice, c("8.923860", "0.650859", "7.51776370", "10.3299565"), "Output 118.1.3")
sas("ice cream clusters", paste("less", ice), c("0.561437", "0.056368", "0.43966057", "0.6832130"), "Output 118.1.3")
sas("ice cream missing", c("mean", "se", "total", "total se"), c("9.770542", "0.652347", "32139", "3515.126876"), "Output 118.4.2")
sas("ice cream grades", paste("7", ice), c("5.000000", "0.763551", "3.4018694", "6.5981306"), "Output 118.6.1")
sas("ice cream grades", paste("8", ice), c("15.444444", "1.126773", "12.8461011", "18.0427878"), "Output 118.6.1")
sas("ice cream grades", paste("9", ice), c("10.090909", "0.971908", "7.9253640", "12.2564542"), "Output 118.6.1")
gap <- c("difference", "se")
sas("ice cream grades", paste("7 8", gap), c("-10.444444", "1.361113"), "Output 118.6.2")
sas("ice cream grades", paste("7 9", gap), c("-5.090909", "1.235967"), "Output 118.6.2")
sas("ice cream grades", paste("8 9", gap), c("5.353535", "1.488026"), "Output 118.6.2")
sas("ice cream grades", paste("8 F", ice), c("15.600000", "1.355626", "12.4739216", "18.7260784"), "Output 118.6.4")
sas("ice cream grades", paste("8 M", ice), c("15.250000", "1.880699", "10.9131011", "19.5868989"), "Output 118.6.4")
all <- c("mean", "se", "total", "total se")
company <- list(
  all = c("6523.488510", "720.557075", "5217486", "1073829"),
  Energy = c("7868.302932", "1941.699163", "1449341", "785962"),
  Finance = c("7890.190264", "1057.185336", "1855773", "704506"),
  HiTech = c("5031.959781", "732.436967", "321542", "183302"),
  Manufacturing = c("7403.004250", "1454.921083", "888361", "492577"),
  Medical = c("5046.570609", "1218.444638", "140799", "131942"),
  Other = c("1850.250000", "338.128984", "58838", "31375"),
  Retail = c("2939.845750", "393.692369", "235188", "94605"),
  Transportation = c("4712.047359", "888.954411", "267644", "163516")
)
for (one in names(company)) {
  sas("companies", paste(one, all), company[[one]],
      if (one == "all") "Output 118.2.1" else "Output 118.2.2")
}
sas("satisfaction", c("pearson", "correction"), c("18.7829", "2.0766"), "Figure 115.9", "surveyfreq")

out <- do.call(rbind, rows)
stopifnot(!anyDuplicated(out[c("test", "element")]))
write.csv(out, "validation/expected/survey.csv", row.names = FALSE, quote = c(1, 2, 3, 5, 6))
