# The tables of the CDISC pilot study in R: stats and coin. The model of repeated visits
# is in mixed.R.
options(contrasts = c("contr.treatment", "contr.poly"))
arms <- c("placebo", "low", "high")
by_arm <- function(d, total = TRUE) {
  c(split(d, factor(d$arm, arms)), if (total) list(total = d))
}
summary_of <- function(x) {
  c(n = length(x), mean = mean(x), sd = sd(x), median = median(x), min = min(x), max = max(x))
}
blocks <- function(d, name, columns) {
  for (b in names(columns)) for (a in arms) {
    put(summary_of(d[[columns[[b]]]][d$arm == a]), prefix = paste0(name, " ", b, ": ", a, " "))
  }
}
# An analysis of covariance with the sites as groups, and the dose as a number.
covariance_analysis <- function(d, y, name, base = TRUE) {
  d$y <- d[[y]]
  d$site <- factor(d$SITEGR1)
  more <- if (base) "+ site + BASE" else "+ site"
  for (first in c("placebo", "low")) {
    d$group <- relevel(factor(d$arm), first)
    m <- lm(as.formula(paste("y ~ group", more)), d)
    s <- summary(m)$coefficients
    for (a in setdiff(arms, c("placebo", first))) {
      if (first == "low" && a != "high") next
      row <- paste0("group", a)
      pair <- paste0(name, ": ", a, " - ", first)
      put(setNames(
        c(s[row, 1], s[row, 2], s[row, 4], confint(m)[row, ]),
        c(pair, paste(pair, c("se", "p", "low", "high")))
      ))
    }
  }
  m <- summary(lm(as.formula(paste("y ~ dose", more)), d))$coefficients
  put(setNames(m["dose", 4], paste0(name, ": dose p")))
}

d <- data_of("pilot_disposition")
for (k in list(
  list("Efficacy", d$EFFFL == "Y"), list("Complete Week 24", d$COMP24FL == "Y"),
  list("Adverse Event", d$DCREASCD == "Adverse Event"),
  list("Lack of Efficacy", d$DCREASCD == "Lack of Efficacy")
)) {
  for (a in c(arms, "total")) {
    put(setNames(100 * mean(k[[2]][a == "total" | d$arm == a]), paste0(k[[1]], ": ", a, " percent")))
  }
  if (k[[1]] != "Efficacy") {
    put(setNames(fisher.test(table(k[[2]], d$arm))$p.value, paste0(sub("Complete ", "Completed ", k[[1]]), ": p")))
  }
}

d <- data_of("pilot_demographics")
measured <- c(
  "Age (y)" = "AGE", "MMSE" = "MMSETOT", "Duration of disease" = "DURDIS", "Years of education" = "EDUCLVL",
  "Baseline weight(kg)" = "WEIGHTBL", "Baseline height(cm)" = "HEIGHTBL", "Baseline BMI" = "BMIBL"
)
for (k in names(measured)) {
  x <- d[!is.na(d[[measured[[k]]]]), ]
  for (a in c(arms, "total")) put(summary_of(by_arm(x)[[a]][[measured[[k]]]]), prefix = paste0(k, ": ", a, " "))
  put(setNames(oneway.test(x[[measured[[k]]]] ~ x$arm, var.equal = TRUE)$p.value, paste0(k, ": p")))
}
grouped <- list(
  list("Age (y)", "AGEGR1", c("<65" = "<65 yrs", "65-80" = "65-80 yrs", ">80" = ">80 yrs")),
  list("Sex", "SEX", c("M" = "Male", "F" = "Female")),
  list("Race (Origin)", "race", c("Caucasian" = "Caucasian", "African" = "African Descent", "Hispanic" = "Hispanic", "Other" = "Other")),
  list("Duration of disease", "DURDSGR1", c("<12" = "<12 months", ">=12" = ">=12 months")),
  list("Baseline BMI", "BMIBLGR1", c("<25" = "<25", "25-<30" = "25-<30", ">=30" = ">=30"))
)
for (k in grouped) {
  x <- d[nzchar(d[[k[[2]]]]) & !is.na(d[[k[[2]]]]), ]
  p <- suppressWarnings(chisq.test(table(x[[k[[2]]]], x$arm), correct = FALSE))$p.value
  put(setNames(p, if (k[[2]] %in% c("SEX", "race")) paste0(k[[1]], ": p") else paste0(k[[1]], " ", k[[3]][[1]], ": p")))
  for (a in c(arms, "total")) for (v in names(k[[3]])) {
    if (v == "Other" && a != "high") next
    put(setNames(100 * mean(by_arm(x)[[a]][[k[[2]]]] == v), paste0(k[[1]], " ", k[[3]][[v]], ": ", a, " percent")))
  }
}

d <- data_of("pilot_adas")
last <- d[d$AVISITN == 24, ]
parts <- list(
  "week 8" = d[d$AVISITN == 8, ], "week 16" = d[d$AVISITN == 16, ], "week 24" = last,
  "completers" = last[last$COMP24FL == "Y" & last$carried == 0, ],
  "men" = last[last$SEX == "M", ], "women" = last[last$SEX == "F", ]
)
for (k in names(parts)) {
  blocks(parts[[k]], k, list(baseline = "BASE", value = "AVAL", change = "CHG"))
  covariance_analysis(parts[[k]], "CHG", k)
}

d <- data_of("pilot_cibic")
for (w in c(8, 16, 24)) {
  blocks(d[d$AVISITN == w, ], paste("week", w), list(value = "AVAL"))
  covariance_analysis(d[d$AVISITN == w, ], "AVAL", paste("week", w), base = FALSE)
}

d <- data_of("pilot_npix")
first <- d[d$AVISITN == 0, ]
first$BASE <- first$AVAL
after <- aggregate(AVAL ~ USUBJID + arm + dose + SITEGR1, d[d$AVISITN > 0, ], mean)
after <- merge(after, first[c("USUBJID", "BASE")])
blocks(first, "npi-x", list(baseline = "BASE"))
blocks(after, "npi-x", list(value = "AVAL"))
covariance_analysis(after, "AVAL", "npi-x")

d <- data_of("pilot_cibic_cmh")
words <- c("Moderate improvement", "Minimal improvement", "No Change", "Minimal worsening", "Moderate worsening")
for (w in c(8, 16, 24)) {
  x <- d[d$AVISITN == w, ]
  for (a in arms) {
    share <- 100 * prop.table(table(factor(x$AVAL[x$arm == a], 2:6)))
    put(setNames(as.numeric(share), paste0("week ", w, " ", words, ": ", a, " percent"))[share > 0])
  }
  x$arm <- factor(x$arm, arms)
  x$AVAL <- ordered(x$AVAL)
  p <- coin::pvalue(coin::cmh_test(AVAL ~ arm | factor(SITEGR1), x, scores = list(AVAL = as.numeric(levels(x$AVAL)))))
  put(setNames(as.numeric(p), paste0("week ", w, ": p")), "coin")
}

d <- data_of("pilot_adverse_events")
size <- c(placebo = 86, low = 84, high = 84)
for (start in c("", "serious ")) {
  x <- if (start == "") d else d[d$AESER == "Y", ]
  parts <- c(
    list("class ANY BODY SYSTEM" = x),
    setNames(split(x, x$AEBODSYS), paste("class", names(split(x, x$AEBODSYS)) |> substr(1, 40))),
    setNames(split(x, x$AEDECOD), paste("term", names(split(x, x$AEDECOD)) |> substr(1, 38)))
  )
  for (name in names(parts)) {
    k <- vapply(arms, function(a) length(unique(parts[[name]]$USUBJID[parts[[name]]$arm == a])), 1L)
    put(setNames(100 * k / size, paste0(start, name, ": ", arms, " percent"))[k > 0])
    for (a in c("low", "high")) if (k[[a]] + k[["placebo"]] > 0) {
      pair <- c(a, "placebo")
      p <- fisher.test(rbind(k[pair], size[pair] - k[pair]))$p.value
      put(setNames(p, paste0(start, name, ": ", a, " p")))
    }
  }
}

d <- data_of("pilot_lab_ranges")
for (k in unique(d$test)) {
  x <- d[d$test == k, c("low", "normal", "high")]
  put(setNames(fisher.test(x[, colSums(x) > 0], workspace = 2e7)$p.value, paste0(k, ": p")))
}
