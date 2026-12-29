# PROC GLM again in R.
options(contrasts = c("contr.sum", "contr.poly"))
type3 <- function(m, names) {
  a <- car::Anova(m, type = 3); a <- a[!rownames(a) %in% c("(Intercept)", "Residuals"), ]
  put(setNames(c(a$`F value`, a$`Pr(>F)`), c(paste("type III F", names), paste("type III p", names))), "car")
}
model <- function(m, p = TRUE) {
  s <- summary(m); f <- s$fstatistic
  put(c("model F" = f[[1]], if (p) c("model p" = pf(f[[1]], f[[2]], f[[3]], lower.tail = FALSE)), "residual sd" = s$sigma, "R-square" = s$r.squared))
}
coefs <- function(m, names, what = c("", " se", " t", " p")) {
  s <- summary(m)$coefficients
  for (i in seq_along(names)) put(setNames(s[i, match(what, c("", " se", " t", " p"))], paste0(names[i], what)))
}
d <- data_of("glm_unbalanced"); m <- lm(y ~ a * b, d); model(m); type3(m, c("a", "b", "a*b"))
a <- anova(m); put(setNames(c(a$`Sum Sq`[1:2], a$`F value`[1:2], a$`Pr(>F)`[1:2]), c("type I SS a", "type I SS b", "type I F a", "type I F b", "type I p a", "type I p b")))
d <- data_of("glm_iron"); m <- lm(loss ~ fe + I(fe^2), d); model(m, FALSE); coefs(m, "intercept", c("", " se", " t")); s <- summary(m)$coefficients
for (i in 2:3) put(setNames(s[i, ], paste0(c("", "fe", "fe2")[i], c("", " se", " t", " p"))))
d <- data_of("glm_mileage"); m <- lm(mpg ~ mph + I(mph^2), d); model(m); coefs(m, "intercept", c("", " se", " p")); s <- summary(m)$coefficients
for (i in 2:3) put(setNames(s[i, ], paste0(c("", "mph", "mph2")[i], c("", " se", " t", " p"))))
d <- data_of("glm_two_way"); d$drug <- factor(d$drug); d$disease <- factor(d$disease); m <- lm(y ~ drug * disease, d)
model(m); type3(m, c("drug", "disease", "drug*disease")); put(c("used" = nobs(m)))
e <- suppressMessages(emmeans::emmeans(m, "drug")); s <- as.data.frame(e)
put(setNames(s$emmean, paste("drug", 1:4, "mean")), "emmeans")
p <- as.data.frame(pairs(e, adjust = "tukey"))
put(setNames(p$p.value, paste(gsub("drug", "", gsub("drug([0-9]) - drug([0-9])", "drug \\1 and \\2", p$contrast)) |> sub(pattern = "^ ", replacement = "drug "), "p Tukey")), "emmeans", 1e-4)
d <- data_of("glm_ancova"); d$drug <- factor(d$drug); m <- lm(after ~ drug + before, d); model(m, FALSE); type3(m, c("drug", "before"))
r <- lm(after ~ relevel(drug, "F") + before, d, contrasts = list(`relevel(drug, "F")` = "contr.treatment")); s <- summary(r)$coefficients
put(setNames(c(s[1, 1:2], s[2, ], s[3, ], s[4, 1:3]), c("intercept", "intercept se", paste0("A - F", c("", " se", " t", " p")), paste0("D - F", c("", " se", " t", " p")), paste0("before", c("", " se", " t")))))
e <- emmeans::emmeans(m, "drug"); s <- as.data.frame(e)
put(setNames(c(s$emmean, s$SE), c(paste(s$drug, "mean"), paste(s$drug, "mean se"))), "emmeans")
p <- as.data.frame(pairs(e, adjust = "none")); put(c("A - D p" = p$p.value[p$contrast == "A - D"]), "emmeans")
d <- data_of("glm_smell"); d$g <- factor(d$age_group); a <- anova(lm(smell ~ g, d)); w <- oneway.test(smell ~ g, d)
l <- anova(lm((smell - ave(smell, g))^2 ~ g, d))
put(c("F" = a$F[1], "p" = a$`Pr(>F)`[1], "Levene F" = l$F[1], "Levene p" = l$`Pr(>F)`[1], "Welch F" = w$statistic[[1]], "Welch df2" = w$parameter[[2]], "Welch p" = w$p.value))
