# Relationship between two variables

Figures for correlation, agreement between two methods, dose-response, diagnostic accuracy and normality.

```python
import pandas as pd
import tabsummary as ts
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

## Scatter plot

=== "pandas"

    ```python
    births = pd.read_csv("data/births.csv")
    births["mother_kg"] = births["mother_weight"] * 0.4536
    ```

=== "Polars"

    ```python
    births = pl.read_csv("data/births.csv")
    births = births.with_columns(mother_kg=pl.col("mother_weight") * 0.4536)
    ```

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    fit="linear",
    levels={"smokes": {"No": "no", "Yes": "yes"}},
    labels={
        "smokes": "Smokes",
        "mother_kg": "Weight of the mother (kg)",
        "birth_weight": "Birth weight (g)",
    },
)
```

`fit="loess"` draws a smooth curve instead of a straight line. `correlation="spearman"` gives the rank
correlation, and `log="xy"` uses logarithms on both axes. To choose the results below the plot, use
[`.add_stats()`](../../reference/figure/legend-and-texts.md#add_stats). More examples: [`ts.plot.scatter`](../../reference/plot/scatter.md#examples).

## Agreement: Bland-Altman plot

Each point is one person: the difference between the two devices against their mean. About 95% of the
differences are expected between the outer lines, the limits of agreement. The data of these 15 people are
simulated.

```python
pressure = pd.DataFrame(
    {
        "arm": [118, 125, 131, 142, 109, 156, 138, 122, 147, 133, 128, 115, 161, 139, 120],
        "wrist": [121, 122, 137, 145, 108, 165, 141, 121, 155, 134, 133, 113, 169, 146, 119],
    }
)

ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    labels={"wrist": "Wrist (mmHg)", "arm": "Arm (mmHg)"},
)
```

## Dose-response curve

Sixty guinea pigs received vitamin C at one of three doses, as orange juice or as pure vitamin C:

```python
teeth = pd.read_csv("data/teeth.csv")
ts.plot.dose_response(
    teeth,
    "length",
    x="dose",
    by="given_as",
    labels={"dose": "Dose (mg/day)", "length": "Length of odontoblasts"},
).add_points(y="length", alpha=0.4, markersize=3)
```

The large symbols are the means with their 95% confidence intervals. `.add_points()` adds the single animals.

With three doses or more, `fit="emax"` fits an Emax model, a curve that levels off at high doses. If the
data do not show a plateau, no curve is drawn and a footnote says so. `.x_axis(scale="log")` spreads out low
doses. For percentages, use
`event` instead of a variable with values, for example `event={"AVALC": "Y"}`.

## Diagnostic accuracy: ROC curve

Which blood or urine value best identifies the patients who died, among 312 patients with a liver disease?
The area under the curve (AUC) is 1 for perfect discrimination and 0.5 for no discrimination:

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event={"outcome": "died"},
    labels={"bilirubin": "Bilirubin", "copper": "Copper in the urine"},
)
```

If **low** values indicate the event, as with albumin, use `event_when="low"`. `best_cut=True` marks the
cut-off that performs best in these data. It usually performs less well in new data.

## Normality: Q-Q plot

Points close to the line indicate a normal distribution. The bilirubin values curve upward on the right,
because a few patients have very high values:

```python
bilirubin = {"bilirubin": "Bilirubin (mg/dL)"}
ts.plot.qq(liver, "bilirubin", labels=bilirubin).bands()
```

`log=True` checks the logarithms. They are closer to the line, but many are still outside the band:

```python
ts.plot.qq(liver, "bilirubin", log=True, labels=bilirubin).bands()
```

## Parameters

All parameters: [`ts.plot.scatter`](../../reference/plot/scatter.md), [`ts.plot.pairs`](../../reference/plot/pairs.md), [`ts.plot.bland_altman`](../../reference/plot/bland_altman.md), [`ts.plot.dose_response`](../../reference/plot/dose_response.md), [`ts.plot.roc`](../../reference/plot/roc.md), [`ts.plot.qq`](../../reference/plot/qq.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
