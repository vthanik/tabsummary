{{signature}}

## See also

| | |
|---|---|
| [`plot.bland_altman`](bland_altman.md) | Agreement of two methods |
| [`model`](../model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject.

`score`
:   Column with the score that predicts the event, such as a laboratory value.

    - One column, for example `"bilirubin"`. With `by`, there is a curve for each group.
    - A list of columns, for example `["bilirubin", "copper"]`, with a curve for each. All curves use
      the subjects with all scores. For two scores, a note gives the DeLong test of the difference
      between the areas. For groups, use `panels` instead of `by`.

`event`
:   Condition that defines who has the event, for example `event={"outcome": "died"}`. Required, written
    as in `where`. All other subjects have no event. Subjects with an empty cell are excluded, so a
    column must also have a value for the subjects without the event. A value that does not occur in
    the data raises an error.

`event_when`
:   Direction of the score. With the wrong direction, the area is below 0.5 and a warning is raised.

    - `"high"`: high values indicate the event.
    - `"low"`: low values indicate the event.

    It applies to all scores of the figure.

`best_cut`
:   If `True`, marks the cutoff with the largest sum of sensitivity and specificity (Youden index)
    and shows it in the legend, for example `≥ 2`. The cutoff is chosen from these data, so it will
    perform worse in new data. It treats false positives and false negatives as equally serious.

`confidence`
:   Confidence level of the interval of the area, between 0 and 1. The method is DeLong.

`legend_numbers`
:   Results in the legend, beside the name of each curve.

    - `True`: all available results.
    - `False`: names only.
    - `"n"`, `"events"` or `"area"`, and with `best_cut=True` also `"best cut"`, `"sensitivity"` or
      `"specificity"`: only this result.
    - A list of these, for example `["n", "area"]`.
    - A Python format, for example `"{area:.3f} ({low:.3f} to {high:.3f})"`.
    - A dictionary with your own headings. Each value is the name of a result or a format.

## Examples

`liver` has one row for each of 312 subjects of a trial in a liver disease. The examples show
how well a baseline value predicts death during the study.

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

### One score

`event` defines the event. Each point of the curve is a possible cutoff. Its height is the
sensitivity, the percent of subjects with the event above the cutoff. The closer the curve is to
the upper left corner, the better the score. The area under the curve is 1 for a perfect score
and 0.5 for chance. `score` is the second parameter, so its name can be left out, as in the next
examples.

```python
ts.plot.roc(liver, score="bilirubin", event=died, labels=names)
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

### Two scores

Pass a list. Both curves use the same subjects, and the note compares the two areas.

```python
ts.plot.roc(liver, ["bilirubin", "copper"], event=died, labels=names)
```

### `event_when="low"`: low values indicate the event

The default is `"high"`: higher values indicate the event. For albumin, a **low** value
indicates a severe disease.

```python
ts.plot.roc(liver, "albumin", event=died, event_when="low")
```

All scores of a figure have the same direction. To compare albumin with bilirubin, turn its sign:

```python
liver["low_albumin"] = -liver["albumin"]
both = {"bilirubin": "Bilirubin", "low_albumin": "Low albumin"}
ts.plot.roc(liver, ["bilirubin", "low_albumin"], event=died, labels=both)
```

The note has the difference of the two areas. With three or more scores, there is no test.

### `best_cut=True`: mark the best cutoff

The symbol marks the cutoff with the largest sum of sensitivity and specificity. (Specificity is
the percent of subjects without the event below the cutoff.) The cutoff is chosen from these
data, so it will perform worse in new data.

```python
ts.plot.roc(liver, "bilirubin", event=died, best_cut=True, labels=names)
```

### `by=`: one line for each group

```python
ts.plot.roc(liver, "bilirubin", event=died, by="sex", labels=names)
```

### `confidence=`: the confidence level

```python
ts.plot.roc(liver, "bilirubin", event=died, confidence=0.9, labels=names)
```

### `panels=`: one panel for each value

```python
ts.plot.roc(
    liver, ["bilirubin", "copper"], event=died, panels="treatment", labels=names
)
```

### `line_types=` and `colors=`: the style of the lines

```python
ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event=died,
    labels=names,
    line_types={"Bilirubin": "solid", "Copper in the urine": "dotted"},
    colors={"Bilirubin": "#1b3f7a", "Copper in the urine": "#a84300"},
)
```

### `legend_numbers=`: statistics in the legend

`"area"` is the area under the curve with its confidence interval. The dictionary sets the
heading and the number of digits:

```python
ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event=died,
    legend_numbers={"Area (95% CI)": "{area:.2f} ({low:.2f}, {high:.2f})"},
    labels=names,
)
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

`event_when` has two possible values:

```{.python .error}
ts.plot.roc(liver, "albumin", event=died, event_when="below")
```
