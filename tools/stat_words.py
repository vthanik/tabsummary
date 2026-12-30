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
    "out_of": "How many subjects there are: one number for each group.",
    "event": "`1` or `True` if the event occurred at `time`, `0` or `False` if the "
    "subject was censored.",
    "time": "The time to the event, or to the end of the observation.",
    "group": "The group of each subject.",
    "groups": "The values of each group: a dictionary with the names of the groups, or "
    "a list of lists.",
    "reference": "The group to compare with, needed if `group` holds names. "
    "The other group is then the first one.",
    "treated": "The group of each subject: `1` for the treated and `0` for the others, "
    "or names together with `reference`.",
    "strata": "The stratum of each subject. The groups are compared within the strata.",
    "covariates": "More columns for the model: a data frame, or a dictionary of "
    "columns with numbers.",
    "ties": 'How events at the same time are counted: `"efron"`, `"breslow"`, '
    '`"exact"` or `"discrete"`.',
    "kind": "What happened at `time`: a number or a word for each kind of event.",
    "cause": "The value in `kind` that stands for the event of interest. All other "
    "values are competing events.",
    "censored": "The value in `kind` that stands for no event.",
    "conf_type": "The scale on which the confidence limits are calculated: "
    '`"log-log"`, `"log"` or `"plain"`.',
    "design": "The result of `survey_design`.",
    "where": "Which rows to include, as a column of `True` and `False`. The other rows "
    "still count for the standard error. Use it for a subgroup.",
    "table": "The counts, as a list of rows, an array or a data frame.",
    "tables": "One table for each stratum, with one row for each group. With `out_of`: "
    "the events of the two groups in each stratum, such as `[[16, 5], [12, 7]]`.",
    "person_time": "The time at risk: one number for each group, for example in years.",
    "per": "The unit of the rate. `100` gives events per 100 years, if `person_time` "
    "is "
    "in years.",
    "alternative": '`"two-sided"`, `"greater"` or `"less"`.',
    "not_worse_by": "The margin of a noninferiority test. Also write "
    "`higher_is_better`.",
    "higher_is_better": "`True` if a higher value is good for the subject, `False` if "
    "it is bad. Only needed with `not_worse_by`.",
    "equal_within": "The margins of an equivalence test: one number, or the lower and "
    "the upper margin.",
    "start": "The start of each time interval.",
    "stop": "The end of each time interval.",
    "subject": "The subject of each row.",
    "truth": "`1` or `True` for a subject with the event, `0` or `False` without.",
    "center": "The value to compare with, if there is only one group.",
    "paired": "`True` if both columns hold the same subjects, in the same order.",
    "equal_variances": "`True` pools the variances of the two groups.",
    "rho": "Gives more weight to early events. `0` weights all times equally.",
    "limit": "The largest number of steps. A table that needs more stops with a "
    "message.",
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
    "adjust_p.method": '`"bonferroni"`, `"holm"`, `"hochberg"`, `"hommel"`, `"sidak"`, '
    '`"fdr"` or `"by"`.',
    "adjust_p.p_values": "The p-values, in any order.",
    "ansari_bradley.x": "The values of the first group.",
    "association.table": "The counts: one row and one column for each category, in "
    "their order.",
    "beta_posterior.above": "One proportion, or a list. The result says how probable "
    "it "
    "is that the true proportion is higher.",
    "beta_posterior.events": "How many subjects have the event.",
    "beta_posterior.out_of": "How many subjects there are.",
    "beta_posterior.prior": "The two numbers of the beta distribution before the "
    "study.",
    "binomial_test.events": "How many subjects have the event.",
    "binomial_test.method": '`"exact"`, `"exact by likelihood"`, `"mid-p"`, `"normal"` '
    'or `"normal corrected"`.',
    "binomial_test.out_of": "How many subjects there are.",
    "binomial_test.share": "The proportion to compare with, from 0 to 1.",
    "bland_altman.coverage": "The share of the differences between the limits of "
    "agreement.",
    "bland_altman.x": "The values of the first method.",
    "bland_altman.y": "The values of the second method, for the same subjects in the "
    "same order.",
    "bowker.table": "The counts: rows are the first time, columns the second time, "
    "with "
    "the same categories in the same order.",
    "breslow_day.tarone": "`True` uses the adjustment of Tarone.",
    "chi_square.method": '`"pearson"`, `"corrected"` (only for 2 by 2 tables) or '
    '`"likelihood ratio"`.',
    "chi_square.out_of": "How many subjects each group has, if `table` holds only the "
    "number of events in each group.",
    "chi_square.table": "The counts: one row for each group, one column for each "
    "category. With `out_of`: the number of events in each group.",
    "cmh.column_scores": "Your own scores for the columns, one for each.",
    "cmh.kind": '`"any difference"`, `"row means"` if the categories have an order, or '
    '`"correlation"` if the groups have an order too.',
    "cmh.row_scores": "Your own scores for the groups, such as their doses.",
    "cmh.scores": 'The scores of ordered categories: `"table"`, `"rank"`, `"ridit"` or '
    '`"modridit"`.',
    "cochran_armitage.scores": "The doses of the groups. Without it 1, 2, 3 and so on.",
    "cochran_q.conditions": "One column of 0 and 1 for each time or treatment, with "
    "the "
    "subjects in the same order.",
    "common_odds_ratio.method": '`"mantel-haenszel"` or `"exact"`.',
    "common_risk_difference.method": '`"mantel-haenszel"`, `"miettinen-nurminen"`, '
    '`"miettinen-nurminen cmh weights"`, `"newcombe"`, `"minimum risk"`, '
    '`"minimum risk uncorrected"` or `"summary score"`.',
    "compare_roc.score_1": "The first score of each subject.",
    "compare_roc.score_2": "The second score of the same subjects.",
    "correlation.bias_adjusted": "`False` calculates the interval without the small "
    "correction for bias.",
    "correlation.method": '`"pearson"`, `"spearman"` or `"kendall"`.',
    "correlation.x": "The first measurement of each subject.",
    "correlation.y": "The second measurement of the same subjects.",
    "crossover.id": "The subject of each row.",
    "crossover.log": "`True` analyzes the logarithms and gives a ratio. `False` gives "
    "a "
    "difference.",
    "crossover.period": "The period of each row, first or second.",
    "crossover.reference": "The treatment to compare with.",
    "crossover.treatment": "The treatment of each row.",
    "crossover.value": "The outcome, one row for each subject and period.",
    "cumulative_incidence.error": 'The variance: `"aalen"` or `"delta"`.',
    "cumulative_incidence.group": "The group of each subject. Without it there is one "
    "curve for all.",
    "diagnostic.fn": "Subjects with the disease and a negative test (false negative).",
    "diagnostic.fp": "Subjects without the disease and a positive test (false "
    "positive).",
    "diagnostic.method": f"The confidence interval of the percentages: {_SHARE}",
    "diagnostic.tn": "Subjects without the disease and a negative test (true "
    "negative).",
    "diagnostic.tp": "Subjects with the disease and a positive test (true positive).",
    "dunnett.control": "The name of the control group. For groups without names its "
    "position, `0` for the first.",
    "effect_size.method": '`"cohen"`, `"hedges"` or `"glass"`.',
    "emax.dose": "The dose of each subject.",
    "emax.hill": "`True` also estimates how steep the curve is.",
    "emax.response": "The outcome of each subject.",
    "equal_variances.method": '`"folded f"` for two groups, `"levene"`, '
    '`"levene absolute"`, `"brown-forsythe"` or `"bartlett"`.',
    "find.text": "A word, a question, or a name in SAS or R. Without it, all "
    "statistics "
    "are listed.",
    "fisher.out_of": "How many subjects each group has, if `table` holds only the "
    "number of events in each group.",
    "fisher.table": "The counts: one row for each group, one column for each category. "
    "With `out_of`: the number of events in each group.",
    "frequencies.events": "The count of each category.",
    "frequencies.out_of": "The number that is 100%. Without it, the sum of the counts.",
    "friedman.blocks": "One row for each subject, one column for each treatment.",
    "gail_simon.estimates": "The effect in each stratum, instead of `tables`.",
    "gail_simon.std_errors": "The standard error of each effect.",
    "geometric_mean_ratio.ratio": "The ratio to test against.",
    "goodness_of_fit.events": "The count of each category.",
    "goodness_of_fit.method": '`"pearson"` or `"likelihood ratio"`.',
    "goodness_of_fit.shares": "The expected proportion or percentage of each category. "
    "Without it, all are equal.",
    "hazard_ratio.test": 'The test of the ratio: `"wald"`, `"score"` or '
    '`"likelihood ratio"`.',
    "hodges_lehmann.method": 'The interval: `"asymptotic"`, or `"exact"` for small '
    "groups.",
    "icc.average": "`True` gives the reliability of the mean of all raters, not of one "
    "rater.",
    "icc.model": "`1`, `2` or `3`, as explained above.",
    "icc.ratings": "One row for each subject, one column for each rater.",
    "jonckheere.groups": "The values of each group, in the order of the groups: a list "
    "of lists, or a dictionary.",
    "kappa.table": "The counts: one row for each category of the first rater, one "
    "column "
    "for each category of the second.",
    "kappa.weights": 'For ordered categories: `"linear"` or `"quadratic"`.',
    "ks_test.method": 'The p-value: `"asymptotic"` or `"exact"`.',
    "life_table.breaks": "The start of each interval, such as `range(0, 16)`.",
    "life_table.closed": 'The end of an interval that belongs to it: `"left"` or '
    '`"right"`.',
    "life_table.counts": "How many subjects each row stands for.",
    "log_rank.alternative": '`"two-sided"`, `"less"` or `"greater"`. The last two need '
    "two groups and `reference`.",
    "log_rank.gamma": "Gives more weight to late events, with "
    '`method="fleming-harrington"`.',
    "log_rank.method": '`"log-rank"`, `"wilcoxon"`, `"tarone-ware"`, `"peto"`, '
    '`"modified peto"` or `"fleming-harrington"`.',
    "log_rank.reference": 'The group to compare with. Only for `alternative="less"` or '
    '`"greater"`.',
    "log_rank.rho": "Gives more weight to early events, with "
    '`method="fleming-harrington"`.',
    "log_rank.scores": "The scores of the groups for `trend=True`, such as their "
    "doses.",
    "log_rank.trend": "`True` tests for a trend over ordered groups.",
    "log_rank_one_sample.cumulative_hazard": "The known curve, as a function of time: "
    "minus the logarithm of the survival.",
    "log_rank_one_sample.median": "The median of the known curve, if it is "
    "exponential.",
    "mad.scaled": "`True` multiplies the result by 1.4826, so that it estimates the "
    "SD.",
    "mcnemar.interval": 'The interval of the difference: `"newcombe"`, `"tango"` or '
    '`"wald"`.',
    "mcnemar.method": 'The test: `"chi-square"`, `"corrected"` or `"exact"`.',
    "mcnemar.table": "The counts: rows are the first time (yes, no), columns the "
    "second "
    "time (yes, no).",
    "mean_events.event": "`1` if an event ends the interval, else `0`.",
    "missing.x": "The values: a list, a NumPy array, or a column of a data frame.",
    "normality.method": '`"shapiro-wilk"`, `"anderson-darling"`, '
    '`"kolmogorov-smirnov"` or `"cramer-von mises"`.',
    "number_needed.higher_is_better": "`True` if the event is good for the subject, "
    "`False` if it is bad.",
    "number_needed.method": f"The interval of the risk difference: {_DIFFERENCE}",
    "odds_ratio.method": '`"log"`, `"exact"`, `"mid-p"` or `"miettinen-nurminen"`.',
    "poisson_test.events": "The number of events.",
    "poisson_test.method": '`"exact"`, `"exact by likelihood"` or `"mid-p"`.',
    "poisson_test.person_time": "The time at risk, for example in years.",
    "poisson_test.rate": "The rate to compare with, per 100 or per `per`.",
    "pool_imputations.measure": "The name of the estimate in the result.",
    "proportion.events": "How many subjects have the event.",
    "proportion.method": _SHARE,
    "proportion.out_of": "How many subjects there are.",
    "proportional_hazards.covariates": "The columns to test, as numbers: one column, a "
    "dictionary or a data frame.",
    "proportional_hazards.ties": 'How events at the same time are counted: `"efron"` '
    "or "
    '`"breslow"`.',
    "proportional_hazards.transform": 'The scale of the time: `"km"`, `"rank"`, '
    '`"identity"` or `"log"`.',
    "quantile.p": "The share of the values below the result, from 0 to 1.",
    "rate.events": "The number of events.",
    "rate.method": 'The interval: `"exact"`, `"byar"`, `"normal"` or `"log"`.',
    "rate.person_time": "The time at risk, for example in years.",
    "rate_difference.events": "The number of events in each group.",
    "rate_difference.method": '`"miettinen-nurminen"` or `"normal"`.',
    "rate_ratio.events": "The number of events in each group.",
    "rate_ratio.method": '`"log"`, `"exact"`, `"exact by likelihood"` or `"mid-p"`.',
    "recurrent_ratio.event": "`1` if an event ends the interval, else `0`.",
    "recurrent_ratio.method": 'The variance: `"lwyy"` or `"andersen-gill"`.',
    "risk_difference.method": _DIFFERENCE,
    "risk_ratio.method": '`"log"`, `"miettinen-nurminen"` or `"koopman"`.',
    "rmst.measure": '`"difference"` or `"ratio"`.',
    "rmst.until": "The end of the time period, in the unit of `time`.",
    "roc.score": "The score of each subject. A higher score speaks for the event.",
    "sign_test.y": _ONE_GROUP,
    "signed_rank.correction": "`False` leaves out the continuity correction of "
    '`method="normal"`.',
    "signed_rank.method": 'The p-value: `"sas"`, `"exact"`, `"t"` or `"normal"`.',
    "signed_rank.y": _ONE_GROUP,
    "smooth.at": "The places where the line is calculated. Without it, 100 places.",
    "smooth.degree": "`1` fits a straight line around each place, `2` a curve.",
    "smooth.span": "The share of the points that each place uses. A higher value gives "
    "a smoother line.",
    "smooth.x": "The horizontal position of each point.",
    "smooth.y": "The height of each point.",
    "standardized_difference_shares.x": "The count of each category in the first "
    "group.",
    "standardized_difference_shares.y": "The count of each category in the second "
    "group.",
    "stratified_proportion.events": "How many subjects have the event in each stratum.",
    "stratified_proportion.out_of": "How many subjects each stratum has.",
    "stratified_proportion.weights": "Your own weights of the strata.",
    "stratified_rate_ratio.events": "One row for each stratum, with the events of both "
    "groups.",
    "stratified_rate_ratio.person_time": "One row for each stratum, with the time at "
    "risk of both groups.",
    "survey_chi_square.columns": "The second category of each row.",
    "survey_chi_square.method": '`"first order"` or `"second order"`.',
    "survey_chi_square.rows": "The first category of each row.",
    "survey_proportion.event": "`True` or `1` for a row with the event.",
    "survey_proportion.method": '`"wald"`, `"logit"`, `"exact"` or `"wilson"`.',
    "survey_quantile.method": '`"interpolated"` or `"step"`.',
    "survey_quantile.share": "The share of the population below the result: `0.5` is "
    "the "
    "median.",
    "survey_risk_difference.event": "`True` or `1` for a row with the event.",
    "survival_difference.at": "The time at which the groups are compared.",
    "survival_quantile_difference.p": "The share with the event: `0.5` compares the "
    "medians.",
    "survival_quantile_difference.window": "The width of the time window for the "
    "interval, in the unit of `time`.",
    "t_test.confidence": "The confidence level of the interval: 95%, or 90% with "
    "`equal_within`.",
    "t_test.mean": "The value to test against.",
    "t_test.y": "The values of the second group. Leave it out to compare one group "
    "with "
    "`mean`.",
    "time_at_risk.first_event": "The time of the first event, missing for a subject "
    "without one.",
    "time_at_risk.follow_up": "How long each subject was observed.",
    "time_at_risk.group": "The group of each subject. Without it there is one result "
    "for "
    "all.",
    "trimmed_mean.share": "The share of the values that is left out at each end.",
    "van_elteren.x_strata": "The stratum of each value in `x`.",
    "van_elteren.y_strata": "The stratum of each value in `y`.",
    "wilcoxon.correction": "`False` leaves out the continuity correction.",
    "wilcoxon.method": 'The p-value: `"normal"`, `"t"`, or `"exact"` for small groups.',
    "win_ratio.measure": '`"ratio"`, `"odds"` or `"net benefit"`.',
    "win_ratio.outcomes": "The outcomes, the most important first: a pair `(time, "
    "event)`, or a column of numbers where higher is better.",
    "zelen.limit": "The largest number of steps. Tables that need more stop with a "
    "message.",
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
