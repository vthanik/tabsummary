# The numbers of the figures, calculated once more by R from the public data
# plot_*.csv. Only functions of base R and formulas written out.
#
#   Rscript validation/derive/plots.R

here <- sub("^--file=", "", grep("^--file=", commandArgs(), value = TRUE))
root <- dirname(dirname(normalizePath(here)))
read <- function(name) read.csv(file.path(root, "data", name))
out <- list()
add <- function(figure, group, at, stat, value) {
  out[[length(out) + 1]] <<- data.frame(
    figure = figure, group = group, at = as.character(at), stat = stat,
    value = as.numeric(value)
  )
}
t_ci <- function(x) {
  if (length(x) < 2) c(NA, NA) else as.numeric(t.test(x)$conf.int)
}

# ---- means and boxes over visits
labs <- read("plot_labs.csv")
alt <- labs[grepl("^Alanine", labs$test), ]
for (g in unique(alt$group)) {
  for (w in sort(unique(alt$week))) {
    x <- alt$value[alt$group == g & alt$week == w & !is.na(alt$value)]
    ci <- t_ci(x)
    lci <- exp(t_ci(log(x)))
    q <- quantile(x, c(0.05, 0.25, 0.5, 0.75, 0.95), type = 2, names = FALSE)
    fence <- q[4] - q[2]
    inside <- x[x >= q[2] - 1.5 * fence & x <= q[4] + 1.5 * fence]
    stats <- c(
      n = length(x), mean = mean(x), low = ci[1], high = ci[2], sd = sd(x),
      se = sd(x) / sqrt(length(x)), gmean = exp(mean(log(x))), glow = lci[1],
      ghigh = lci[2], p5 = q[1], q1 = q[2], median = q[3], q3 = q[4], p95 = q[5],
      whisker_low = min(inside), whisker_high = max(inside),
      outliers = sum(x < min(inside)) + sum(x > max(inside)),
      min = min(x), max = max(x), notch = 1.58 * fence / sqrt(length(x))
    )
    for (s in names(stats)) add("visits", g, w, s, stats[[s]])
    c1 <- alt$change[alt$group == g & alt$week == w & !is.na(alt$change)]
    c0 <- alt$change[alt$group == "Placebo" & alt$week == w & !is.na(alt$change)]
    if (g != "Placebo" && length(c1) > 1) {
      d <- t.test(c1, c0)
      add("change to placebo", g, w, "difference", d$estimate[1] - d$estimate[2])
      add("change to placebo", g, w, "low", d$conf.int[1])
      add("change to placebo", g, w, "high", d$conf.int[2])
    }
  }
}

# ---- adverse events: percents, differences, ratios, p-values
people <- read("plot_people.csv")
effects <- read("plot_effects.csv")
size <- table(people$group)
z <- qnorm(0.975)
wilson <- function(x, n) as.numeric(prop.test(x, n, correct = FALSE)$conf.int)
for (term in unique(effects$term)) {
  e <- effects[effects$term == term, ]
  count <- sapply(names(size), function(g) length(unique(e$id[e$group == g])))
  for (g in names(size)) {
    x1 <- count[[g]]
    n1 <- size[[g]]
    x0 <- count[["Placebo"]]
    n0 <- size[["Placebo"]]
    add("effects", g, term, "n", x1)
    add("effects", g, term, "percent", 100 * x1 / n1)
    limits <- suppressWarnings(wilson(x1, n1))
    add("effects", g, term, "percent low", 100 * limits[1])
    add("effects", g, term, "percent high", 100 * limits[2])
    # Each subject at its worst.
    bad <- match(e$severity[e$group == g], c("MILD", "MODERATE", "SEVERE"))
    worst <- if (length(bad)) tapply(bad, e$id[e$group == g], max) else integer()
    for (k in 1:3) {
      add("effects", g, term, c("mild", "moderate", "severe")[k], sum(worst == k))
    }
    if (g == "Placebo") next
    p1 <- x1 / n1
    p0 <- x0 / n0
    a <- suppressWarnings(wilson(x1, n1))
    b <- suppressWarnings(wilson(x0, n0))
    add("effects", g, term, "difference", 100 * (p1 - p0))
    add("effects", g, term, "difference low",
        100 * (p1 - p0 - sqrt((p1 - a[1])^2 + (b[2] - p0)^2)))
    add("effects", g, term, "difference high",
        100 * (p1 - p0 + sqrt((a[2] - p1)^2 + (p0 - b[1])^2)))
    add("effects", g, term, "p", fisher.test(
      matrix(c(x1, n1 - x1, x0, n0 - x0), 2)
    )$p.value)
    if (x1 > 0 && x0 > 0) {
      se <- sqrt(1 / x1 - 1 / n1 + 1 / x0 - 1 / n0)
      add("effects", g, term, "risk ratio", p1 / p0)
      add("effects", g, term, "risk ratio low", p1 / p0 * exp(-z * se))
      add("effects", g, term, "risk ratio high", p1 / p0 * exp(z * se))
      odds <- x1 / (n1 - x1) / (x0 / (n0 - x0))
      se <- sqrt(1 / x1 + 1 / (n1 - x1) + 1 / x0 + 1 / (n0 - x0))
      add("effects", g, term, "odds ratio", odds)
      add("effects", g, term, "odds ratio low", odds * exp(-z * se))
      add("effects", g, term, "odds ratio high", odds * exp(z * se))
    }
  }
}

# ---- concentrations below the limit of 0.01, in four ways
drug <- read("plot_drug.csv")
for (g in unique(drug$group)) {
  for (h in sort(unique(drug$hour))) {
    x <- drug$value[drug$group == g & drug$hour == h]
    for (rule in c("zero", "half", "limit", "leave out")) {
      y <- switch(rule, "zero" = replace(x, is.na(x), 0),
        "half" = replace(x, is.na(x), 0.005), "limit" = replace(x, is.na(x), 0.01),
        "leave out" = x[!is.na(x)]
      )
      if (!length(y)) next
      add(paste("drug", rule), g, h, "mean", mean(y))
      add(paste("drug", rule), g, h, "sd", sd(y))
      add(paste("drug", rule), g, h, "n", length(y))
    }
  }
}

# ---- histogram of the age with both curves
age <- people$age
add("age", "", "", "mean", mean(age))
add("age", "", "", "sd", sd(age))
add("age", "", "", "bandwidth", bw.nrd0(age))
for (at in c(55, 65, 75, 85)) {
  add("age", "", at, "normal", dnorm(at, mean(age), sd(age)))
  # The sum of the kernels itself, because density() rounds to a grid.
  add("age", "", at, "kernel", mean(dnorm(at, age, bw.nrd0(age))))
}

all <- do.call(rbind, out)
all$value <- signif(all$value, 12)
write.csv(all, file.path(root, "expected", "plots.csv"), row.names = FALSE, na = "")
cat(nrow(all), "numbers\n")
