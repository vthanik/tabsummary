{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose the statistics |
| [`Result.show_n`](show_n.md) | Change or hide the numbers of subjects |
| [`texts` in a figure](plot/index.md#shared-parameters) | Replace the texts of a figure |
| [Order, labels and combined groups](../guide/order.md) | User guide |

## Parameters

`texts`
:   Dictionary with the text to replace and the new text, for example `{"Mean (SD)": "Average (SD)"}`.

    - The text changes everywhere in the table. To change it in one place only, write the label above it
      and `>`: `{"Smoker > Yes": "Current"}`. [Example](#change-a-text-in-one-place-only).
    - A complete text, such as the row label `"n"`, is replaced only where it is the whole text. The
      `n` in `Sex, n (%)` does not change.
    - The name of a group also changes where a heading or a note repeats it: `{"Placebo": "Control"}` makes
      `minus Placebo` into `minus Control`.
    - A part of longer texts, such as `"Odds ratio"`, is replaced everywhere, also in headings and
      notes.
    - Numbers in the cells never change: `{"1": "Mild"}` changes the label `1`, not a count of 1. A word in a
      cell, such as `reference`, changes. For `NE`, use [`no_value`](stats.md) of `.stats()`.
    - For the number of subjects in the headings, use [`.show_n("(N={n})")`](show_n.md).
    - `{n}` in the new text for a group is its number of subjects, for example
      `{"Placebo": "Placebo (N = {n})"}`. Use it for the upper heading of subgroups.
      [Example](#show-n-above-subgroups).
    - An empty string or `None` removes a note.
    - `\n` starts a new line.

    A text that is not in the table raises an error that suggests the closest one. With
    `ts.subject_data(...).texts()` it does not, because the dictionary applies to many tables.

`decimal_mark`
:   `","` prints `12,5` in place of `12.5`. An interval becomes `1,2; 3,4`, so that nobody reads four
    numbers. [Example](#numbers-with-a-decimal-comma).

    - It changes every number that the package prints: in the cells, in the notes, and in labels such as
      `P2,5; P97,5` or `97,5% CI`.
    - Texts from your data, such as a dose of `0.5 mg`, stay as they are, and so do the texts that you write
      in `texts`. If your own function in `.stats()` returns a text, its numbers get the comma.
    - A figure made from the table gets the comma too. `decimal_mark="."` in the figure changes all its numbers
      back.
    - `.frame` has the printed texts, with the comma. The numbers in `.numbers` do not change.
    - `ts.subject_data(...).texts(decimal_mark=",")` does it for all tables and figures of a study.

## Examples

The data come from a public CDISC study, with one row for each subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)", "SEX": "Sex"},
)
```

### Change row labels and headings

```python
safety.summary(["AGE", "SEX"]).texts(
    {
        "Mean (SD)": "Average (SD)",
        "F": "Female",
        "M": "Male",
    }
)
```

### Change a text in one place only

Two questions with the answers Yes and No have the same row labels. The first table changes `Yes` in both
places:

```python
visits = pd.DataFrame(
    {
        "group": ["Early", "Late"] * 4,
        "smoker": ["Yes", "No", "No", "Yes", "No", "No", "Yes", "No"],
        "asthma": ["No", "Yes", "No", "No", "Yes", "No", "Yes", "Yes"],
    }
)
answers = ts.summary(visits, {"smoker": "Smoker", "asthma": "Asthma"}, by="group")
answers.texts({"Yes": "Reported"})
```

With the label above it, only that place changes:

```python
answers.texts({"Smoker > Yes": "Current smoker", "Smoker > No": "Never or former"})
```

Write the labels as they are printed. `, n (%)` can be left out. If a path fits several places, all of them
change, and a longer path picks one, for example `"Women > Smoker > Yes"`. A path is for rows: a note or a
column heading has none.

If you know the names before you make the table, `levels` does the same for one column and also sets the
order. There the new name stands first, then the value of the data:

```python
ts.summary(
    visits,
    {"smoker": "Smoker", "asthma": "Asthma"},
    by="group",
    levels={"smoker": {"Current smoker": "Yes", "Never or former": "No"}},
)
```

### Numbers with a decimal comma

Many languages, such as French, German and Spanish, write 12,5:

```python
safety.summary(["AGE", "SEX"]).p_values().texts({"Mean (SD)": "Mittelwert (SD)"}, decimal_mark=",")
```

### Name the codes of a column

The ECOG score has the codes 0 to 3. The counts of the table do not change. For a new order too, use
`levels` when you make the table:

```python
lung = pd.read_csv("data/lung.csv")
ts.summary(
    lung, {"ecog": "ECOG score"}, by="sex", levels={"ecog": [0, 1, 2, 3]}
).texts({"2": "2 (in bed less than half the day)", "3": "3 (mostly in bed)"})
```

### Show N above subgroups

With two columns in `by`, N stands in the lower heading, below each subgroup. `{n}` also writes it into the
upper heading:

```python
both = safety.summary("AGE", by=["TRT01A", "SEX"]).stats("mean (sd)")
both.texts(
    {
        "Placebo": "Placebo (N = {n})",
        "Low Dose": "Low Dose (N = {n})",
        "High Dose": "High Dose (N = {n})",
    }
)
```

### Change text in a cell

The table of a model shows `reference` beside the reference category:

```python
model = safety.model(
    kind="logistic",
    event={"EOSSTT": "DISCONTINUED"},
    predictors=["AGE", "TRT01A"],
    reference={"TRT01A": "Placebo"},
)
model.texts({"reference": "Ref.", "Odds ratio": "OR"})
```

### Change or remove a note

The key must be the complete note. `.notes` lists the notes of the table:

```python
table = safety.summary("AGE").stats("mean (ci)")
for note in table.notes:
    print(note)
```

```python
table.texts({"95% CI for means: t interval.": "CI = confidence interval."})
```

```python
table.texts({"95% CI for means: t interval.": ""})
```

To remove all notes, give each of them no new text:

```python
table.texts(dict.fromkeys(table.notes))
```

### Apply it to all tables of a study

```python
study = safety.texts({"Mean (SD)": "Average (SD)", "Median": "Middle value"})
study.summary("AGE")
```

!!! tip "Use it as the last step"
    `.texts()` replaces the texts as they are at this point. A later method can change them again.

### Errors

```{.python .error}
model.texts({"refrence": "Ref."})
```

```{.python .error}
answers.texts({"Smokers > Yes": "Current smoker"})
```
