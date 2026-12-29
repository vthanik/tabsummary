{{signature}}

## See also

| | |
|---|---|
| [`plot.histogram`](histogram.md) | Distribution of a numeric column |
| [`p_values`](../p_values.md) | Add p-values |
| [`model`](../model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Relationship between two variables](../../guide/figures/two-numbers.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each value.

`value`
:   Numeric column, often a change or the residuals of a model. The horizontal axis shows the
    expected value of a normal distribution, in SDs from the mean.

`band`
:   If `True`, draws a pointwise confidence band around the line. If the data are normal, a few of
    many points still lie outside. Look for a systematic bend, not for single points.

`confidence`
:   Confidence level of the band, between 0 and 1. It applies only to `band=True`.

## Examples

`births` has one row for each of 189 births, and `liver` one row for each subject of a trial in
a liver disease.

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

### Check for a normal distribution

Each point is a child. The points of a normal distribution lie close to the line, as they do
here. `value` is the second parameter, so its name can be left out, as in the next examples.

```python
ts.plot.qq(births, value="birth_weight", labels=names)
```

For bilirubin, the points curve upwards on the right, because a few subjects have very high
values.

```python
ts.plot.qq(liver, "bilirubin", labels=names)
```

### `band=True`: a confidence band

Some deviation from the line is expected, mostly at the ends. For a normal distribution, each
point lies inside the band with a probability of 95%.

```python
ts.plot.qq(births, "birth_weight", band=True, labels=names)
```

### `confidence=`: the confidence level

A 99% band is wider:

```python
ts.plot.qq(births, "birth_weight", band=True, confidence=0.99, labels=names)
```

### `y_axis=`: check for a log-normal distribution

A log axis shows whether the logarithms are normally distributed. The points of bilirubin are
closer to the line, but many are still outside the band.

```python
ts.plot.qq(liver, "bilirubin", band=True, y_axis={"scale": "log"}, labels=names)
```

### `by=`: one line for each group

Each group has its own mean and SD, and so its own line.

```python
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
ts.plot.qq(births, "birth_weight", by="smokes", levels=smokers, labels=names)
```

### `panels=`: one panel for each value

```python
ts.plot.qq(births, "birth_weight", band=True, panels="race", labels=names)
```

### `symbols=` and `line_types=`: the style of the groups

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

A residual is the observed value minus the value predicted by the model. A linear model assumes
that the residuals are normally distributed, not the values. `fitted=True` keeps the residuals.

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

### Errors

A log axis requires values above 0. The change in weight is negative for some subjects:

```{.python .error}
lung = pd.read_csv("data/lung.csv")
ts.plot.qq(lung, "weight_loss", y_axis={"scale": "log"})
```

The band is drawn with `band=True`. A parameter that does not exist:

```{.python .error}
ts.plot.qq(births, "birth_weight", bands=True)
```
