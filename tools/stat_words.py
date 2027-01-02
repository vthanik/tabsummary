"""What each parameter of ``ts.stat`` means, for the pages in docs/reference/stat.

A docstring that explains its parameters itself comes first. Then ``OWN``, then
``MODELS`` for the models, then ``SHARED``. The build stops if a parameter has no words.
"""

from __future__ import annotations

SHARED = {
    "x": "The values: a list, a NumPy array, or a column of a data frame. "
    "Missing values are left out.",
    "y": "The values of the second group.",
    "confidence": "The confidence level of the interval. `0.90` gives a 90% interval.",
    "events": "How many subjects have the event: one number for each group.",
    "denominator": "How many subjects there are: one number for each group.",
    "event": "`1` or `True` if the event occurred at `time`, `0` or `False` if the "
    "subject was censored.",
    "time": "The time to the event, or to the end of the observation.",
    "group": "The group of each subject.",
    "groups": "The values of each group: a dictionary with the names of the groups, or "
    "a list of lists.",
    "reference": "The group to compare with, needed if the groups have "
    "names, and not `1` and `0`. The other group is then the first one.",
    "treated": "The group of each subject: `1` for the treated and `0` for the others, "
    "or names together with `reference`.",
    "strata": "The stratum of each subject. The groups are compared within the strata.",
    "covariates": "More columns for the model: a data frame, or a dictionary of "
    "columns with numbers.",
    "ties": 'How events at the same time are counted: `"efron"`, `"breslow"`, '
    '`"exact"` or `"discrete"`, as explained above.',
    "kind": "What happened at `time`: a number or a word for each kind of event.",
    "cause": "The value in `kind` that stands for the event of interest. All other "
    "values except `censored` are competing events. If `kind` holds words, write "
    "`cause` and `censored`.",
    "censored": "The value in `kind` that stands for no event. `None` if every subject "
    "had an event.",
    "conf_type": "The scale on which the confidence limits are calculated: "
    '`"log-log"`, `"log"` or `"plain"`, as in '
    "[`kaplan_meier`](survival.md#kaplan_meier).",
    "design": "The result of `survey_design`.",
    "where": "Which rows to include, as a column of `True` and `False`. The other rows "
    "still count for the standard error. Use it for a subgroup.",
    "table": "The counts, as a list of rows, an array or a data frame.",
    "tables": "One table for each stratum, with one row for each group. With "
    "`denominator`: the events of the two groups in each stratum, such as "
    "`[[16, 5], [12, 7]]`.",
    "person_time": "The time at risk: one number for each group, for example in years.",
    "per": "The unit of the rate. `100` gives events per 100 years, if `person_time` "
    "is "
    "in years.",
    "not_worse_by": "The margin of a noninferiority test: a number above 0 in the unit "
    "of the difference. For proportions `0.1` is 10 percentage points. Also write "
    "`higher_is_better`. Not together with `equal_within`.",
    "higher_is_better": "`True` if a higher value is good for the subject, `False` if "
    "it is bad. Only needed with `not_worse_by`.",
    "equal_within": "The margins of an equivalence test: `0.1` for -0.1 to 0.1, or the "
    "lower and the upper margin, such as `(-0.1, 0.2)`. The interval then has a level "
    "of 90%.",
    "start": "The start of each time interval.",
    "stop": "The end of each time interval.",
    "subject": "The subject of each row.",
    "truth": "`1` or `True` for a subject with the event, `0` or `False` without.",
    "paired": "`True` if both columns hold the same subjects, in the same order.",
    "equal_variances": "`True` uses one variance for both groups (Pooled in SAS). "
    "`False` lets each group have its own (Satterthwaite, or Welch).",
    "rho": "`0` weights all times equally, as SAS does. A higher value, such as `1`, "
    "gives more weight to early events.",
}
"""Words that mean the same in all functions that take them."""

_CHANGE = "The values to compare with, of the same subjects in the same order. "
_ONE_GROUP = _CHANGE + "Leave it out to compare one group with `center`."
_DIFFERENCE = (
    '`"newcombe"`, `"newcombe corrected"`, `"miettinen-nurminen"`, `"mee"`, `"wald"`, '
    '`"wald corrected"`, `"agresti-caffo"`, `"hauck-anderson"`, `"exact"` or '
    '`"exact plain"`.'
)
_SHARE = (
    '`"wilson"`, `"wilson corrected"`, `"exact"`, `"jeffreys"`, `"agresti-coull"`, '
    '`"wald"`, `"wald corrected"`, `"mid-p"` or `"blaker"`.'
)

OWN = {
    "p_adjust.method": "How the p-values are adjusted: one of the methods above.",
    "p_adjust.p_values": "The p-values, in any order.",
    "ansari_bradley.x": "The values of the first group.",
    "association.table": "The counts: one row and one column for each category, in "
    "their order.",
    "beta_posterior.above": "One proportion, or a list. The result says how probable "
    "it "
    "is that the true proportion is higher.",
    "beta_posterior.events": "How many subjects have the event.",
    "beta_posterior.denominator": "How many subjects there are.",
    "beta_posterior.prior": "The two numbers of the beta distribution before the "
    "study, each above 0.",
    "binomial_test.alternative": '`"two-sided"`: is the proportion different from '
    '`p`? `"greater"`: is it higher? `"less"`: is it lower? It changes only the '
    "p-value.",
    "binomial_test.events": "How many subjects have the event.",
    "binomial_test.method": "How the p-value is calculated: one of the methods above.",
    "binomial_test.denominator": "How many subjects there are.",
    "binomial_test.p": "The proportion to compare with, above 0 and below 1: "
    "`0.25`, not `25`.",
    "bland_altman.coverage": "The proportion of the differences between the limits of "
    "agreement.",
    "bland_altman.x": "The values of the first method.",
    "bland_altman.y": "The values of the second method, for the same subjects in the "
    "same order.",
    "bowker.table": "The counts: rows are the first time, columns the second time, "
    "with "
    "the same categories in the same order.",
    "breslow_day.denominator": "How many subjects there are, in the same shape as "
    "`tables`: one row for each stratum, one column for each group. Then `tables` "
    "holds only the numbers of events.",
    "breslow_day.tarone": "`True` uses the adjustment of Tarone. `False` leaves it "
    "out, as the line that SAS prints without an option.",
    "chi_square.method": "The test: one of the methods above.",
    "chi_square.denominator": "How many subjects each group has, if `table` holds only "
    "the number of events in each group.",
    "chi_square.table": "The counts: one row for each group, one column for each "
    "category. With `denominator`: the number of events in each group.",
    "cmh.column_scores": "Your own scores for the categories, one for each column. For "
    '`"row means"` and `"correlation"`.',
    "cmh.kind": 'The question: `"any difference"`, `"row means"` or `"correlation"`, '
    "as explained above.",
    "cmh.denominator": "How many subjects there are, in the same shape as `tables`: "
    "one row for each stratum, one column for each group. Then `tables` holds only the "
    "numbers of events.",
    "cmh.row_scores": "Your own scores for the groups, one for each row, such as `[0, "
    '54, 81]` for the doses. Only for `kind="correlation"`.',
    "cmh.scores": "The scores of the ordered categories, and of the groups with "
    '`"correlation"`: `"table"`, `"rank"`, `"ridit"` or `"modridit"`, as explained '
    'above. An error with `"any difference"`.',
    "cochran_armitage.scores": "The doses of the groups. Without it 1, 2, 3 and so on.",
    "cochran_q.conditions": "One column of 0 and 1 for each time or treatment, with "
    "the "
    "subjects in the same order.",
    "common_odds_ratio.method": "How the interval and the p-value are calculated: "
    '`"mantel-haenszel"` or `"exact"`, as explained above.',
    "common_odds_ratio.denominator": "How many subjects there are, in the same shape "
    "as `tables`: one row for each stratum, one column for each group. Then `tables` "
    "holds only the numbers of events.",
    "common_risk_difference.method": "The weights of the strata and the interval: one "
    "of the methods above.",
    "common_risk_difference.denominator": "How many subjects there are, in the same "
    "shape as `tables`: one row for each stratum, one column for each group. Then "
    "`tables` holds only the numbers of events.",
    "common_risk_ratio.denominator": "How many subjects there are, in the same shape "
    "as `tables`: one row for each stratum, one column for each group. Then `tables` "
    "holds only the numbers of events.",
    "compare_roc.score_1": "The first score of each subject.",
    "compare_roc.score_2": "The second score of the same subjects.",
    "correlation.bias_adjusted": "`True` gives the interval of SAS, `False` that of R. "
    'It has no effect with `"kendall"`.',
    "correlation.method": "What is measured: one of the methods above.",
    "correlation.x": "The first measurement of each subject.",
    "correlation.y": "The second measurement of the same subjects.",
    "crossover.id": "The subject of each row.",
    "crossover.log": "`True` analyzes the logarithms and gives the ratio of the "
    "geometric means, in `.ratios`. `False` analyzes the values and gives the "
    "difference of the means, in `.differences`.",
    "crossover.period": "The period of each row, first or second.",
    "crossover.reference": "The treatment to compare with. The result is the other one "
    "against it.",
    "crossover.treatment": "The treatment of each row.",
    "crossover.value": "The outcome, one row for each subject and period.",
    "cumulative_incidence.error": 'The variance: `"aalen"`, the default of SAS, or '
    '`"delta"`, the option `ERROR=DELTA`.',
    "cumulative_incidence.group": "The group of each subject. Without it there is one "
    "curve for all.",
    "diagnostic.fn": "Subjects with the disease and a negative test (false negative).",
    "diagnostic.fp": "Subjects without the disease and a positive test (false "
    "positive).",
    "diagnostic.method": "How the intervals of the percentages are calculated: one of "
    "the methods of `proportion`.",
    "diagnostic.tn": "Subjects without the disease and a negative test (true "
    "negative).",
    "diagnostic.tp": "Subjects with the disease and a positive test (true positive).",
    "dunnett.reference": "The name of the control group. For groups without names its "
    "position, `0` for the first.",
    "effect_size.method": "What the difference is divided by: one of the methods "
    "above.",
    "emax.dose": "The dose of each subject.",
    "emax.hill": "`True` also estimates how steep the curve is. It needs four "
    "different doses.",
    "emax.response": "The outcome of each subject.",
    "equal_variances.method": 'The test: one of the methods above. `"folded f"` needs '
    "two groups.",
    "find.text": "A word, a question, or a name in SAS or R. Without it, all "
    "statistics "
    "are listed.",
    "fisher.limit": "How many steps to calculate before the function stops with an "
    "error.",
    "fisher.denominator": "How many subjects each group has, if `table` holds only the "
    "number of events in each group.",
    "fisher.table": "The counts: one row for each group, one column for each category. "
    "With `denominator`: the number of events in each group.",
    "frequencies.events": "The count of each category.",
    "frequencies.denominator": "The number that is 100%. Without it, the sum "
    "of the counts.",
    "friedman.blocks": "One row for each subject, one column for each treatment.",
    "gail_simon.estimates": "The effect in each stratum, instead of `tables`.",
    "gail_simon.denominator": "How many subjects there are, in the same shape as "
    "`tables`: one row for each stratum, one column for each group. Then `tables` "
    "holds only the numbers of events.",
    "gail_simon.std_errors": "The standard error of each effect.",
    "geometric_mean_ratio.ratio": "The ratio to test against.",
    "goodness_of_fit.events": "The count of each category.",
    "goodness_of_fit.method": '`"pearson"` or `"likelihood ratio"`.',
    "goodness_of_fit.shares": "The expected proportion or percentage of each category, "
    "together 1 or 100. Without it, all are equal.",
    "hazard_ratio.test": 'How the p-value is calculated: `"wald"`, `"score"` or '
    '`"likelihood ratio"`, as explained above.',
    "hodges_lehmann.method": 'How the interval is calculated: `"asymptotic"` or '
    '`"exact"`, as explained above. The estimate stays the same.',
    "icc.average": "`False` is the reliability of one rating. `True` is that of the "
    "mean of all raters, for a study that uses this mean.",
    "icc.model": "Which raters rated the subjects, and if a rater who is always higher "
    "counts: `1`, `2` or `3`, as explained above.",
    "icc.ratings": "One row for each subject, one column for each rater.",
    "jonckheere.groups": "The values of each group, in the order of the groups: a list "
    "of lists, or a dictionary.",
    "kaplan_meier.conf_type": "The scale on which the confidence limits are "
    'calculated: `"log-log"`, `"log"` or `"plain"`, as explained above.',
    "kappa.table": "The counts: one row for each category of the first rater, one "
    "column "
    "for each category of the second.",
    "kappa.weights": 'How much a near miss counts: `"linear"` or `"quadratic"`, for '
    "ordered categories. Without it, only the same answer counts.",
    "ks_test.method": 'How the p-value is calculated: `"asymptotic"` or `"exact"`, as '
    "explained above.",
    "life_table.breaks": "The start of each interval, such as `range(0, 16)`. The last "
    "interval has no end.",
    "life_table.closed": 'Where an event exactly at a break counts: `"left"` puts it '
    'into the interval that starts there, `"right"` into the one that ends there.',
    "life_table.counts": "How many subjects each row stands for. Without it, one.",
    "log_rank.alternative": '`"two-sided"`: do the curves differ? `"less"`: does the '
    'first group have fewer events than `reference`? `"greater"`: more?',
    "log_rank.gamma": 'The power of 1 - S for `method="fleming-harrington"`, 0 or '
    "above.",
    "log_rank.method": "The weight of each event time: one of the methods above.",
    "log_rank.reference": 'The group to compare with. Only for `alternative="less"` or '
    '`"greater"`.',
    "log_rank.rho": 'The power of S for `method="fleming-harrington"`, 0 or above. '
    "Write `rho`, `gamma` or both; the other one is 0.",
    "log_rank.scores": "One number for each group in sorted order, such as its dose. "
    "Only with `trend=True`.",
    "log_rank.trend": "`True` tests if the survival changes from group to group in "
    "their order.",
    "log_rank_one_sample.alternative": '`"two-sided"`: is the survival different from '
    'the known curve? `"less"`: are there fewer events than it expects? `"greater"`: '
    "more?",
    "log_rank_one_sample.cumulative_hazard": "The known curve, as a function of time: "
    "minus the logarithm of the survival.",
    "log_rank_one_sample.median": "The median of the known curve, if it is "
    "exponential.",
    "mad.scaled": "`True` multiplies the result by 1.4826, so that it estimates the "
    "SD.",
    "mantel_fleiss.denominator": "How many subjects there are, in the same shape as "
    "`tables`: one row for each stratum, one column for each group. Then `tables` "
    "holds only the numbers of events.",
    "mcnemar.interval": "How the interval of the difference is calculated: "
    '`"newcombe"`, `"tango"` or `"wald"`, as explained above.',
    "mcnemar.method": 'The test: `"chi-square"`, `"corrected"` or `"exact"`, as '
    "explained above.",
    "mcnemar.table": "The counts: rows are the first time (yes, no), columns the "
    "second "
    "time (yes, no).",
    "mean_events.event": "`1` if an event ends the interval, else `0`.",
    "mean_events.id": "The subject of each interval. Several intervals of one subject "
    "belong together.",
    "missing.x": "The values: a list, a NumPy array, or a column of a data frame.",
    "normality.method": "The test: one of the methods above.",
    "number_needed.higher_is_better": "`True` if the event is good for the subject, "
    "`False` if it is bad.",
    "number_needed.method": "How the interval of the difference is calculated: one of "
    "the methods of `risk_difference`.",
    "odds_ratio.method": "How the interval is calculated: one of the methods above.",
    "poisson_test.alternative": '`"two-sided"`: is the true rate different from '
    '`rate`? `"greater"`: is it higher? `"less"`: is it lower? It changes only the '
    "p-value.",
    "poisson_test.events": "The number of events.",
    "poisson_test.method": "How the p-value is calculated: one of the methods above.",
    "poisson_test.person_time": "The time at risk, for example in years.",
    "poisson_test.rate": "The rate to compare with, per 100 or per `per`.",
    "pool_imputations.measure": "The name of the estimate in the result.",
    "proportion.events": "How many subjects have the event.",
    "proportion.method": "How the interval is calculated: one of the methods above.",
    "proportion.denominator": "How many subjects there are.",
    "proportional_hazards.covariates": "The columns to test, as numbers: one column, a "
    "dictionary or a data frame.",
    "proportional_hazards.ties": 'How events at the same time are counted: `"efron"` '
    'or `"breslow"`, as in [`hazard_ratio`](survival.md#hazard_ratio).',
    "proportional_hazards.transform": "The scale of the time: one of the words above.",
    "quantile.p": "The proportion of the values below the result: one number from 0 "
    "to 1, such as `0.9`. For several quantiles write one call for each.",
    "rate.events": "The number of events.",
    "rate.method": "How the interval is calculated: one of the methods above.",
    "rate.person_time": "The time at risk, for example in years.",
    "rate_difference.events": "The number of events in each group.",
    "rate_difference.method": "How the interval and the p-value are calculated: "
    '`"miettinen-nurminen"` or `"normal"`, as explained above.',
    "rate_ratio.events": "The number of events in each group.",
    "rate_ratio.method": "How the interval and the p-value are calculated: one of the "
    "methods above.",
    "recurrent_ratio.event": "`1` if an event ends the interval, else `0`.",
    "recurrent_ratio.id": "The subject of each interval. Several intervals of one "
    "subject belong together.",
    "recurrent_ratio.method": 'The variance: `"lwyy"` or `"andersen-gill"`, as '
    "explained above.",
    "recurrent_ratio.ties": 'How events at the same time are counted: `"efron"` or '
    '`"breslow"`. With `method="andersen-gill"` also `"exact"` or `"discrete"`, as in '
    "[`hazard_ratio`](survival.md#hazard_ratio).",
    "risk_difference.method": "How the interval is calculated: one of the methods "
    "above.",
    "risk_ratio.method": "How the interval is calculated: one of the methods above.",
    "rmst.measure": '`"difference"`: the time gained, in the unit of `time`; 0 is no '
    'effect. `"ratio"`: the mean time of the first group divided by that of the '
    "second; 1 is no effect.",
    "rmst.until": "The end of the time period, in the unit of `time`. Up to there, "
    "both groups need subjects who are still observed.",
    "roc.score": "The score of each subject. A higher score speaks for the event.",
    "sign_test.center": "With one column: the value to compare with. With two columns: "
    "the change to test against, `0` for no change.",
    "sign_test.y": _ONE_GROUP,
    "signed_rank.center": "With one column: the value to compare with. With two "
    "columns: the change to test against, `0` for no change.",
    "signed_rank.correction": "`False` leaves out the continuity correction of "
    '`method="normal"`.',
    "signed_rank.method": "How the p-value is calculated: one of the methods above.",
    "signed_rank.y": _ONE_GROUP,
    "smooth.at": "The places where the line is calculated, such as `[150, 165, 180]`. "
    "Without it, 100 places.",
    "smooth.degree": "`1` fits a straight line around each place, `2` a curve.",
    "smooth.span": "The proportion of the points that each place uses, above 0 and up "
    "to 1. A higher value gives a smoother line.",
    "smooth.x": "The horizontal position of each point.",
    "smooth.y": "The height of each point.",
    "standardized_difference_shares.x": "The count of each category in the first "
    "group.",
    "standardized_difference_shares.y": "The count of each category in the second "
    "group.",
    "stratified_proportion.events": "How many subjects have the event in each stratum.",
    "stratified_proportion.denominator": "How many subjects each stratum has.",
    "stratified_proportion.weights": "Your own weights of the strata, one for each, "
    "such as the sizes of the strata in the population.",
    "stratified_rate_ratio.events": "One row for each stratum, with the events of both "
    "groups.",
    "stratified_rate_ratio.person_time": "One row for each stratum, with the time at "
    "risk of both groups.",
    "survey_chi_square.columns": "The second category of each row.",
    "survey_chi_square.method": 'How the test allows for the design: `"first order"` '
    'or `"second order"`, as explained above.',
    "survey_chi_square.rows": "The first category of each row.",
    "survey_proportion.event": "`True` or `1` for a row with the event.",
    "survey_proportion.method": 'How the interval is calculated: `"wald"`, `"logit"`, '
    '`"exact"` or `"wilson"`, as explained above.',
    "survey_quantile.method": 'How the quantile is found: `"interpolated"` or '
    '`"step"`, as explained above.',
    "survey_quantile.p": "The proportion of the population below the result: `0.5` is "
    "the "
    "median.",
    "survey_risk_difference.event": "`True` or `1` for a row with the event.",
    "survival_difference.at": "The time at which the groups are compared.",
    "survival_quantile_difference.p": "The proportion with the event: `0.5` compares "
    "the medians.",
    "survival_quantile_difference.window": "The width of the time window for the "
    "interval, in the unit of `time`. A wide window uses more events, but from a "
    "longer part of the curve.",
    "t_test.confidence": "The confidence level of the interval: 95%, or 90% with "
    "`equal_within`.",
    "t_test.mean": "With one column: the value to test against. With two columns: the "
    "difference to test against, `0` for no difference.",
    "t_test.y": "The values of the second group. Leave it out to compare one group "
    "with "
    "`mean`.",
    "time_at_risk.first_event": "The time of the first event, missing for a subject "
    "without one.",
    "time_at_risk.follow_up": "How long each subject was observed.",
    "time_at_risk.group": "The group of each subject. Without it there is one result "
    "for "
    "all.",
    "trimmed_mean.proportion": "The proportion of the values that is excluded at each "
    "end, from "
    "0 to below 0.5. `0.1` leaves out the lowest 10% and the highest 10%.",
    "van_elteren.x_strata": "The stratum of each value in `x`.",
    "van_elteren.y_strata": "The stratum of each value in `y`.",
    "wilcoxon.correction": "`False` leaves out the continuity correction, which gives "
    'a smaller p-value. No effect with `method="exact"`.',
    "wilcoxon.method": 'How the p-value is calculated: `"normal"`, `"t"` or `"exact"`, '
    "as explained above.",
    "win_ratio.measure": 'What the result says: `"ratio"`, `"odds"` or `"net '
    'benefit"`, as explained above.',
    "win_ratio.outcomes": "The outcomes, the most important first: a pair `(time, "
    "event)`, or a column of numbers where higher is better.",
    "zelen.limit": "How many steps to calculate before the function stops with an "
    "error. The default is about ten seconds.",
    "zelen.denominator": "How many subjects there are, in the same shape as `tables`: "
    "one row for each stratum, one column for each group. Then `tables` holds only the "
    "numbers of events.",
}
"""Words of one function: ``"function.parameter"``."""

for _name in ("risk_difference", "common_risk_difference"):
    OWN[f"{_name}.confidence"] = OWN["t_test.confidence"]
# With two groups, "The values" alone would not say which ones.
for _name in (
    "ansari_bradley",
    "effect_size",
    "geometric_mean_ratio",
    "hodges_lehmann",
    "ks_test",
    "mood_test",
    "standardized_difference",
    "t_test",
    "van_elteren",
    "wilcoxon",
):
    OWN[f"{_name}.x"] = "The values of the first group. Missing values are left out."

MODELS = {
    "linear": "logistic ordinal poisson negative_binomial cox mmrm",
    "logistic": "ordinal",
    "poisson": "negative_binomial",
}
"""A docstring that also explains the words of other models."""
