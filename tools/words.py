"""Every statistic of a cell: its meaning and formula. For docs/guide/precision.md.

The examples are calculated when the site is built. A test compares the words here with
the words that the package knows.
"""

from __future__ import annotations

WEIGHT = "weight"
"""Examples of these words come from the baseline weight of the placebo group."""

NUMBERS = {
    "Counts": [
        ("n", "Number of non-missing values", "count"),
        ("missing", "Number of missing values", "count"),
        ("sum", "Sum of all values", "Σ x"),
    ],
    "Central tendency": [
        ("mean", "Arithmetic mean", "Σ x / n"),
        (
            "median",
            "The middle value: half of the values lie below it",
            "SAS rule 5",
        ),
        (
            "mode",
            "Most frequent value",
            "the smallest, if several are equally frequent",
        ),
        (
            "trimmed mean",
            "Mean without the lowest 10% and the highest 10% of the values",
            "Σ of the kept x / their number",
        ),
        (
            "geometric mean",
            "Mean of the logarithms, transformed back",
            "exp(mean of ln x)",
        ),
    ],
    "Variability": [
        (
            "sd",
            "Standard deviation: spread around the mean",
            "√( Σ (x - mean)² / (n - 1) )",
        ),
        ("variance", "Square of the SD", "SD²"),
        ("se", "Standard error of the mean", "SD / √n"),
        (
            "cv",
            "Coefficient of variation: SD as a percentage of the mean",
            "100 × SD / mean",
        ),
        ("min", "Minimum", ""),
        ("max", "Maximum", ""),
        ("range", "Difference between maximum and minimum", "max - min"),
        ("q1", "First quartile: 25% of the values lie below it", "SAS rule 5"),
        ("q3", "Third quartile: 75% of the values lie below it", "SAS rule 5"),
        ("iqr", "Interquartile range", "Q3 - Q1"),
        (
            "p10",
            "10th percentile. Any percentile works: p5, p95, p2.5",
            "SAS rule 5",
        ),
        ("mad", "Median absolute deviation from the median", "median of |x - median|"),
        (
            "geometric sd",
            "SD of the logarithms, transformed back to a factor",
            "exp(s), s = SD of ln x",
        ),
        (
            "geometric se",
            "Standard error of the geometric mean",
            "geometric mean × s / √n",
        ),
        (
            "geometric cv",
            "Coefficient of variation from the logarithms, in percent",
            "100 × √(exp(s²) - 1)",
        ),
    ],
    "Shape": [
        (
            "skewness",
            "Asymmetry of the distribution. 0 for a symmetric one",
            "as SAS, type 2",
        ),
        (
            "kurtosis",
            "Weight of the tails. 0 for a normal distribution",
            "as SAS, type 2",
        ),
    ],
    "Confidence intervals": [
        ("mean ci", "Confidence interval of the mean", "mean ± t × SE"),
        (
            "median ci",
            "Confidence interval of the median",
            "from order statistics, distribution-free",
        ),
        (
            "geometric mean ci",
            "Confidence interval of the geometric mean",
            "exp(mean of ln x ± t × s / √n)",
        ),
        ("sd ci", "Confidence interval of the SD", "from the chi-square distribution"),
    ],
}

OTHERS = [
    ("n", "Number of subjects in the row", "`8`"),
    ("n/N", "The same with the number that is 100 %", "`8/86`"),
    ("percent", "`n` as a percentage of `N`. Short form in a cell: `%`", "`9.3`"),
    (
        "percent ci",
        "Confidence interval of the percentage, by default Wilson",
        "`(4.8, 17.3)`",
    ),
    ("cumulative n", "Number of subjects in the row and all rows above it", "`86`"),
    ("cumulative percent", "The same as a percentage. Also `cumulative %`", "`100`"),
    ("missing percent", "Percentage of missing values. Also `missing %`", "`2.9`"),
    ("events", "Number of events. A subject can have several", "`11`"),
    ("rate", "Subjects with an event, or all events, per time at risk", "`20.11`"),
    ("years", "Total time at risk in years", "`34.8`"),
    ("event-free", "Percentage without the event at a given time", "`67.9`"),
    ("at risk", "Number of subjects at risk, also at a given time", "`47`"),
    ("cumulative events", "Subjects with the event up to a given time", "`25`"),
    ("censored", "Number of censored subjects", "`40`"),
    ("mean time to 24", "Restricted mean event-free time up to 24", "`16.82`"),
    ("follow-up", "Median follow-up time", "`19.0`"),
    (
        "difference",
        "Treatment minus reference: of means, medians, percentages or rates",
        "`18.8`",
    ),
    (
        "median difference",
        "Hodges-Lehmann estimate, or the difference of two median survival times",
        "`-1.0`",
    ),
    (
        "standardized difference",
        "Difference divided by the pooled SD",
        "`0.41`",
    ),
    ("adjusted mean", "Mean from a linear model with covariates", "`2.6`"),
    ("risk ratio", "One percentage divided by the other", "`1.79`"),
    ("odds ratio", "One odds divided by the other", "`2.37`"),
    ("mean ratio", "Ratio of two geometric means", "`1.26`"),
    ("rate difference", "One rate minus the other", "`22.22`"),
    ("rate ratio", "One rate divided by the other", "`1.97`"),
    (
        "hazard ratio",
        "Ratio of the event rates of two treatments, from a Cox model",
        "`0.42`",
    ),
    ("difference at 12", "Difference of the event-free percentages at 12", "`20.2`"),
    ("q1 difference", "Difference of the times when 25% had the event", "`9.1`"),
    ("q3 difference", "Difference of the times when 75% had the event", "`NE`"),
    ("mean time difference to 24", "Difference of two restricted means", "`4.12`"),
    ("mean time ratio to 24", "Ratio of two restricted means", "`1.24`"),
    ("p-value", "The p-value. A note names the test", "`0.029`"),
    (
        "interaction p-value",
        "Does the effect differ between the subgroups?",
        "`0.048`",
    ),
    ("estimate", "Estimated effect in a model of any type", "`1.12`"),
    ("statistic", "Test statistic in a model: t, z or chi-square", "`2.18`"),
    ("r", "Correlation of two columns, in `ts.correlations`", "`0.66`"),
]

VALUES = "as the values"
DEFAULTS = {
    "n/N": "integer",
    "difference": VALUES,
    "median difference": VALUES,
    "q1 difference": VALUES,
    "q3 difference": VALUES,
    "difference at 12": "`.1f`",
    "adjusted mean": "as the mean",
    "standardized difference": "`.2f`",
    "rate difference": "`.2f`",
    "mean time difference to 24": VALUES,
    "mean time ratio to 24": "`.2f`",
    "p-value": "`.3f`",
    "interaction p-value": "`.3f`",
}
"""Decimals of the words that only a comparison knows."""
