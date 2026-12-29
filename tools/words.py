"""Every word of a cell: what it is, and its formula. For docs/guide/precision.md.

The examples are calculated when the site is built. A test compares the words here with
the words that the package knows.
"""

from __future__ import annotations

WEIGHT = "weight"
"""Examples of these words come from the baseline weight of the placebo group."""

NUMBERS = {
    "Count": [
        ("n", "Subjects with a value", "count"),
        ("missing", "Subjects without a value", "count"),
        ("sum", "All values together", "Σ x"),
    ],
    "Middle": [
        ("mean", "The average", "Σ x / n"),
        (
            "median",
            "Half of the values are below it",
            "value in the middle, SAS rule 5",
        ),
        (
            "mode",
            "The value that comes most often",
            "the smallest one, if there are several",
        ),
        (
            "trimmed mean",
            "The average without the lowest 10% and the highest 10%",
            "Σ of the kept x / their number",
        ),
        (
            "geometric mean",
            "The average on the log scale, taken back",
            "exp(mean of ln x)",
        ),
    ],
    "Spread": [
        ("sd", "How far the values lie from the mean", "√( Σ (x - mean)² / (n - 1) )"),
        ("variance", "The SD, squared", "SD²"),
        ("se", "How uncertain the mean is", "SD / √n"),
        ("cv", "The SD in percent of the mean", "100 × SD / mean"),
        ("min", "The smallest value", ""),
        ("max", "The largest value", ""),
        ("range", "From the smallest to the largest", "max - min"),
        ("q1", "A quarter of the values are below it", "SAS rule 5"),
        ("q3", "Three quarters of the values are below it", "SAS rule 5"),
        ("iqr", "The width of the middle half", "Q3 - Q1"),
        (
            "p10",
            "10% of the values are below it. Any number works: p5, p95, p2.5",
            "SAS rule 5",
        ),
        ("mad", "The median distance from the median", "median of |x - median|"),
        (
            "geometric sd",
            "The spread on the log scale, a factor",
            "exp(s), s = SD of ln x",
        ),
        (
            "geometric se",
            "How uncertain the geometric mean is",
            "geometric mean × s / √n",
        ),
        (
            "geometric cv",
            "The spread on the log scale, in percent",
            "100 × √(exp(s²) - 1)",
        ),
    ],
    "Shape": [
        ("skewness", "Does the shape lean to one side? 0 is even", "as SAS, type 2"),
        ("kurtosis", "How heavy are the tails? 0 is normal", "as SAS, type 2"),
    ],
    "Interval": [
        ("mean ci", "Interval of the mean", "mean ± t × SE"),
        ("median ci", "Interval of the median", "between two values, no shape assumed"),
        (
            "geometric mean ci",
            "Interval of the geometric mean",
            "exp(mean of ln x ± t × s / √n)",
        ),
        ("sd ci", "Interval of the SD", "from the chi-square distribution"),
    ],
}

OTHERS = [
    ("n", "Subjects in this line", "`8`"),
    ("N", "All subjects who could be in it", "`86`"),
    ("n unweighted", "Subjects really counted, if the data have weights", "`212`"),
    ("N unweighted", "All subjects, if the data have weights", "`430`"),
    ("percent", "`n` of `N`. In a cell you can write `%`", "`9.3`"),
    ("percent ci", "Interval of the percent, by Wilson", "`(4.8, 17.3)`"),
    ("cumulative n", "Subjects in this line and in all lines above it", "`151`"),
    ("cumulative percent", "The same as a percent, `cumulative %`", "`64.6`"),
    ("row percent", "Of the same line of a cross table. Also `row %`", "`37.1`"),
    ("column percent", "Of everybody in the same column. Also `column %`", "`61.6`"),
    ("missing percent", "Empty values, of all rows. Also `missing %`", "`2.9`"),
    ("distinct", "How many distinct values a column has", "`5`"),
    (
        "most frequent",
        "The three values that occur most, with counts",
        "`F (143), M (111)`",
    ),
    (
        "percent of sum",
        "The sum of a line, of the whole sum. Also `% of sum`",
        "`31.4`",
    ),
    ("events", "Rows of the data, so one subject can count several times", "`11`"),
    ("rate", "Subjects with an event, for the time they were watched", "`0.42`"),
    ("event rate", "All events, for the time that subjects were watched", "`0.51`"),
    ("years", "The time behind a rate, in years", "`127.4`"),
    ("event-free", "Percent still without the event at a time", "`62.4`"),
    ("at risk", "Subjects still watched at a time", "`41`"),
    ("mean time to 24", "The average time without the event, up to 24", "`20.9`"),
    ("follow-up", "How long half of the subjects were watched", "`21.8`"),
    ("censored", "Subjects without the event when last seen", "`63`"),
    ("difference", "First group minus second group", "`7.0`"),
    ("risk ratio", "First percent divided by the second", "`2.35`"),
    ("odds ratio", "First odds divided by the second", "`2.73`"),
    ("hazard ratio", "Ratio of the speed at which the event comes", "`0.59`"),
    ("rate ratio", "First rate divided by the second", "`1.80`"),
    ("mean ratio", "Ratio of two geometric means", "`1.04`"),
    ("estimate", "The effect in a model, whatever its kind", "`1.12`"),
    ("statistic", "The test value in a model: t, z or chi-square", "`2.18`"),
    ("p", "The p-value", "`0.029`"),
]
