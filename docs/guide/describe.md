# Describe groups

`ts.summary` answers one question: what do these groups look like? It makes the first table of
an article, and the demographics of a trial. You need one row for each person.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
ts.summary(lung, {"age": "Age (years)", "ecog": "ECOG score"}, by="sex")
```

The names in the dictionary are for the reader. If your data have labels, a plain list is
enough: `["age", "ecog"]`.

## Treat a number as a category

The ECOG score is a number, but a mean of it says little. Write its values in `levels=`, and it
becomes a category:

```python
ts.summary(
    lung,
    {"age": "Age (years)", "ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
).stats("mean (sd)")
```

## Count a condition

`flags=` adds a line for each condition. Your text stands first, then what must be true:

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

The rules that you can write are on the page about
[picking rows](order.md#pick-rows-with-where).

## Say what 100% is

Some values are missing in nearly every study. `percent_of=` says if they belong to the 100%:

| You write | 100% is |
|---|---|
| `percent_of="known"`, or nothing | Everybody with a value |
| `percent_of="group"` | Everybody in the group |
| `percent_of="row"` | Everybody in the line, over all groups |

```python
ts.summary(
    lung,
    {"ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
    percent_of="row",
)
```

The line "Missing" counts those without a value. Give it another name with
`missing="Not known"`, or hide it with `missing=False`.

## Make a block for each value

`within=` repeats the rows for each value of a column:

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

## Put the statistics beside each other

```python
ts.summary(
    births, {"birth_weight": "Birth weight (g)"}, within="race", across="stats"
).stats(["n", "mean", "sd", "median", "min", "max"])
```

`across="levels"` puts the values of a category beside each other. That fits a questionnaire,
where every question has the same answers:

```python
answers = pd.DataFrame({
    "The leaflet was clear": ["Agree", "Agree", "Neutral", "Agree", "Disagree", "Agree"],
    "I would come again": ["Agree", "Neutral", "Neutral", "Agree", "Agree", "Disagree"],
})
order = ["Agree", "Neutral", "Disagree"]
ts.summary(answers, list(answers), across="levels", levels={c: order for c in answers})
```

## Take a first look at new data

`ts.describe` needs only the data. It gives one line for each column: how many values there are, how
many are missing, the mean and the median of a number, and the most frequent values of a text:

```python
ts.describe(births)
```

`sort="missing"` puts the column with the most empty cells first, and `at_least=1` shows only the
columns that have one:

```python
ts.describe(lung, sort="missing", at_least=1)
```

[All words of `ts.describe`](../reference/describe.md)

## Count one column quickly

Write one name instead of a list, and `ts.describe` shows this column in full:

```python
ts.describe(births, "race")
```

```python
ts.describe(births, "birth_weight")
```

To check numbers that somebody else calculated, take the data frame behind it. Nothing is rounded
there:

```python
ts.describe(births, "race").tables["value counts"]
```

Two columns against each other are a cross table. Its data frame has the count of each cell, and the
percent of the whole table, of the line and of the column:

```python
ts.crosstab(births, "race", "smokes", percent_of="known").tables["cells"]
```

### What is counted

| You want to count | You write |
|---|---|
| The rows with a value | `ts.describe`, the word `n` |
| The empty cells | `ts.describe`, the word `missing` |
| How many distinct values there are | `ts.describe`, the word `distinct` |
| People, each person once | [`ts.counts`](../reference/counts.md), the word `n` |
| Events, every row | [`ts.counts`](../reference/counts.md), the word `events` |

## Frequencies and cumulative percent

A frequency table says how often each value occurs. PROC FREQ of SAS prints four numbers for it.
Here each of them is a word in the cell:

| Word | What it counts |
|---|---|
| `n` | The people in this line |
| `%` | Their percent |
| `cumulative n` | The people in this line and in all lines above it |
| `cumulative %` | The same as a percent. The last line is 100 |

```python
ecog = {"ecog": [0, 1, 2, 3]}
ts.summary(lung, {"ecog": "ECOG score"}, levels=ecog, across="stats").stats(
    categories=["n", "%", "cumulative n", "cumulative %"]
)
```

Read the third line like this: 99.6% of the patients have a score of 2 or less.

A patient without a value is outside, as in SAS. `percent_of="group"` counts these patients in, which
is the option `MISSING` of PROC FREQ.

### The most frequent first

Races and reasons have no order of their own. `sort="subjects"` puts the most frequent first, so the
cumulative percent says how much the first lines cover. `at_least=` leaves out the rare lines, and
`others=` joins them into one line:

```python
adsl = pd.read_csv("data/adsl.csv")
ts.summary(
    adsl,
    {"DCSREAS": "Reason to stop"},
    across="stats",
    sort="subjects",
    at_least="4%",
    others="Another reason",
).stats(categories=["n", "%", "cumulative n", "cumulative %"])
```

### Add up an amount

`sum_of=` names a column of numbers. Each line then shows its sum, and its part of the whole sum.
Here the days on treatment:

```python
ts.summary(
    adsl, {"TRT01A": "Treatment"}, sum_of="TRTDURD", sort="sum", across="stats"
).stats(categories=["n", "sum", "percent of sum"])
```

The cumulative words also work with [`ts.crosstab`](../reference/crosstab.md),
[`ts.over_time`](../reference/over_time.md), and with [`ts.counts`](../reference/counts.md) if
`highest=` or `lowest=` counts each person once.

## Weigh the answers of a survey

In a survey, one person can stand for 50 others and another for 500. A column of the data says how
many. Name it in `weights=`, and all numbers are weighted:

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

`strata=` names the parts from which people were drawn separately, and `clusters=` what was drawn
first, here the towns. Both make the intervals right. Do not cut the data before the call: use
`where=`.

## Parameters

All words are on [the reference page](../reference/summary.md).
