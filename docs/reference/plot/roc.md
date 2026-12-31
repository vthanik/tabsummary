{{signature}}

## See also

| | |
|---|---|
| [`plot.bland_altman`](bland_altman.md) | Agreement of two methods |
| [`stat.roc`](../stat/diagnostic-tests.md#roc) | The area, its interval and every cutoff as numbers |
| [`model`](../model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject.

`score`
:   Column with the score that predicts the event, such as a laboratory value. It must be numeric.

    - One column, for example `score="bilirubin"`. With `by`, there is a curve for each group.
    - A list of columns, for example `["bilirubin", "copper"]`, with a curve for each. All curves use
      the subjects who have every score. For two scores, the figure also prints the difference between
      the areas and its p-value. For groups, use `panels` instead of `by`.

`event`
:   Condition that defines the event, for example `event={"outcome": "died"}`. Required, written
    as in [`where`](index.md#shared-parameters). All other subjects have no event. Subjects with an empty
    cell are excluded, and a note counts them.

`event_when`
:   Direction of the score. If the area is below 0.5, a warning says that the direction may be wrong.

    - `"high"`: high scores indicate the event. The default.
    - `"low"`: low scores indicate the event.

    It applies to all scores of the figure.

`best_cut`
:   If `True`, marks the cutoff with the largest sum of sensitivity and specificity (Youden index), and
    prints it with its sensitivity and specificity, for example `≥ 2`. The cutoff is chosen from these
    data, so it will perform worse in new data. It treats false positives and false negatives as equally
    serious.

`id`
:   Column that identifies the subject. The figure then checks that each subject has one row in each
    plot.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to the areas and
    to their difference. The method is DeLong. Default: 0.95.

## Examples

`liver` has one row for each of 312 subjects of a trial in a liver disease. The examples show
how well a value at baseline predicts death during the study.

```python
import pandas as pd
import tabsummary as ts

liver = pd.read_csv("data/liver.csv")
names = {
    "bilirubin": "Bilirubin",
    "copper": "Copper in the urine",
    "sex": "Sex",
}
died = {"outcome": "died"}
```

### `score=` and `event=`: one curve

`score` is the column with the values, and `event` states which value means that the event occurred.
`score` is the second parameter, so its name can be left out, as in the next examples:

```python
ts.plot.roc(liver, score="bilirubin", event=died, labels=names)
```

Each point of the curve is a possible cutoff. Its height is the sensitivity: the proportion of subjects
with the event who are at or above the cutoff. The closer the curve is to the upper left corner, the better
the score. The area under the curve is 1 for a perfect score and 0.5 for chance.

### Several scores

Pass a list. All curves use the same subjects:

```python
both = ts.plot.roc(liver, ["bilirubin", "copper"], event=died, labels=names)
both
```

For two scores, the line below the areas is the first area minus the second, with the p-value of the DeLong
test. With three or more scores, there is no test.

### `.stats()`: which results are printed

Possible names are `"n"`, `"events"` and `"area"`, with two scores also `"difference"`, and with
`best_cut=True` also `"best cut"`, `"sensitivity"` and `"specificity"`. A dictionary sets your own heading,
and `loc` puts the results into a corner of the plot:

```python
both.stats({"area": "AUC (95% CI)"}, loc="lower right")
```

`plot.results` has all of them, not rounded:

```python
both.results
```

### `event_when="low"`: low scores indicate the event

A **low** albumin value indicates a severe disease:

```python
ts.plot.roc(liver, "albumin", event=died, event_when="low")
```

All scores of a figure have the same direction. To compare albumin with bilirubin, change the sign of one
of them:

```python
liver["low_albumin"] = -liver["albumin"]
ts.plot.roc(
    liver,
    ["bilirubin", "low_albumin"],
    event=died,
    labels={"bilirubin": "Bilirubin", "low_albumin": "Low albumin"},
)
```

### `best_cut=True`: the best cutoff

The symbol marks the cutoff with the largest sum of sensitivity and specificity. Specificity is the
proportion of subjects without the event who are below the cutoff:

```python
ts.plot.roc(liver, "bilirubin", event=died, best_cut=True, labels=names)
```

`plot.numbers` has a row for every cutoff, so you can look up another one, here all with a sensitivity of at
least 0.9:

```python
cutoffs = ts.plot.roc(liver, "bilirubin", event=died).numbers
cutoffs[cutoffs["sensitivity"] >= 0.9].head()
```

### `by=`: one curve for each group

```python
ts.plot.roc(liver, "bilirubin", event=died, by="sex", labels=names)
```

`total` adds a curve for all subjects:

```python
ts.plot.roc(
    liver, "bilirubin", event=died, by="sex", total="All patients", labels=names
)
```

### `panels=`: one plot for each value

Each plot has its own areas and its own comparison of the two scores:

```python
ts.plot.roc(
    liver, ["bilirubin", "copper"], event=died, panels="treatment", labels=names
)
```

### `where=`: some of the subjects

```python
ts.plot.roc(
    liver, "copper", event=died, where={"stage": [3, 4]}, labels=names
).title("Subjects with stage 3 or 4")
```

### `confidence=`: the confidence level

```python
ts.plot.roc(liver, "bilirubin", event=died, confidence=0.9, labels=names)
```

### `.group()` and `.lines()`: colors and line types

```python
both.group("Bilirubin", color="black").group(
    "Copper in the urine", color="black", linestyle="dashed"
)
```

### `.legend()`: a legend instead of the names at the curves

```python
both.legend("bottom").lines(linewidth=2.5).reflines(linestyle="dotted")
```

### An event column that is only filled for some subjects

`complication` is empty for the subjects without the event. They would all be excluded, and the
area would be `NE`, not estimable. Fill the empty cells first:

```python
example = liver.copy()
example["complication"] = example["outcome"].where(example["outcome"] == "died")
example["complication"] = example["complication"].fillna("none")
ts.plot.roc(example, "bilirubin", event={"complication": "died"}, labels=names)
```

### Errors

`event` is required:

```{.python .error}
ts.plot.roc(liver, "bilirubin")
```

A value that is not in the column. The message lists the values in the data:

```{.python .error}
ts.plot.roc(liver, "bilirubin", event={"outcome": "dead"})
```

Several scores and several groups cannot be combined:

```{.python .error}
ts.plot.roc(liver, ["bilirubin", "copper"], event=died, by="sex")
```

The best cutoff must be asked for:

```{.python .error}
ts.plot.roc(liver, "bilirubin", event=died).stats("best cut")
```
