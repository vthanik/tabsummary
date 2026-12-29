# Three numbers for which SAS gives another answer than we do, calculated again in
# base R from their definition. Run it in this folder: Rscript check.R
# It writes r_results.csv.
out <- data.frame()
add <- function(example, element, value) {
  out[nrow(out) + 1, 1:5] <<- list(
    example, element, format(value, digits = 15),
    paste("base R", getRversion()), "1e-06"
  )
}
input <- function(example) {
  read.csv(file.path("examples", example, "data.csv"))
}

# The exact lower limit of a difference of two shares. The score statistic orders all
# tables. The chance of a table at least as far away, at the worst share, is 0.025 at
# the limit.
d <- input("run_shares")
x <- d$count[d$event == 1]
n <- tapply(d$count, d$arm, sum)
score <- function(a, b, delta) {
  # The shares under the difference delta that fit best, as Miettinen and Nurminen.
  l3 <- n[2] + n[1]
  l2 <- (n[1] + 2 * n[2]) * -delta - l3 - (b + a)
  l1 <- (n[2] * -delta - l3 - 2 * b) * -delta + a + b
  l0 <- b * -delta * (1 + delta)
  # The equation is for p2 + d with d = -delta seen from arm 1.
  f <- function(p) {
    value <- function(count, size, share) {
      ifelse(count > 0, count * log(share), 0) +
        ifelse(size > count, (size - count) * log(1 - share), 0)
    }
    value(a, n[1], p + delta) + value(b, n[2], p)
  }
  low <- max(0, -delta)
  high <- min(1, 1 - delta)
  p <- optimize(f, c(low, high), maximum = TRUE, tol = 1e-12)$maximum
  s <- sqrt((p + delta) * (1 - p - delta) / n[1] + p * (1 - p) / n[2])
  (a / n[1] - b / n[2] - delta) / s
}
cells <- expand.grid(a = 0:n[1], b = 0:n[2])
chance <- function(delta) {
  z <- mapply(score, cells$a, cells$b, MoreArgs = list(delta = delta))
  far <- z >= score(x[1], x[2], delta) - 1e-7
  at <- function(p) {
    sum((dbinom(cells$a, n[1], p + delta) * dbinom(cells$b, n[2], p))[far])
  }
  grid <- seq(max(0, -delta), min(1, 1 - delta), length.out = 401)
  all <- vapply(grid, at, 0)
  k <- which.max(all)
  around <- c(grid[max(1, k - 1)], grid[min(length(grid), k + 1)])
  max(all, optimize(at, around, maximum = TRUE, tol = 1e-12)$objective)
}
limit <- uniroot(function(delta) chance(delta) - 0.025, c(0.0375, 0.039),
  tol = 1e-10
)
add("run_shares", "difference exact low", limit$root)

# Gail and Simon: the chance of a statistic of at least q. With q = 0 that is 1.
d <- input("run_strata")
effect <- sapply(split(d, d$stratum), function(s) {
  k <- function(arm, event) s$count[s$arm == arm & s$event == event]
  k(1, 1) / (k(1, 1) + k(1, 0)) - k(2, 1) / (k(2, 1) + k(2, 0))
})
stopifnot(all(effect > 0)) # No stratum goes the other way, so q is 0.
at_least <- function(q, strata) {
  h <- 0:strata
  sum(dbinom(h, strata, 0.5) * ifelse(h == 0, q <= 0, pchisq(q, h, lower.tail = FALSE)))
}
add("run_strata", "gail-simon p", at_least(0, length(effect) - 1))

# Rao and Scott for a 2 by 2 table: the Pearson statistic through the design effect of
# the log odds ratio, with the shares that were seen.
d <- input("run_survey")
w <- d$weight / sum(d$weight)
cell <- interaction(d$half, d$high)
share <- tapply(w, cell, sum)
seen <- matrix(share, 2)
null <- outer(rowSums(seen), colSums(seen))
pearson <- nrow(d) * sum((seen - null)^2 / null)
sign <- c(1, -1, -1, 1)
effect_of <- function(p) {
  z <- (sign / p)[as.integer(cell)] - sum(sign / p * share)
  parts <- split(data.frame(u = w * z, total = d$total), d$grade)
  v <- sum(sapply(parts, function(s) {
    m <- nrow(s)
    (1 - m / s$total[1]) * m * var(s$u)
  }))
  v / (sum(1 / p) / nrow(d))
}
df <- nrow(d) - length(unique(d$grade))
f <- pearson / effect_of(share)
add("run_survey", "second order", f)
add("run_survey", "second order p", pf(f, 1, df, lower.tail = FALSE))
# SAS takes the shares under the null hypothesis, and sets the design effect against
# a simple sample with (1 - sampled share) / (n - 1) for 1 / n. That is its number:
m <- nrow(d)
sampled <- m / sum(tapply(d$total, d$grade, max))
sas <- pearson / effect_of(as.vector(null)) * (1 - sampled) * m / (m - 1)
kept <- read.csv("sas_run.csv")
kept <- kept$value[kept$example == "run_survey" & kept$element == "second order"]
stopifnot(abs(sas - kept) < 1e-9)
names(out) <- c("example", "element", "value", "from", "tolerance")
old <- read.csv("r_results.csv", colClasses = "character")
out <- rbind(out, old[!old$example %in% out$example, ])
write.csv(out, "r_results.csv", row.names = FALSE)
print(out)
