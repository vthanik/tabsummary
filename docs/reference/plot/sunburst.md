{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | A table of the same, which counts each patient once |
| [`plot.bars`](bars.md) | Bars are easier to compare than parts of a ring |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table to divide, from pandas or Polars. **Every row counts once.** If a patient has several
    rows, the figure counts rows and not patients. Pick the rows with `where=`.

`rings`
:   Two or three columns, the inner ring first: `rings=["AEBODSYS", "AEDECOD"]`. Each part of the
    inner ring is divided by the next column. So the first column is the larger class, and the last
    one the detail.

    The inner ring shows up to 8 parts with a color. The smaller ones are joined to "Other". Empty
    cells are the part "Not recorded".

`smallest`
:   Parts that are smaller than this share of the whole are joined to "Other", because their names
    would not fit. It is a number from 0 to 0.5: `smallest=0.02` is 2% of all rows.

    - If you leave it out, it is 1% with two rings, and 2% with three.
    - `smallest=0` joins nothing in the outer rings.

    A note says how many parts were joined. One small part alone keeps its name.

`unit`
:   The word for what a row is, `unit="events"`. It stands below the number in the middle, and in
    the notes. It changes no number.

    If you leave it out, the word is "subjects" if each patient has one row, and "rows" if not.

## Examples

The data are from a public CDISC study. `adae` has one row for each adverse event, with the class of
the event (`AEBODSYS`) and its name (`AEDECOD`). `cancer` has one row for each patient of a made-up
cancer trial.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
cancer = pd.read_csv("data/cancer_adsl.csv")
```

### `rings=`: two rings

The inner ring divides the whole, and the outer ring divides each part again. With one row for each
patient, the parts are patients:

```python
ts.plot.sunburst(
    cancer,
    rings=["STAGE", "BOR"],
    id="USUBJID",
    levels={"STAGE": {"Stage III": "III", "Stage IV": "IV"}},
)
```

### `unit=`: what a row is

In `adae` a patient can have many rows. Every row counts, so these are events and not patients. Say
it with `unit=`, and it stands in the middle:

```python
skin = {
    "AEBODSYS": ["Skin and subcutaneous tissue disorders", "Eye disorders"],
    "TRTEMFL": "Y",
}
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], where=skin, unit="events")
```

### `rings=`: three rings

The names of the last ring stand outside, and those of the second ring inside:

```python
ts.plot.sunburst(
    cancer,
    ["TRT01P", "STAGE", "BOR"],
    id="USUBJID",
    levels={"STAGE": {"Stage III": "III", "Stage IV": "IV"}},
)
```

### `smallest=`: join the small parts

Parts below this share of the whole are joined to "Other". `0.02` is 2%. Without it the border is 1%
with two rings, and 2% with three:

```python
ts.plot.sunburst(
    adae,
    ["AEBODSYS", "AEDECOD"],
    where={"TRTEMFL": "Y"},
    unit="events",
    smallest=0.02,
)
```

`smallest=0` shows all parts, here for the adverse events of the skin and the eyes. The first part
begins at the top, but if many names crowd there, the rings are turned:

```python
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], where=skin, unit="events", smallest=0)
```

### `by=`: a page for each group

The colors mean the same on all pages:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
safety.plot.sunburst(
    adae,
    ["AEBODSYS", "AEDECOD"],
    where={"TRTEMFL": "Y"},
    unit="events",
    smallest=0.03,
)
```

### `levels=`, `labels=`, `colors=`: order, names and colors

The largest part comes first, and `levels=` gives another order. A text in `labels=` for the inner
ring is the title of the legend. A color belongs to a part of the inner ring, and the outer ring
gets a lighter one:

```python
ts.plot.sunburst(
    cancer,
    ["TRT01P", "BOR"],
    id="USUBJID",
    levels={
        "TRT01P": ["New drug", "Chemotherapy"],
        "BOR": {
            "Response": ["CR", "PR"],
            "Stable": "SD",
            "Growing": "PD",
            "Not known": "NE",
        },
    },
    labels={"TRT01P": "Treatment"},
    colors={"New drug": "#1b7f5a", "Chemotherapy": "#8a8f99"},
)
```

[All words that figures share](index.md#words-of-all-figures)

### The numbers of the parts

`percent` is the share of the whole:

```python
figure = ts.plot.sunburst(cancer, ["STAGE", "BOR"], id="USUBJID")
figure.numbers.head(5)
```

### When something is wrong

One column has nothing to divide:

```{.python .error}
ts.plot.sunburst(adae, "AEBODSYS")
```

`smallest=` is a share and not a percent:

```{.python .error}
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], smallest=2)
```
