{{signature}}

## See also

| | |
|---|---|
| [`counts`](../counts.md) | Number of subjects with an event |
| [`plot.bars`](bars.md) | Percent of subjects in each category, as bars |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parameters

`data`
:   Data frame to divide. **Every row counts once**, so a subject with several rows counts several
    times. Select rows with `where`.

`rings`
:   Two or three columns, from the innermost to the outermost ring, for example `rings=["AEBODSYS",
    "AEDECOD"]`. The first is the broadest category. The inner ring shows up to 8 categories; the
    others are combined into `Other`. Empty cells are shown as `Not recorded`.

`smallest`
:   Share of the whole below which segments are combined into `Other`, from 0 to 0.5:
    `smallest=0.02` is 2%. Default: 1% for two rings, 2% for three. `0` combines nothing in the
    outer rings, but the inner ring still shows at most 8 categories and `Other`. A note gives the number of combined segments.

`unit`
:   What a row represents, as a word of your own, for example `unit="events"`. The word is shown in
    the center and in the notes. Default: `subjects` if each subject has one row, otherwise `rows`.

## Examples

The data come from a public CDISC study. `adae` has one row for each adverse event, with its
system organ class (`AEBODSYS`) and its name (`AEDECOD`). `cancer` is a simulated cancer trial
with one row for each subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
cancer = pd.read_csv("data/cancer_adsl.csv")
```

### `rings=`: two rings

The outer ring divides each part of the inner ring. With one row for each subject, the parts are
numbers of subjects:

```python
ts.plot.sunburst(
    cancer,
    rings=["STAGE", "BOR"],
    id="USUBJID",
    levels={"STAGE": {"Stage III": "III", "Stage IV": "IV"}},
)
```

### `unit=`: the unit of analysis

In `adae`, a subject can have several rows. Every row is counted, so the numbers are events, not
subjects. `unit` sets the text in the center accordingly:

```python
skin = {
    "AEBODSYS": ["Skin and subcutaneous tissue disorders", "Eye disorders"],
    "TRTEMFL": "Y",
}
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], where=skin, unit="events")
```

### `rings=`: three rings

In a figure with three rings, the names of the outer ring are outside, and those of the second
ring inside:

```python
ts.plot.sunburst(
    cancer,
    ["TRT01P", "STAGE", "BOR"],
    id="USUBJID",
    levels={"STAGE": {"Stage III": "III", "Stage IV": "IV"}},
)
```

### `smallest=`: combine small parts

Smaller parts are combined as `Other`. `0.02` is 2%. The default is 1% with two rings and 2%
with three:

```python
ts.plot.sunburst(
    adae,
    ["AEBODSYS", "AEDECOD"],
    where={"TRTEMFL": "Y"},
    unit="events",
    smallest=0.02,
)
```

`smallest=0` shows all parts, here for the adverse events of the skin and the eyes. The first
part starts at the top unless many names overlap there:

```python
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], where=skin, unit="events", smallest=0)
```

### `by=`: a page for each group

The colors are the same on all pages:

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

By default, the largest part comes first. `levels` sets another order. The label of the inner
column is the title of the legend. Colors are set for the inner ring, and the outer ring uses
lighter ones:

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

[Shared parameters of all figures](index.md#shared-parameters)

### Get the numbers

The column `percent` is the percent of the whole:

```python
figure = ts.plot.sunburst(cancer, ["STAGE", "BOR"], id="USUBJID")
figure.numbers.head(5)
```

### Errors

The figure requires at least two columns:

```{.python .error}
ts.plot.sunburst(adae, "AEBODSYS")
```

`smallest` is a proportion, not a percent:

```{.python .error}
ts.plot.sunburst(adae, ["AEBODSYS", "AEDECOD"], smallest=2)
```
