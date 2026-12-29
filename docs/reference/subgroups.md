{{signature}}

## See also

| | |
|---|---|
| [`Result.compare`](compare.md) | The step before: which groups, and which effect |
| [`plot.forest`](plot/forest.md) | All parameters of the figure |
| [`model`](model.md) | Several columns in one model |
| [Look at parts of the people](../guide/compare.md#look-at-parts-of-the-people) | The guide to it |

## Parameters

`columns`
:   The columns that split the people into parts, for example sex. Each of their values becomes one
    line with the number of people, the effect and its interval. A first line has everybody.

    - One name: `.subgroups("SEX")`.
    - A list, `.subgroups(["SEX", "STAGE", "ECOG"])`: the lines of each column below its name, in
      your order.
    - A dictionary, `.subgroups({"SEX": "Sex", "ECOG": "ECOG score"})`: your column stands left, the
      heading that the table shows right. [Example](#your-own-headings).

    The names and the order of the values come from `levels=` where you made the table. For a
    column of numbers, such as the age, join the values there:
    `levels={"AGE": {"Below 65": "<65", "65 or older": ">=65"}}`. A column with more than 20 values
    stops. People with an empty value are only in the first line, and a note counts them.

    The column of the groups themselves, such as the treatment, cannot stand here.

`interaction`
:   Does the effect depend on the column? `True` adds one p-value for each column, in the column "p
    for interaction".

    - `True`: a small p-value says that the effect differs between the lines, for example between
      women and men.
    - `False`: no such p-value. You get this if you write nothing.

    Two lines with different p-values do not show that the effect differs. This test does. It is
    weak in small groups, so a large p-value does not prove that the effect is the same.

    The test fits the effect: a Cox model for a hazard ratio, a linear model for means. A note
    below the table names it. There is none for a median difference. With `strata=`, percents need
    the odds ratio.

## Examples

The data are a made-up cancer trial with the groups Chemotherapy and New drug.

```python
import pandas as pd
import tabular_summary as ts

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

### `columns`: one line for each value

`"Chemotherapy"` is the name of a group in these data. [Write the name of your own
group](compare.md#to-the-name-of-your-group).

First comes a table with one thing in it, here the percent of patients with a response. Then
`.compare()` says which groups and which effect. The last step repeats it in women and in men:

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

The heading of a column is its label in the data, or its name. A dictionary gives another one:

```python
compared.subgroups({"SEX": "Women and men", "ECOG": "How active (ECOG)"})
```

### `interaction=True`: does the effect depend on the column?

It adds one p-value for each column. A small one says that the effect differs between the lines.
Read one strong line with care: with many lines, one is strong by chance.

```python
compared.subgroups(["SEX", "STAGE", "ECOG"], interaction=True)
```

`interaction=False` is what you get without the word:

```python
compared.subgroups("STAGE", interaction=False)
```

### A column of numbers: make groups of it

Age has too many values for one line each. `levels=` joins them:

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

### Time to an event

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

### Numbers

The effect is the difference of the means:

```python
shrink = efficacy.summary({"BESTCHG": "Best change of the tumor (%)"}).stats(
    "mean (sd)"
)
shrink.compare("Chemotherapy").subgroups(["SEX", "STAGE"])
```

### Another effect

Every word of `.compare()` works, for example the difference of two percents:

```python
response.compare("Chemotherapy", "difference (ci)").subgroups(["SEX", "STAGE"])
```

### With strata or a model

The strata stay in every line. In the lines of the stage itself the stage is left out:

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

### A p-value for each line

Write `.p_values()` before this step:

```python
compared.p_values().subgroups(["SEX", "STAGE"])
```

### More than two groups

Each comparison gets its own column. `groups=` in `.compare()` keeps only one:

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
    adae, {"AEDECOD": "Term"}, where={"AEDECOD": "Pruritus", "TRTEMFL": "Y"}
)
itching.compare("Placebo").subgroups(["SEX", "AGEGR1"])
```

```python
itching.compare("Placebo", groups=["High Dose"]).subgroups(["SEX", "AGEGR1"])
```

### `.plot()`: the forest plot

```python
survival.subgroups(["SEX", "STAGE", "ECOG"], interaction=True).plot()
```

### The numbers of the figure

`.tables["subgroups"]` has every line, not rounded:

```python
lines = survival.subgroups(["SEX", "STAGE"]).tables["subgroups"]
lines[["label", "n_group", "events_group", "estimate", "conf_low", "conf_high"]]
```

### When something is wrong

It is the last step. Write the others before it:

```{.python .error}
compared.subgroups("SEX").p_values()
```

The column of the groups itself leaves nothing to compare:

```{.python .error}
compared.subgroups("TRT01P")
```

The table must compare one thing. This one has a line for each stage:

```{.python .error}
efficacy.summary("STAGE").compare("Chemotherapy").subgroups("SEX")
```
