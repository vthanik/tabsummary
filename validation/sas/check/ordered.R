# A proportional odds model in steps, so that the errors can come from the expected
# information (PROC LOGISTIC) and so that it can be stopped early (early_stop.R).
# counts: one row per group and one column per answer; X: one row per group.
ordered_steps <- function(counts, X, steps, observed = FALSE) {
  k <- ncol(counts) - 1; n <- rowSums(counts); counts <- as.vector(counts); full <- counts > 0
  shares <- function(p, all = FALSE) as.vector(t(sapply(seq_len(nrow(X)), function(i) {
    e <- if (all) p[1:k] + drop(matrix(p[-(1:k)], k) %*% X[i, ]) else p[1:k] + sum(X[i, ] * p[-(1:k)])
    diff(c(0, plogis(e), 1))
  })))
  like <- function(p, all = FALSE) sum(counts[full] * log(shares(p, all)[full]))
  slope <- function(p, all) numDeriv::jacobian(shares, p, all = all, method.args = list(d = 1e-3))
  score <- function(p, all = FALSE) drop(t(slope(p, all)[full, ]) %*% (counts / shares(p, all))[full])
  second <- function(p, all = FALSE) { h <- -numDeriv::jacobian(score, p, all = all, method.args = list(d = 1e-3)); (h + t(h)) / 2 }
  expected <- function(p) { J <- slope(p, FALSE); t(J) %*% (J * rep(n, k + 1) / shares(p)) }
  info <- if (observed) second else expected
  p <- c(qlogis(cumsum(colSums(matrix(counts, nrow(X))))[1:k] / sum(counts)), rep(0, ncol(X)))
  for (s in seq_len(steps)) p <- p + solve(info(p), score(p))
  # The score test of the assumption takes the observed information, as SAS does.
  wide <- c(p[1:k], rep(p[-(1:k)], each = k)); g <- score(wide, TRUE); e <- eigen(second(wide, TRUE), symmetric = TRUE)
  use <- e$values > 1e-6 * max(e$values); z <- drop(t(e$vectors[, use]) %*% g)
  list(b = p, V = solve(info(p)), like = like(p), score = sum(z^2 / e$values[use]), df = ncol(X) * (k - 1))
}
