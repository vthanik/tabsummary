# Why some digits of PROC MIXED in table 14-3.11 differ from all others: the report shows
# that SAS stops after the second step. Here R makes the same two steps, with the
# functions of validation/sas/check/proofs.R. Writes ../proofs.csv.
early <- list()
now <- "pilot_adas_mmrm"
for (line in parse(file.path(dirname(dirname(here)), "sas", "check", "proofs.R"))) {
  is_function <- is.call(line) && identical(line[[1]], as.name("<-")) &&
    is.call(line[[3]]) && identical(line[[3]][[1]], as.name("function"))
  if (is_function && as.character(line[[2]]) %in% c("proof", "keep", "newton", "covariances", "kenward_roger")) eval(line)
}
d <- data_of(now)
d$arm <- factor(d$arm, c("placebo", "low", "high"))
d$visit <- factor(d$AVISITN)
d$site <- factor(d$SITEGR1)
f <- ~ arm * visit + site + BASE * visit
base <- d$BASE
d$BASE <- d$BASE - mean(base)
k <- list(arm = contr.treatment(3), visit = contr.treatment(3), site = contr.treatment(nlevels(d$site)))
X <- model.matrix(f, d, contrasts.arg = k)
colnames(X) <- NULL
m <- newton(d$CHG, X, d$USUBJID, d$visit, 2, TRUE)
covariances(m, 2)
keep(c("-2 log likelihood" = m$like), 2)
C <- kenward_roger(m, X)
p <- expand.grid(arm = levels(d$arm), visit = levels(d$visit), site = levels(d$site), BASE = 0)
L <- model.matrix(f, p, contrasts.arg = k)
means <- lapply(levels(d$arm), function(a) colMeans(L[p$arm == a, ]))
names(means) <- levels(d$arm)
U <- lapply(m$D, function(D) m$C %*% t(X) %*% m$Vi %*% D %*% m$Vi %*% X %*% m$C)
# One row of a model: the degrees of freedom of Kenward and Roger are these for one row.
degrees <- function(l) {
  g <- sapply(U, function(u) sum(l * (u %*% l)))
  2 * sum(l * (m$C %*% l))^2 / sum(g * (2 * solve(m$H, g)))
}
say <- function(l, name) {
  e <- sum(l * m$b)
  s <- sqrt(sum(l * (C %*% l)))
  h <- qt(.975, degrees(l)) * s
  keep(setNames(
    c(e, s, e / s, 2 * pt(-abs(e / s), degrees(l)), e - h, e + h),
    paste0(name, c("", " se", " t", " p", " low", " high"))
  ), 2)
}
for (a in names(means)) say(means[[a]], paste(a, "mean"))
for (a in list(1:2, c(1, 3), 2:3)) {
  say(means[[a[1]]] - means[[a[2]]], paste(names(means)[a], collapse = " - "))
}
write.csv(do.call(rbind, early), file.path(root, "proofs.csv"), row.names = FALSE)
