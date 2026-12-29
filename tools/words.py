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
    ("N", "Denominator of the row", "`86`"),
    ("n unweighted", "Number of respondents, without weights", "`212`"),
    ("N unweighted", "Denominator, without weights", "`430`"),
    ("percent", "`n` as a percentage of `N`. Short form in a cell: `%`", "`9.3`"),
    (
        "percent ci",
        "Confidence interval of the percentage, by default Wilson",
        "`(4.8, 17.3)`",
    ),
    ("cumulative n", "Number of subjects in the row and all rows above it", "`151`"),
    ("cumulative percent", "The same as a percentage. Also `cumulative %`", "`64.6`"),
    (
        "row percent",
        "Percentage of the row total in a cross table. Also `row %`",
        "`37.1`",
    ),
    ("column percent", "Percentage of the column total. Also `column %`", "`61.6`"),
    ("missing percent", "Percentage of missing values. Also `missing %`", "`2.9`"),
    ("distinct", "Number of distinct values", "`5`"),
    (
        "most frequent",
        "The three most frequent values, with counts",
        "`F (143), M (111)`",
    ),
    (
        "percent of sum",
        "Sum of the row as a percentage of the total sum. Also `% of sum`",
        "`31.4`",
    ),
    ("events", "Number of events. A subject can have several", "`11`"),
    ("rate", "Incidence rate: subjects with an event per time at risk", "`0.42`"),
    ("event rate", "Event rate: all events per time at risk", "`0.51`"),
    ("years", "Total time at risk in years", "`127.4`"),
    ("event-free", "Percentage without the event at a given time", "`62.4`"),
    ("at risk", "Number of subjects at risk at a given time", "`41`"),
    ("cumulative events", "Subjects with the event up to a given time", "`14`"),
    ("mean time to 24", "Restricted mean event-free time up to 24", "`20.9`"),
    ("follow-up", "Median follow-up time", "`21.8`"),
    ("censored", "Number of censored subjects", "`63`"),
    ("difference", "First group minus second group", "`7.0`"),
    ("risk ratio", "First percentage divided by the second", "`2.35`"),
    ("odds ratio", "First odds divided by the second", "`2.73`"),
    (
        "hazard ratio",
        "Ratio of the event rates in two groups, from a Cox model",
        "`0.59`",
    ),
    ("rate ratio", "First rate divided by the second", "`1.80`"),
    ("mean ratio", "Ratio of two geometric means", "`1.04`"),
    ("estimate", "Estimated effect in a model of any type", "`1.12`"),
    ("statistic", "Test statistic in a model: t, z or chi-square", "`2.18`"),
    ("p", "The p-value", "`0.029`"),
    ("r", "Correlation of two columns, in `ts.correlations`", "`0.66`"),
    (
        "stars",
        "Stars for a small p-value, behind an effect: `difference{stars}`",
        "`7.0*`",
    ),
]
