# Describe groups of subjects

`ts.summary` creates the table of baseline characteristics in an article, and the demographics table
of a clinical trial. The data need one row per subject. For a quick check of new data, use
[`ts.describe`](first-look.md) instead.

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
ts.summary(lung, {"age": "Age (years)", "ecog": "ECOG score"}, by="sex")
```

The dictionary holds the labels. If the data have labels already, a list of columns is enough,
for example `["age", "ecog"]`.

## Treat a numeric column as categorical

The ECOG score is stored as a number, but it is an ordered category. List its values in `levels` to
show counts and percentages:

```python
ts.summary(
    lung,
    {"age": "Age (years)", "ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
).stats("mean (sd)")
```

## Count a condition

`flags` adds one row for each condition: the label first, then the condition.

```python
ts.summary(
    lung,
    {"age": "Age (years)"},
    by="sex",
    flags={
        "65 or older": {"age": ">=65"},
        "65 or older, ECOG 2 or more": {"age": ">=65", "ecog": ">=2"},
    },
).stats("mean (sd)")
```

All types of conditions are described in [Select rows with
`where`](order.md#select-rows-with-where).

## Set the denominator

`percent_of` sets the denominator of the percentages. It matters when values are missing:

| Value | Denominator |
|---|---|
| `percent_of="known"`, the default | Subjects with a non-missing value |
| `percent_of="group"` | All subjects in the group |
| `percent_of="row"` | All subjects in the row, over all groups |

```python
ts.summary(
    lung,
    {"ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
    percent_of="row",
)
```

The row `Missing` counts the subjects without a value. Change its label with a text
of your own, for example `missing="Not known"`, or remove it with `missing=False`.

The STROBE guideline for observational studies asks for the number of participants with missing data for each
variable. `missing_column` shows it in a column of its own, in place of these rows:

```python
ts.summary(
    lung,
    {"age": "Age (years)", "ecog": "ECOG score", "weight_loss": "Weight loss"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
    missing_column=True,
).stats("mean (sd)")
```

## Repeat the rows for each category

`within` creates a section for each value of a column:

```python
births = pd.read_csv("data/births.csv")
ts.summary(
    births,
    {"birth_weight": "Birth weight (g)"},
    by="smokes",
    within="race",
    levels={"smokes": {"Smoker": "yes", "Not a smoker": "no"}},
).stats(["n", "mean (sd)"])
```

## Show the statistics in columns

```python
ts.summary(
    births, {"birth_weight": "Birth weight (g)"}, within="race", across="stats"
).stats(["n", "mean", "sd", "median", "min", "max"])
```

`across="levels"` shows the categories in columns. This suits a questionnaire in which all questions
have the same answers:

```python
answers = pd.DataFrame({
    "The leaflet was clear": ["Agree", "Agree", "Neutral", "Agree", "Disagree", "Agree"],
    "I would come again": ["Agree", "Neutral", "Neutral", "Agree", "Agree", "Disagree"],
})
order = ["Agree", "Neutral", "Disagree"]
ts.summary(answers, list(answers), across="levels", levels={c: order for c in answers})
```

## Frequencies and cumulative percentages

A frequency table shows how often each value occurs. It has up to four statistics:

| Statistic | Meaning |
|---|---|
| `n` | Number of subjects in the row |
| `%` | Percentage of subjects in the row |
| `cumulative n` | Number of subjects in the row and all rows above it |
| `cumulative %` | The same as a percentage. The last row is 100 |

```python
ecog = {"ecog": [0, 1, 2, 3]}
ts.summary(lung, {"ecog": "ECOG score"}, levels=ecog, across="stats").stats(
    categories=["n", "%", "cumulative n", "cumulative %"]
)
```

The third row shows that 99.6% of the patients have a score of 2 or less.

Subjects with a missing value are not included. `percent_of="group"` includes them in the denominator.

### Sort by frequency

Categories such as race or reason for discontinuation have no natural order. `sort="subjects"` starts
with the most frequent one, so the cumulative percentage shows how much the first rows cover.
`at_least` removes rare categories, and `others` combines them in one row:

```python
adsl = pd.read_csv("data/adsl.csv")
ts.summary(
    adsl,
    {"DCSREAS": "Reason for discontinuation"},
    across="stats",
    sort="subjects",
    at_least="4%",
    others="Other reasons",
).stats(categories=["n", "%", "cumulative n", "cumulative %"])
```

### Sum a numeric column

`sum_of` names a numeric column. Each row shows its sum and the percentage of the total sum, here for
the days on treatment:

```python
ts.summary(
    adsl,
    {"TRT01A": "Treatment"},
    sum_of="TRTDURD",
    sort="sum",
    across="stats",
    labels={"TRTDURD": "Days on treatment"},
).stats(categories=["n", "sum", "percent of sum"])
```

The cumulative statistics are also available in [`ts.crosstab`](../reference/crosstab.md) and
[`ts.over_time`](../reference/over_time.md), and in [`ts.counts`](../reference/counts.md) when
`highest` or `lowest` counts each subject once.

## Correlations between measurements

`ts.correlations` shows the correlation of each pair of numeric columns. The headings are the numbers of
the rows:

```python
ts.correlations(
    lung,
    {"age": "Age", "weight_loss": "Weight loss", "meal_calories": "Calories at meals"},
).stats("r (ci)")
```

The number of rows differs between the pairs if values are missing, and the note says so. More options
are in [`ts.correlations`](../reference/correlations.md).

## Analyze a weighted survey

In a survey, each respondent represents a different number of people in the population. This number, the
sampling weight, is a column of the data. With `weights`, all statistics are weighted:

```python
survey = pd.DataFrame({
    "region": ["North", "North", "North", "South", "South", "South"] * 5,
    "town": [1, 1, 2, 3, 3, 4, 5, 5, 6, 7, 7, 8] * 2 + [1, 1, 2, 3, 3, 4],
    "stands_for": [50, 50, 80, 500, 500, 420] * 5,
    "sleep": [7.5, 6.0, 8.0, 6.5, 7.0, 5.5, 8.0, 7.0, 6.5, 6.0, 7.5, 7.0] * 2
    + [7, 8, 6, 5, 6, 7],
    "smokes": ["no", "yes", "no", "no", "yes", "no", "no", "no", "yes", "no"] * 3,
})
ts.summary(
    survey,
    {"sleep": "Hours of sleep", "smokes": "Smokes"},
    weights="stands_for",
    strata="region",
    clusters="town",
).stats(["mean (ci)", "n_unweighted"], categories="n_unweighted (%) (ci)")
```

`strata` names the sampling strata and `clusters` the primary sampling units, here the towns. The
confidence intervals then account for the survey design. Do not filter the data before the call, because
the design needs all rows: use `where` instead.

## Parameters

All parameters: [`ts.summary`](../reference/summary.md) and
[`ts.correlations`](../reference/correlations.md).
