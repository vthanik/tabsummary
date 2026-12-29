{{signature}}

## See also

| | |
|---|---|
| [`plot.histogram`](histogram.md) | The shape in bars, with a normal curve |
| [`p_values`](../p_values.md) | Tests that need a normal shape, and tests that do not |
| [`model`](../model.md) | The model behind the residuals |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Two numbers against each other](../../guide/figures/two-numbers.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each value.

`value`
:   The column with the numbers. Often it is a change, or the residuals of a model. Each value is
    one point. The axis across shows where the value would lie if the shape were normal, counted in
    SDs from the mean.

`band`
:   `True` draws a band around the line. Each single point lies in it with 95% certainty if the
    shape is normal. With many points, some of them lie outside just by chance. Look for a bend, and
    not for one point outside.

    `False` draws only the line, with the mean and SD of each group.

`confidence`
:   How sure the band is, as a number between 0 and 1. `0.99` gives a wider band, so fewer points
    lie outside by chance. It has an effect only with `band=True`.

## Examples

`births` has one row for each of 189 births, `liver` one row for each patient of a trial in a liver
disease.

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
liver = pd.read_csv("data/liver.csv")
names = {
    "birth_weight": "Birth weight (g)",
    "bilirubin": "Bilirubin (mg/dL)",
    "smokes": "Smokes",
}
```

### Is the shape normal?

Each point is one child. If the shape is normal, the points lie near the line. Here they do. You can
leave out `value=`, as the next examples do.

```python
ts.plot.qq(births, value="birth_weight", labels=names)
```

Bilirubin is different. The points bend up at the right, because a few patients have very high
values.

```python
ts.plot.qq(liver, "bilirubin", labels=names)
```

### `band=True`: how far is too far?

Some distance from the line is normal, most of all at both ends. If the shape is normal, a point
lies inside the band 95 times out of 100.

```python
ts.plot.qq(births, "birth_weight", band=True, labels=names)
```

### `confidence=`: another band

A band of 99% is wider:

```python
ts.plot.qq(births, "birth_weight", band=True, confidence=0.99, labels=names)
```

### `y_axis=`: is the logarithm normal?

On a log axis the figure asks this question. The points of bilirubin come closer to the line, but
many still lie outside the band.

```python
ts.plot.qq(liver, "bilirubin", band=True, y_axis={"scale": "log"}, labels=names)
```

### `by=`: one line for each group

Each group has its own mean and SD, so each has its own line.

```python
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
ts.plot.qq(births, "birth_weight", by="smokes", levels=smokers, labels=names)
```

### `panels=`: a small figure for each value

```python
ts.plot.qq(births, "birth_weight", band=True, panels="race", labels=names)
```

### `symbols=` and `line_types=`: the look of each group

```python
ts.plot.qq(
    births,
    "birth_weight",
    by="smokes",
    levels=smokers,
    symbols={"No": "circle", "Yes": "triangle"},
    line_types={"No": "solid", "Yes": "dashed"},
    labels=names,
)
```

### The residuals of a model

A residual is the value minus what the model expects. In a linear model the residuals should have a
normal shape, not the values themselves. `fitted=True` keeps them.

```python
model = ts.model(
    births,
    kind="linear",
    value="birth_weight",
    predictors=["smokes", "mother_weight"],
    fitted=True,
)
residuals = model.tables["fitted"]
ts.plot.qq(residuals, "residual", band=True, labels={"residual": "Residual (g)"})
```

### When something is wrong

A log axis has no place for 0 or for a value below 0. Some patients gained weight:

```{.python .error}
lung = pd.read_csv("data/lung.csv")
ts.plot.qq(lung, "weight_loss", y_axis={"scale": "log"})
```

The band is made with `band=True`. A word that does not exist stops:

```{.python .error}
ts.plot.qq(births, "birth_weight", bands=True)
```
