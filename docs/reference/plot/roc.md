{{signature}}

## See also

| | |
|---|---|
| [`plot.bland_altman`](bland_altman.md) | Do two methods measure the same? |
| [`model`](../model.md) | Several values together, with odds ratios |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Two numbers against each other](../../guide/figures/two-numbers.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each person.

`score`
:   The column with the number that shall tell who has the event, such as a blood value.

    - One column: `"bilirubin"`. With `by=` you get one line for each group.
    - A list of columns, `["bilirubin", "copper"]`: one line for each. All lines come from the same
      people, so a person without one of the values is left out. With exactly two columns, a note
      also tests if the two areas differ (DeLong). `by=` needs one score. For groups, write
      `panels=` here.

`event`
:   Who has the event, such as an illness. You always need it. Write the column first and then the
    value: `event={"outcome": "died"}`. The conditions are those of
    [`where=`](../summary.md#parameters). Everybody else counts as "no event". An empty cell means
    "not known", and this person is left out. If nobody in your data has this value, you get an
    error that shows the values that there are.

`event_when`
:   Which side of the score speaks for the event.

    - `"high"`: people with the event have high values.
    - `"low"`: people with the event have low values.

    If you take the wrong side, the line lies below the dashed line and the area is below 0.5. A
    warning then tells you.

`best_cut`
:   `True` marks one point on each line and writes the cut in the legend, for example `≥ 2`. It is
    the cut with the largest sum of sensitivity and specificity (Youden). Sensitivity is the percent
    of people with the event that the cut finds. Specificity is the percent of people without the
    event that it leaves alone.

    The cut is chosen from these data, so it will do worse with new people. It also takes both kinds
    of mistakes as equally bad.

`confidence`
:   How sure the interval of the area is, as a number between 0 and 1. `0.90` gives a shorter one.
    The method is DeLong.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers=["n", "area"]`. The words are `"n"`,
      `"events"` (how many had the event) and `"area"` (the area under the line, with its interval).
      With `best_cut=True` there are also `"best cut"`, `"sensitivity"` and `"specificity"`.
    - A text with your digits: `"{area:.3f} ({low:.3f} to {high:.3f})"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

## Examples

`liver` has one row for each of 312 patients of a trial in a liver disease. Which value at the start
tells best who died during the study?

```python
import pandas as pd
import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")
names = {
    "bilirubin": "Bilirubin",
    "copper": "Copper in the urine",
    "sex": "Sex",
}
died = {"outcome": "died"}
```

### One score

`event=` says who had the event. Every point of the line is one possible cut. Its height is the
sensitivity: how many of the patients with the event the test finds. A line that goes near the upper
left corner is good. The area under it is 1 for a perfect test and 0.5 for a coin. You can leave out
`score=`, as the next examples do.

```python
ts.plot.roc(liver, score="bilirubin", event=died, labels=names)
```

### Two scores

Give a list. Both lines use the same patients. The note compares the two areas.

```python
ts.plot.roc(liver, ["bilirubin", "copper"], event=died, labels=names)
```

### `event_when="low"`: a low value is bad

`"high"` is what you get if you write nothing. Albumin is the other way round: a **low** value
speaks for a severe disease.

```python
ts.plot.roc(liver, "albumin", event=died, event_when="low")
```

### `best_cut=True`: mark one cut

The symbol marks the cut with the largest sensitivity and specificity together. (Specificity: how
many of the patients without the event the test leaves alone.) This cut was chosen from these data,
so it will do worse in new ones.

```python
ts.plot.roc(liver, "bilirubin", event=died, best_cut=True, labels=names)
```

### `by=`: one line for each group

```python
ts.plot.roc(liver, "bilirubin", event=died, by="sex", labels=names)
```

### `confidence=`: another interval

```python
ts.plot.roc(liver, "bilirubin", event=died, confidence=0.9, labels=names)
```

### `panels=`: a small figure for each value

```python
ts.plot.roc(
    liver, ["bilirubin", "copper"], event=died, panels="treatment", labels=names
)
```

### `line_types=` and `colors=`: the look of each line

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

### `legend_numbers=`: what stands beside the names

`"area"` is the area under the line, with its interval. You choose the digits, and the heading:

```python
ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event=died,
    legend_numbers={"Area (95% CI)": "{area:.2f} ({low:.2f}, {high:.2f})"},
    labels=names,
)
```

### When something is wrong

Without `event=` nobody knows who had the event:

```{.python .error}
ts.plot.roc(liver, "bilirubin")
```

The column has another word for the event. The message shows the right ones:

```{.python .error}
ts.plot.roc(liver, "bilirubin", event={"outcome": "dead"})
```

Several scores and groups are too many lines for one plot:

```{.python .error}
ts.plot.roc(liver, ["bilirubin", "copper"], event=died, by="sex")
```

`event_when=` knows two words:

```{.python .error}
ts.plot.roc(liver, "albumin", event=died, event_when="below")
```
