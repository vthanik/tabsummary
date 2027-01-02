# Findings

Where this package and a source disagree, or a source is wrong. By module.

## survival

- **Wald test of PROC PHREG, last digit.** SAS stops the fit early (`GCONV=1E-8`), so the Wald chi-square that it prints belongs to the step before the last. For the data set `Rats` of the PHREG manual SAS prints 2.9254 and the fully converged value is 2.9253. R gives 2.925383 after 2 steps and 2.925325 at the end, so the cause is known. The birthweight example has the same: 15.5577 against 15.5578. The tests allow 1.5e-4 for these two numbers. Coefficients, standard errors, score and likelihood ratio agree in every printed digit.
- **Upper limit of a quartile when the curve ends at 0.** SAS prints 323 for the upper limit of the 75% quartile of the placebo rats (LIFETEST manual, Figure 74.4). R gives `NA`, because its limit of the curve is missing where the curve is 0. We follow SAS.
- **Rank form of the test of proportional hazards.** The trial version was 0.44 away from R. The cause: R `cox.zph(transform = "rank")` ranks all times, those of censored subjects too. The trial ranked only the event times. With all times we equal R, with and without strata.
- **Variance of the win ratio.** R package `WINS` 1.x gives a wider interval (1.26 to 2.50) than `BuyseTest` with the first-order projection (1.271 to 2.487) for the same data, because it takes another variance (its help page names several papers by Dong and others; we did not trace which formula it uses). We use the U statistic variance of Bebu and Lachin (2016) and equal `BuyseTest` to 1e-8. Wins, losses and the estimates are the same in all three.

- **Robust error with late entry in R.** For 12 rows with a nearly perfect split,
  `survival::coxph(cluster =)` 3.8 gives a robust standard error of 97.16. The formula of
  Lin and Wei, written out row by row, gives 2.028, which is ours. In 346 other random data
  sets both agree to 1e-6.
- **The log likelihood of a perfect split.** `coxph` stops at -0.206 or even above 0 in some
  small data sets where the likelihood goes to 1. Ours goes on to 0. Without an event in a
  group the likelihood ratio test can differ from R for that reason.
- **Median when the curve stands at 0.5 until the end.** R gives the time where it reaches
  0.5. SAS takes the first time below 0.5 and prints a missing value. We follow SAS.

- **Two tests are called Peto.** For the heart attack study WHAS500, SAS `TEST=PETO` prints 9.8238 and
  so do we with `method="peto"`. R `survdiff(rho = 1)` gives 9.9000. That is `TEST=FH(1,0)` of SAS, and
  ours with `method="fleming-harrington", rho=1, gamma=0`.
- **Two slips on the CAMIS pages on weighted log-rank tests.** The table of the comparison has 8.32428 for
  Fleming-Harrington (0.5, 2). The SAS output on the SAS page has 8.2428, which is also ours. For
  Fleming-Harrington (0, 1) the table gives the z of `coin` as 2.972, which is its z for (1, 1).

## competing

- **Fine-Gray coefficients of the SAS manual end one step early.** SAS/STAT 15.1,
  PHREG Output 89.15.3 prints -0.80340 and 0.50849. Newton's method gives -0.803395 and
  0.508494 at its third step, and -0.803372 and 0.508515 at the end. R `cmprsk::crr`
  ends at the same place as we do. The standard errors agree in all digits. The
  tolerance for these two coefficients is 0.00003.
- **Standard error of the cumulative incidence with ties between kinds of events. This was
  a mistake of ours, corrected on 29 December 2026.** The event of interest and another
  event can fall on the same time. The formula in the SAS manual (`ERROR=AALEN`) takes
  them as shares of one risk set, and we followed it. A run of SAS 9.4 M9 shows that the
  program does something else: it takes them as independent, as `cmprsk::cuminc`. Now all
  three agree to 1e-9. For the transplants in days our error was off by up to 0.00003.
  With the times in quarters, where many events share a time, by up to 0.0017. The
  printed digits of the manual were too few to show it. `error="delta"` was right.

- **Ties in Gray's test.** The SAS manual gives the variance without a factor for tied
  events. Its printed results have one: 11.9229 (Output 74.4.5) comes out with the factor
  of Gray's own program in `cmprsk`, and 11.9187 without it. We take the factor. Where
  nearly everybody has the event on the first day it can make the variance negative. Then
  `cmprsk` still prints a number, and we give `nan` with a note.
- **Gray's test with rho above 0.** At the end the pooled incidence can pass 1.
  `cmprsk::cuminc` then takes a negative weight, we take 0. SAS has no `rho`.
- **Subjects censored at time 0 in the Fine-Gray model.** `cmprsk::crr` changes its answer
  when 1 is added to every time. Ours does not, and equals `crr` on the times plus 1.
- **Standard error when the incidence reaches 1.** `cmprsk::cuminc` gives a variance above
  0 at the last event. The formula of SAS gives 0 there, and we follow it.

## numbers

- **p-value table of Cramer-von Mises.** The book of D'Agostino and Stephens (1986) has 0.179 as the 1% point. SAS prints a p-value of 0.0200 for a data set where that gives 0.0202. With 0.178, the value of Stephens (1974), it comes out. We use 0.178.
- **Interval of the median, which two values.** The SAS manual says only "symmetric or nearly symmetric". The rule here (the shortest distance between two ranks with enough coverage, the higher place when two are equally good) is taken from printed SAS output with 75, 100, 500 and 2568 values. It is not confirmed by a document, so another number of values could still show a difference.
- **Trimmed mean.** SAS rounds the number of values to cut up, R rounds it down. We follow SAS.
- **Geometric standard error.** Two different numbers have this name. We give the geometric mean times the SE of the logs, as PROC SURVEYMEANS. The other one is a factor, `exp(SE of the logs)`.
- **Interval of the Pearson correlation.** PROC CORR moves the estimate for bias before it makes the interval, R does not. We follow SAS; `bias_adjusted=False` gives the R interval.
- **Glass' delta.** `effectsize::glass_delta` corrects for small groups unless `adjust = FALSE` is written. Ours is the plain one.
- **Standardized difference.** The R package `smd` divides a variance by n, `tableone` by n - 1. We use n - 1 (Austin 2009) and equal `tableone`.
- **Folded F test with groups of different size.** SAS doubles the upper tail of F' = larger divided by smaller variance (TTEST manual, "Folded F Statistic"). R `var.test` doubles the smaller tail. The two differ only when the upper tail is above one half: we then give 1, R for example 0.974. We follow SAS. The limit at 1 is ours, because the manual does not say what SAS prints there. Our own SAS run has 13 against 12 values with F' = 9.06 and p = 0.000913, and equals us.
- **Interval of Kendall's tau-b.** `DescTools::KendallTauB` gives a slightly wider interval for some tables (standard error 0.22721 against 0.22694 for the table 5, 6, 2, 5). Ours is the formula of PROC FREQ and equals the delta method, worked out numerically, to 1e-11 for 61 tables. `DescTools` also cuts the limits at -1 and 1, SAS does not.
- **Equal changes.** If all changes of a paired t test are the same but for rounding (3.3 - 3.0 and 0.6 - 0.3), there is no p-value. The same holds for equal distances in the tests of Levene and Brown and Forsythe. SAS does test the plain numbers. For 25 pairs with a change of 0.3 it prints t = 4513641110577648 and p < .0001 (SAS run of 29 December 2026).

## ranks

- **Ansari-Bradley and Mood with equal values.** `stats::ansari.test` gives equal values the score of their mean rank. SAS gives them the mean of their scores. We follow SAS and equal `coin` with `ties.method = "average-scores"`.
- **Signed rank test.** `wilcox.test` of R changes to the normal approximation as soon as two values are equal. SAS stays exact up to 20 changes and then takes the t approximation. We follow SAS; `method="normal"` gives the R number.
- **Direction of the Hodges-Lehmann shift.** SAS takes the larger group as the reference. Here it is always the second group, so the sign can differ from a SAS listing.
- **Signed rank test, more than 20 changes and all the same.** The t approximation of SAS divides by 0. We give the exact p-value, 2 divided by 2 to the power of the number of changes, and a note. SAS prints p = 0 for 25 changes of 1 (SAS run of 29 December 2026), which no exact test can give. Its sign test on the same data, 5.96e-8, is right and equals ours.
- **Two samples without overlap.** `stats::ks.test` of R 4.5.3 gives p = 0 when D = 1. The exact p-value for 2 against 5 values is 2/21 = 0.0952, and that is ours.
- **Exact Hodges-Lehmann interval of very small groups.** `wilcox.test` gives the widest interval that there is, with a warning, also if it covers less than was asked for. We give no interval and a note.

## multiple

- **Critical value of Dunnett in the SAS manual.** The PROBMC page prints limits that belong to the critical value 2.513527 (12 degrees of freedom, groups of 4 and 5 against 6). Ours is 2.513483. The bivariate t function of Genz (`mvtnorm`, `TVPACK`) gives a coverage of 0.950000000000 for ours and 0.950004 for the printed one. The same page states a precision of "O(10^-5)" for such values, so the difference is in SAS. The tests allow 5e-5 here. The probability that the page prints, 0.164023105316, agrees in all 12 digits.
- **ptukey and qtukey of R.** `ptukey` was up to 6e-6 away from two numerical integrals, and `qtukey` stops at 1e-4. For 20 groups with 3 degrees of freedom the 5% critical value differs by 0.0005. Our numbers equal the integrals, and `scipy.stats.studentized_range`, to at least 7 digits. Printed tables do not change.
- **Dunnett p-values of `multcomp`.** They come from random points and change a little from run to run. Ours are always the same.
- **Dunnett for adjusted means.** Their correlations are in general not products of two loadings. PROC GLM and PROC MIXED then take the nearest correlations that are (Hsu 1992, printed as "Dunnett-Hsu"). We integrate over the correlations of the model. R `mvtnorm` with the algorithm of Miwa, averaged over the standard deviation, gives the same p-values to 1e-6 for 2, 3 and 5 comparisons, and its simulation to 2e-5 for 10. We have no SAS output of this case, so the size of the difference to SAS is not known.
- **Tukey for adjusted means.** PROC GLM has it, `lsmeans drug / pdiff=all adjust=tukey`. This package has Tukey for plain groups only, `ts.stat.tukey`. The nine numbers of SAS in `run_models` are not compared.

## rates

- **Limits of a rate without events.** SAS PROC STDRATE prints 0 to 0 with `CL=NORMAL`
  (Figure 113.2, first two age groups). We give no interval there and say to use the
  exact method: nobody can be sure of a rate of 0.
- **Exact p-value for rates.** R `poisson.test` adds all results that are not more likely,
  so its p-value can disagree with its own interval. `method="exact"` is twice the smaller
  tail and always agrees with the interval. `method="exact by likelihood"` gives the
  number of R.
- **Rate difference.** The default is the score interval of Miettinen and Nurminen, the
  same as R `ratesci`. SAS PROC STDRATE has only the normal approximation:
  `method="normal"`.
- **Common ratio of rates over strata.** The manual prints no Mantel-Haenszel example for
  rates (only for risks). Our own SAS run of PROC STDRATE with four strata, one of them
  without an event, equals us in ratio, limits, z and p-value.

## shares

- **Exact limits of a difference, ties lost to rounding.** `exact2x2::uncondExact2x2(method = "simple")` compares differences of shares as they come out of the computer, where 9/10 - 3/10 is not 0.6. So it leaves tables with the same difference out of the tail. For 9 of 10 against 3 of 10 it gives a lower limit of 0.1495; the right one is 0.1268. A calculation in base R over a dense grid gives our number.
- **Conditional odds ratio of `fisher.test`.** R stops its search early: 17.2759 where the solution is 17.2690. Its limits stop early too. We solve to the end, and check with our own `uniroot` on the same distribution.
- **Exact odds ratio with an empty cell.** Then only one limit exists. SAS gives it all of alpha, R gives it half. We follow SAS.
- **Miettinen-Nurminen limits in `statsmodels`.** For 56 of 70 against 48 of 80 the upper limit is 0.3382, as in SAS and R. `statsmodels` gives another number.

## strata

- **"Stratified Miettinen-Nurminen" is two methods.** The paper of 1985 has its own weights, which depend on the tested difference. Most analysis plans and the R package `tern` take the CMH weights. For the example of CAMIS (difference 0.0802) the limits are -0.034667 to 0.179864 with the weights of the paper, which is what the SAS macro SCORECI prints, and -0.03463 to 0.17997 with the CMH weights. Both are here, under two names. PROC FREQ has neither: its `CL=SCORE` is the summary score, -0.0396 to 0.1761.
- **Stratified Wilson limits of `tern` and `cardx`.** They find the weights of Yan and Su by repetition, but stop when the weights move less than 0.001, and use the quantile of the step before. For 9/10, 1/14, 6/44 and 30/61 they give 0.24701 to 0.37657. At the end of the repetition it is 0.24688 to 0.37674. With weights given by the user the two agree to 1e-9. Their estimate is the plain share, ours the weighted one that belongs to the interval.
- **Exact common odds ratio of `mantelhaen.test`.** `uniroot` with its default tolerance ends at 14.6508, the solution is 14.6537. We solve to the end.
- **Minimum risk, Zelen, Mantel-Fleiss and Tarone's adjustment.** No manual prints an example. Our own SAS run (`runs/examples/run_strata`) equals us in all of them.
- **Gail and Simon, if no stratum goes the other way.** The statistic is then 0, and the chance of 0 or more is 1. PROC FREQ prints 0.5 for two strata, because its formula leaves out the chance of exactly 0. We print 1.
- **Exact score limits of a difference in PROC FREQ.** SAS searches them by steps and ends early. For 56 of 70 against 48 of 80 it prints 0.03822057 where the chance is 0.0250028. At 0.03821911 it is 0.02500000, and that is our limit.

## agreement

- **Somers' D of the rows in `DescTools` 0.99.60.** `SomersDelta(direction = "row")` subtracts the column totals along the wrong side of the table, so the limits are wrong when it is not a 2 by 2 table with equal totals. For the pain example of the SAS manual it gives 0.1593 to 0.3546, SAS prints 0.1592 to 0.3547, and so do we. For another table with 3 rows it is 0.1941 to 0.6118 against 0.1977 to 0.6082. The estimate is right.
- **Kendall's tau-b in `DescTools` 0.99.60.** Its variance multiplies by a term where the formula divides. For a 3 by 4 table the limits are 0.2182 to 0.6811, the right ones 0.2194 to 0.6800. We check all five measures against the delta method with numeric derivatives, to 1e-8.
- **Limits of ICC(2,k) in `irr` 0.85.** `irr::icc(type = "agreement", unit = "average")` multiplies by the number of raters once too often. For the data of Shrout and Fleiss it gives 0.0394 to 0.9286. Taking the limits for one rater up to the mean of four gives 0.0711 to 0.9272, as `psych` and we do. All other limits of `irr` agree.
- **Limits of agreement in `blandr`.** The standard error of a limit uses the quantile of the confidence level where it needs that of the coverage. The two are equal only at 95% and 95%.
- **Limits above 1.** PROC FREQ does not cut the intervals of kappa and of the measures of association at 1, and we do not either. `DescTools` does. The interval of the area under the ROC curve is cut at 0 and 1, as in `pROC`; the manual shows no SAS output that would tell.

## models

- **SAS stops its fits a little early.** So a few last digits differ from the end of the
  climb, where R and we agree. PROC LOGISTIC, cheese example: SAS prints 4.9645, the end
  is 4.96464 (`ordinal::clm` too). PROC LOGISTIC, neuralgia example: the Wald test of sex
  is printed as 5.3104, the end is 5.31045. PROC MIXED, CDISC pilot study, table 14-3.11:
  -2 log likelihood 3087.84303515, ours is 2.8e-7 lower, and the covariances differ by up
  to 3.1e-5 of their size. One p-value is 0.55625, printed as 0.5562. Every other printed number of these outputs is equal.
- **R `mmrm` also stops a little early.** With 9 visits and 250 subjects our -2 log
  likelihood is 2.3e-5 lower, and estimates and degrees of freedom differ by up to 2.1e-4
  of their size. The tolerance for `mmrm` is 3e-4.
- **Joint test with Satterthwaite's degrees of freedom.** They depend on how the
  hypothesis is written. We write each level minus the reference, and equal
  `mmrm::df_md` with that matrix (200.13 against 200.14). `car::Anova` writes it another
  way and gives 200.63. The F value is the same.
- **Errors of the Firth model.** We take the information of the plain likelihood, and
  so does SAS: our own run of PROC LOGISTIC with FIRTH equals us in 35 numbers. `vcov()` of `logistf` 1.26 also weighs the rows by the penalty, and its
  errors are 1 to 3% smaller. Coefficients and profile limits are equal.
- **Errors of the negative binomial model.** We allow for the unknown dispersion, as
  GENMOD does. `MASS::glm.nb` takes it as known. The reference is `numDeriv::hessian` of
  the whole likelihood.
- **Errors of the ordinal model.** We take the expected information, as PROC LOGISTIC
  does, and equal its printed errors. `ordinal::clm` takes the observed one. The score
  test of proportional odds needs the observed one: 17.2868 against 17.287 of SAS. With
  the expected information it is 20.94.
- **First steps of `stat/_cox.py` that go too far.** `_climb` sets a step to 0 if the
  linear predictor would span more than 300. Then the climb stops, and a rare level is
  said to have no finite ratio although it has one. This hit 13 of about 1500 random
  data sets with some levels of 3 to 6% of the rows. `stat/cox_model.py`
  looks again with short steps and equals R (`cox rare`). `fit_cox` itself still has it.
  Shortening the step (`step * 100 / reach`) in place of 0 brings the 13 to 0. In 3 more
  data sets with several rare levels `fit_cox` shows a ratio that has no finite value as
  a huge number. `stat/cox_model.py` gives `nan` there.

## survey

- **Printed SAS output.** The numbers that we took from the SAS/STAT 15.1 manual, PROC SURVEYMEANS (Figures 118.1 and 118.5, Outputs 118.1.3, 118.2.1, 118.2.2, 118.4.2, 118.6.1 and 118.6.4) and for the Rao-Scott test of PROC SURVEYFREQ (Figure 115.9), agree to the last digit.
- **Degrees of freedom of a difference in SAS.** Output 118.6.2 takes those of the first of the two subgroups, 19, 19 and 8. If you swap the two, the p-value changes. We count clusters minus strata over all strata where one of the two groups has rows. Estimate and standard error are the same.
- **A standard error in the SAS manual that cannot be right.** Output 118.6.5 prints 5.593545 for girls minus boys in grade 8. The two means have standard errors of 1.355626 and 1.880699, which allow about 2.3. We do not test this number.
- **Degrees of freedom of a subgroup in SAS.** The text of the manual says that strata without rows of the subgroup count by default. The printed limits (Outputs 118.6.1 and 118.6.4) leave them out, and so do we.
- **One degree of freedom less in R.** `svyttest`, `svyranktest` and `regTermTest` take one away for each further group. For the api data the t test has p = 0.02417 in R and 0.02416 here. `survey_design(df=...)` gives the number of R.
- **`svyranktest` depends on the order of the rows.** This happens if tied values have different weights. After shuffling the rows of the api data t goes from 1.83 to 1.86. We give tied values the middle of their places, so the order does not matter. Without ties, or with equal weights, both agree.
- **Rao-Scott, second order.** `method="second order"` is the default of `svychisq`, to all digits. `CHISQ(SECONDORDER)` of SAS takes the shares under the null hypothesis, and compares with a simple sample whose variance has (1 - sampled share) / (n - 1) for 1 / n. With both changes `runs/check.R` gets the number of SAS to 14 digits: 0.688155 where R and we have 0.672713. The table prints the first order test, the default of SAS.
- **Rows without a value.** SAS leaves them out of the design, R keeps them for the error (`NOMCAR` in SAS). The default is that of SAS, `missing="keep"` is that of R.
- **Medians.** SAS puts a line between two values, R takes the next value. The median of the api scores is 671.1 with SAS and 676 with R, for the schools with an award. Both are here, the table prints that of SAS.
- **Only the first stage counts.** That is how SAS does it. R adds the variance of a second stage if the design names one.
- **Quantiles of a survey.** The manual prints none. Our own SAS run equals us in the three quartiles, their errors and limits.

## From the SAS examples

`validation/run.py` compares 6111 numbers of 138 examples. 4041 of them were also run in SAS 9.4 M9 on
29 December 2026, with full digits. Two mistakes of this package came out, and both are corrected:

- **Error of the cumulative incidence with ties.** If two kinds of event happen on the same day, our
  standard error was up to 0.0017 away from PROC LIFETEST. A printed manual had no such day.
- **End of the search in an MMRM.** Where the likelihood is flat we stopped one step early, so some
  errors were off by 5 millionths (0.673490 for 0.673487). We now go on to the top.

What else it found:

- **SAS stops one or two steps early.** This explains 115 of the 127 differences with printed SAS
  numbers, and 383 of the 399 with our own run (MIXED, PHREG, LOGISTIC, GENMOD, NLIN). The same program
  with stricter limits for the end gives our number (column "SAS run, stricter" in `report.csv`).
  The largest is a p-value of PROC PHREG, 0.0021833 for 0.0021784.
- **Table 14-3.11 of the CDISC pilot study is settled.** The report of 2006 prints the errors
  0.4930180, 0.5236211 and 0.5552215. SAS 9.4 M9 with the same program and data gives another number,
  0.4929639 for the first, and 0.4929670 with stricter limits. That is ours. So the older SAS made the
  difference.
- **Point of the studentized range in PROC GLM.** For three groups of ten SAS takes 3.5063254886 as the
  95% point. Its own function PROBMC gives p = 0.05000001 at 3.506426, which is the point of R, scipy
  and us. So limits of Tukey differ in the fifth digit.
- **`ZPH` of PROC PHREG is the test of 1994.** It takes the covariance as constant over time. R (since
  survival 3.0) and we use the score test of the full model. For age in the lung data: 0.7229 in SAS,
  0.6474 here.
- **Type III test of a product in PROC MIXED with Satterthwaite.** The denominator degrees of freedom
  depend on which visit is the base. SAS takes the last, we the first. With our base SAS gives our
  p-value.
- **p-values of the CDISC pilot report are rounded two times.** 0.05745 stands there as 0.058. To 4
  digits first and then to 3 fits 233 of 234 p-values of the adverse events.
- **"CMH test" of table 14-3.13 is the test of the row means.** The report does not say it. General
  association gives 0.4782 for week 8, the row means 0.2727, which is printed.
- **statsmodels 0.15.0, interval of Miettinen and Nurminen.** `score_test_proportions_2indep` puts the
  count of the second group into an equation where the paper has its size. SAS and R equal us.
- **statsmodels 0.15.0, robust error of a Cox model with start and stop.** `score_residuals` never
  takes a row without an event during its time out of the risk set. Without two such rows of
  the bladder data it equals SAS, R and us.
- **Two-sided p-value of the exact binomial test.** `binom.test` adds all results that are less likely.
  PROC FREQ takes the smaller tail two times, and so do we.

## From random data

About 180 random data sets for each kind of model in `ts.stat` (200 for MMRM) went through R as well.
`derive/models_random.R` keeps those that showed a mistake here. What is left differs for a reason:

- **Standard error of a Cox model with an infinite hazard ratio.** `coxph` (survival 3.8.13) stops at a large number,
  and the errors of the other coefficients can be wrong too: 1.221 in one data set, where the same
  model with the level held at a very low hazard gives 1.8855. We give 1.8855.
- **Between and within degrees of freedom, main effect with visits in an interaction.** The
  estimate at the reference visit changes over the visits, so we give it the degrees of freedom
  within subjects. By its manual SAS uses those of the effect, which are between subjects, and R takes the smaller number.
  It stands in `.estimates` of the model. The differences at each visit are equal.
- **AIC and BIC of an OLS fit of statsmodels.** It does not count the variance as a parameter, so its
  AIC is 2 below that of R. We print what the fit says.
- **Adjusted means with a product of two numbers.** SAS takes the mean of the product and so do we.
  `emmeans` takes the product of the two means.
- **Ratios of 1000 and more** print as >999.99, as PROC LOGISTIC does with >999.999.

## shape

- **The dip test finds the rounding of the values.** 1,000 normal values rounded to whole years, or heights in inches
  written in cm, have a dip with p < 0.05 in all of 400 samples. So `ts.describe` first spreads each value over its
  rounding step. `ts.stat.dip` gives the published test without this step.
- **Pollard 2018, the article about the Python package tableone**, names several peaks for Age, Height and SysABP in its
  1,000 patients. `ts.stat.dip` agrees: p = 0.015, below 0.001 and below 0.001, and 0.95 for Weight. `ts.describe` names
  only SysABP (51 rows with 0). Without the rounding, Age and Height have one peak. The dip of Age, 0.019, is half of the
  38 rows with an age of 90.
- **Far outliers in the same article:** only Height, 5 rows, as here. We also name the single far outlier of Weight, 202.
  tableone is silent for one.
- **The p-value of the 63 departments of Hartigan and Hartigan** is 0.0879 here and 0.0867 in `diptest`. Both come from
  simulated tables.
