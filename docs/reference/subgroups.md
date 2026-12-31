{{signature}}

## See also

| | |
|---|---|
| [`Result.compare`](compare.md) | Compare the groups: differences and ratios |
| [`plot.forest`](plot/forest.md) | Forest plot: estimates with their intervals |
| [`model`](model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Compare within subgroups](../guide/compare.md#compare-within-subgroups) | User guide |

## Parameters

`columns`
:   Columns that define the subgroups. Each value becomes a row with the number of subjects, the
    effect and its interval. The first row shows all subjects.

    - One column, for example `"SEX"`.
    - A list of columns, for example `["SEX", "STAGE", "ECOG"]`. The rows of each column are listed
      below its label.
    - A dictionary with your own labels, for example `{"SEX": "Sex", "ECOG": "ECOG score"}`.
      [Example](#your-own-headings).

    Order and names of the values come from `levels` when you make the table. A numeric column must be
    grouped there, for example `levels={"AGE": {"Below 65": "<65", "65 or older": ">=65"}}`. A column
    with more than 20 values raises an error, and so does the column in `by`. Subjects with a missing
    value count only in the first row, and a note counts them.

`interaction`
:   If `True`, adds the p-value of the interaction test for each column: does the effect differ
    between its values? A large p-value does not prove that the effect is the same, because the test
    has little power in small groups.

    The test [depends on the measure](#interactiontrue-test-the-interaction), and a note names it. It is
    not available for a median difference. With `strata`, percentages require the odds ratio.

## Examples

The data come from a simulated cancer trial with the groups Chemotherapy and New drug.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "SEX": {"Women": "F", "Men": "M"},
    },
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score", "AGE": "Age"},
)
```

### `columns`: one row for each value

In these data, one of the groups has the name `"Chemotherapy"`. Use [the name of your own reference
group](compare.md#to-choose-the-reference-group).

Start with a table that has a single result, here the percent of subjects with a response.
`.compare()` sets the reference group and the measure, and `.subgroups()` repeats the comparison
in women and men:

```python
response = efficacy.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
compared = response.compare("Chemotherapy", "odds ratio (ci)")
compared.subgroups("SEX")
```

### Several columns

```python
compared.subgroups(["SEX", "STAGE", "ECOG"])
```

### Your own headings

The heading of a column is its label in the data, or its name. A dictionary sets your own:

```python
compared.subgroups({"SEX": "Women and men", "ECOG": "How active (ECOG)"})
```

### `interaction=True`: test the interaction

`interaction=True` adds one p-value for each column. A small value indicates that the effect
differs between the subgroups. Interpret single subgroups with caution, because with many of
them one can differ by chance.

```python
compared.subgroups(["SEX", "STAGE", "ECOG"], interaction=True)
```

| Measure | Interaction test |
|---|---|
| Difference of percentages, risk ratio | Chi-square test of homogeneity, with inverse-variance weights |
| Odds ratio | Interaction in a logistic model |
| Hazard ratio | Interaction in a Cox model |
| Difference of means | Interaction in a linear model |

The same data can show an interaction for one measure and not for another, so name the measure in the
analysis plan. The difference of the percentages here gives other p-values than the odds ratio above:

```python
response.compare("Chemotherapy", "difference (ci)").subgroups(
    ["SEX", "STAGE", "ECOG"], interaction=True
)
```

If a group has no subjects in a subgroup, its cell shows `0/0` and the effect `NE`.

By default, the test is not shown:

```python
compared.subgroups("STAGE", interaction=False)
```

### A numeric column: group it with `levels`

A numeric column such as age has too many values. Group it with `levels`:

```python
by_age = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "AGE": {"Below 65": "<65", "65 or older": ">=65"},
    },
    labels={"AGE": "Age (years)"},
)
by_age.summary(flags={"Response": {"BOR": ["CR", "PR"]}}).compare(
    "Chemotherapy", "odds ratio (ci)"
).subgroups("AGE")
```

### Time-to-event tables

The effect is the hazard ratio:

```python
survival = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
).compare("Chemotherapy")
survival.subgroups(["SEX", "STAGE", "ECOG"], interaction=True)
```

### Numeric outcomes

The effect is the difference of the means:

```python
shrink = efficacy.summary({"BESTCHG": "Best change in tumor size (%)"}).stats(
    "mean (sd)"
)
shrink.compare("Chemotherapy").subgroups(["SEX", "STAGE"])
```

### Choose the measure

All parameters of `.compare()` apply, for example the measure:

```python
response.compare("Chemotherapy", "difference (ci)").subgroups(["SEX", "STAGE"])
```

### Stratified and adjusted effects

The strata apply to all rows. In the rows of the stage itself, the stage is not used as a
stratum:

```python
response.compare("Chemotherapy", "odds ratio (ci)", strata=["STAGE"]).subgroups(
    ["SEX", "STAGE"]
)
```

```python
survival_model = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
).compare("Chemotherapy", adjust=["AGE", "STAGE"])
survival_model.subgroups(["SEX", "STAGE"])
```

### A p-value for each row

Call `.p_values()` before `.subgroups()`:

```python
compared.p_values().subgroups(["SEX", "STAGE"])
```

### More than two groups

Each comparison has its own column. `groups` in `.compare()` selects one:

```python
pilot = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    pilot,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"SEX": "Sex", "AGEGR1": "Age group"},
)
itching = safety.counts(
    adae, {"AEDECOD": "Preferred term"}, where={"AEDECOD": "Pruritus", "TRTEMFL": "Y"}
)
itching.compare("Placebo").subgroups(["SEX", "AGEGR1"])
```

```python
itching.compare("Placebo", groups=["High Dose"]).subgroups(["SEX", "AGEGR1"])
```

### `.plot()`: the forest plot

The [forest plot](plot/forest.md) has the rows and the texts of the table. A larger square stands for
more subjects:

```python
figure = survival.subgroups(["SEX", "STAGE", "ECOG"], interaction=True).plot(
    favors=("New drug better", "Chemotherapy better")
)
figure
```

An arrow marks an interval that goes on beyond the limits of the axis:

```python
figure.x_axis(limits=(0.2, 2)).text_columns("estimate", "p for interaction")
```

### Get the numbers

`.tables["subgroups"]` contains all rows, not rounded:

```python
lines = survival.subgroups(["SEX", "STAGE"]).tables["subgroups"]
lines[["label", "n_group", "events_group", "estimate", "conf_low", "conf_high"]]
```

### Errors

`.compare()` and `.p_values()` go before `.subgroups()`. Steps for the layout, such as `.precision()` and
`.texts()`, are also possible after it:

```{.python .error}
compared.subgroups("SEX").p_values()
```

The table must have a single result. This one has a row for each stage:

```{.python .error}
efficacy.summary("STAGE").compare("Chemotherapy").subgroups("SEX")
```
