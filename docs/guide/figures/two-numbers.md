# Two numbers against each other

Does one number go with another? Do two devices agree? How well does a blood test find the ill?

```python
import pandas as pd
import tabular_summary as ts
```

## Scatter plot

```python
births = pd.read_csv("data/births.csv")
births["mother_kg"] = births["mother_weight"] * 0.4536

ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    line=True,
    levels={"smokes": {"No": "no", "Yes": "yes"}},
    labels={"smokes": "Smokes"},
    x_axis={"label": "Weight of the mother (kg)"},
    y_axis={"label": "Birth weight (g)"},
)
```

`line="smooth"` follows the points and draws no straight line. `correlation="spearman"` takes ranks.

## Do two devices agree?

Each point is one person: the difference of the two devices against their mean. The outer lines hold
95% of all differences. These 15 people are made up.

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
    labels={"wrist": "Wrist", "arm": "Arm"},
    x_axis={"label": "Mean of both devices (mmHg)"},
    y_axis={"label": "Wrist minus arm (mmHg)"},
)
```

## More dose, more effect?

60 guinea pigs got vitamin C, in one of three doses, as juice or as pure vitamin:

```python
teeth = pd.read_csv("data/teeth.csv")
ts.plot.dose_response(
    teeth,
    "length",
    dose="dose",
    by="given_as",
    subjects=True,
    labels={"given_as": "Given as"},
    x_axis={"label": "Dose (mg a day)"},
    y_axis={"label": "Length of the tooth cells"},
)
```

With three doses or more, `fit="emax"` draws a curve that levels off. If the
doses do not show where it does, no curve is drawn and a note says so. For percents, write
`event={"AVALC": "Y"}` and leave the column with the numbers out.

## How well does a test find the ill?

312 patients with a liver disease. Which value tells best who died during the study?
Look at the area under the curve: 1 is perfect, and 0.5 is no better than a coin.

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event={"outcome": "died"},
    labels={"bilirubin": "Bilirubin", "copper": "Copper in the urine"},
)
```

If a **low** value speaks for the event, as with albumin, write `event_when="low"`. `best_cut=True`
marks the best cut for these data. It will do worse in new data.

## Is the shape normal?

If it is, the points lie near the line. Bilirubin bends up at the right: a few patients have very high
values.

```python
ts.plot.qq(liver, "bilirubin", band=True, y_axis={"label": "Bilirubin (mg/dL)"})
```

On a log axis the values come closer to the line, but many still lie outside the band:

```python
ts.plot.qq(
    liver,
    "bilirubin",
    band=True,
    y_axis={"label": "Bilirubin (mg/dL)", "scale": "log"},
)
```

## Parameters

Every parameter with its default: [`ts.plot.scatter`](../../reference/plot/scatter.md), [`ts.plot.bland_altman`](../../reference/plot/bland_altman.md), [`ts.plot.dose_response`](../../reference/plot/dose_response.md), [`ts.plot.roc`](../../reference/plot/roc.md), [`ts.plot.qq`](../../reference/plot/qq.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
