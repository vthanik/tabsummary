{{signature}}

## See also

| | |
|---|---|
| [`over_time`](over_time.md) | Counts at each visit, not from one to another |
| [`summary`](summary.md) | One category in each group |
| [`describe`](describe.md) | One column alone, every value with its count |
| [`Result.p_values`](p_values.md) | Do the groups differ after the start? |
| [`plot.shift`](plot/shift.md) | The start and the highest value of each patient as a figure |
| [From one category to another](../guide/shift.md) | The guide to it |

## Parameters

`data`
:   The table with both categories, from pandas or Polars. Usually it has one row for each person.

    If a person has several rows, write `id=` and say which one counts: with `where=` for one visit,
    or with `highest=` or `lowest=` for the worst one. Without `id=` each row counts as another
    person.

`rows`
:   The column whose values stand below each other. In a laboratory shift this is the value at
    baseline.

    - A name, `rows="BNRIND"`: the text in the table is the label of the column, or its name.
    - A dictionary, `rows={"BNRIND": "Baseline"}`: the name in your data stands first, your text
      second.

    It is one column only, with texts or with numbers such as a stage.

`columns`
:   The column whose values stand beside each other. In a laboratory shift this is the value after
    baseline. You write it in the same way as `rows`: `columns={"ANRIND": "Week 8"}`. It must be
    another column than the one in `rows`.

`by`
:   The column that holds the groups, for example the treatment. Each group gets its own small
    table, with N in its heading. They stand side by side, or below each other with `place="below"`.

    - One name: `by="TRT01A"`.
    - Two names, `by=["TRT01A", "SEX"]`: two headings, the first one above the second.

    If you leave it out, there is one table with everybody, or the groups that you named in
    [`ts.subject_data`](subject_data.md).

`id`
:   The column that names the person. You need it in two cases:

    - One person has several rows. The table then counts people and not rows.
    - You use `out_of=`.

`out_of`
:   The table with all people, one row for each. Take it if `data` does not hold everybody, or does
    not know the group. N and the groups in `by=` come from this table. Both tables must have the
    column that you name in `id=`.

`within`
:   Repeats the table for each value of this column, with the value as a heading.

    - A column of this table: `within="PARAM"` makes a block for each laboratory test.
    - A column of the people: `within="SEX"` makes a block for women and one for men. 100% then
      counts only the people of the block.
    - A list makes blocks inside blocks.

    A person counts once in each block.

`where`
:   Which rows of `data` are used. The column stands first, then what must be true:

    - One value: `{"AVISIT": "Week 8"}`.
    - One of several values: `{"PARAMCD": ["ALT", "BILI"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"AVISITN": ">1"}`. Two rules together:
      `{"AVISITN": ">1, <4"}`.
    - An empty cell: `{"ANRIND": None}`.

    With two columns, both must be true. After `ts.subject_data`, a column of the people such as the
    sex does not belong here. Write it in the `where=` of `ts.subject_data`.

`levels`
:   The order and the names of values, for `rows`, `columns`, `by=` and `within=`. The name of the
    column stands first, then one of these:

    - A list gives the order: `{"ANRIND": ["LOW", "NORMAL", "HIGH"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}}`.
    - A list as the value joins values:
      `{"ANRIND": {"Not high": ["LOW", "NORMAL"], "High": "HIGH"}}`.

    A value that you name always prints, with 0 if nobody has it. A value that you do not name is
    left out, and a note counts it. If you write nothing, the order comes from the data, for texts
    often from A to Z: HIGH, LOW, NORMAL. So write it for each laboratory shift.

`highest`
:   For several rows of a person: count the one with the highest value of this column.

    - The column of `columns`: `highest="ANRIND"` takes the highest answer. The package must know
      what is high. For text write the order in `levels=`, from the lowest to the highest.
    - Another column, such as the number itself: `highest="AVAL"` takes the row with the highest
      result.

    With `within=` this is done in each block. Take the baseline out before, with `where=`, because
    it is a row of the person too. A note below the table says which value counts.

`lowest`
:   The same with the lowest value: `lowest="ANRIND"`. Take it if a low value is the dangerous one,
    such as for calcium. The order in `levels=` still goes from the lowest to the highest. You can
    write only one of `highest=` and `lowest=`.

`total`
:   The sums: one more line below, and one more column at the right.

    - `True`: both have the name "Total".
    - A text: your own name, `total="All mothers"`. Take it if one of your values is called "Total"
      already.
    - `False`: no sums.

    A sum counts what the table shows. A value that you leave out in `levels=` is not part of it.

    This is not a group with everybody, as in the other tables. For that, write `total=True` in
    `ts.subject_data`, or join all groups with `pool=`.

`percent_of`
:   Who counts as 100%. This changes the question that the table answers.

    - `"group"`: everybody in the group, also those without a value. This is the N in the heading,
      and the default.
    - `"known"`: everybody that the table shows. All cells of a group add up to 100%.
    - `"row"`: everybody of the group in the same line. Of those who were normal at baseline, how
      many are high now? The name of the column in `rows` means the same: `percent_of="BNRIND"`.
    - The column in `columns`, `percent_of="ANRIND"`: everybody below the same heading. Of those who
      are high now, how many were normal at baseline?
    - A column in `within=`, `percent_of="PARAM"`: everybody with a row in the same block, for
      example with this laboratory test.

    A note below the table says which one it is.

`missing`
:   Empty values get a line and a column of their own. They appear only if there are empty values.

    - A text is their name: `missing="Not known"`.
    - `False`: neither line nor column. A note below the table then counts the empty values. With
      `percent_of="known"` these people are then not part of the 100%.

    A person without any row in `data`, for example without this visit, is not in this line. Such
    people count only in N.

`place`
:   Where the groups of `by=` stand.

    - `"beside"`: side by side. Good for two or three groups with few values.
    - `"below"`: below each other, each with its name and N as a heading. The table is then narrow
      enough for an upright page.

`pool`
:   One more group that joins others: `pool={"Any dose": ["Low Dose", "High Dose"]}`. Your text
    stands first, then the groups as the table shows them. The single groups stay. Use `levels=` if
    you want the joined group only.

`labels`
:   The names of your columns as the reader sees them: `labels={"race": "Race of the mother"}`. One
    dictionary can serve all your tables, because each table takes only what it needs. A text in
    `rows` or `columns` wins over it.

    You do not need it if your table has labels already, in `data.attrs["labels"]`. [Where they come
    from](../guide/names.md).

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives a 90% interval. It has an
    effect only if the cells show an interval, for example with `.stats(categories="% (ci)")`.

## Examples

`births` is a published study of 189 births, one row for each mother. `adsl` and `adlb` are from a
public CDISC study: one row for each patient, and one for each patient, laboratory test and visit.

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
```

### `rows=` and `columns=`: two categories

Name the column whose values stand below each other, and the one whose values stand beside each
other:

```python
ts.crosstab(births, rows="smokes", columns="low_weight")
```

A dictionary gives your own text:

```python
ts.crosstab(
    births,
    rows={"smokes": "Smoked during pregnancy"},
    columns={"low_weight": "Low birth weight"},
)
```

### A laboratory shift

A shift table compares two times. `BNRIND` says if the value was low, normal or high at baseline,
and `ANRIND` says it at the visit:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
week_8 = adlb[(adlb["PARAMCD"] == "CREAT") & (adlb["AVISIT"] == "Week 8")]
safety.crosstab(
    week_8, rows={"BNRIND": "Baseline"}, columns={"ANRIND": "Creatinine, week 8"}
)
```

### `levels=`: order, names and joined values

The new name stands first, the value of your data second. A value that nobody has prints too:

```python
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": order, "ANRIND": order},
)
```

A list joins values:

```python
high_or_not = {"Not high": ["LOW", "NORMAL"], "High": "HIGH"}
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
)
```

### `where=`: only some rows

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "ALT, week 24"},
    where={"PARAMCD": "ALT", "AVISIT": "Week 24"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
)
```

### `highest=` and `lowest=`: one value of several visits

A patient has several visits, but counts once. `highest=` takes the highest value after baseline:

```python
later = adlb[adlb["AVISITN"] > 1]
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine after baseline"},
    where={"PARAMCD": "CREAT"},
    highest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

For calcium a low value is the worse one, so `lowest=` fits:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Calcium after baseline"},
    where={"PARAMCD": "CA"},
    lowest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

### `within=`: a block for each test

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Value after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "CREAT"]},
    highest="ANRIND",
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
)
```

### `total=`: the sums

`True` adds a line and a column with the name "Total":

```python
ts.crosstab(births, rows="race", columns="low_weight", total=True)
```

A text gives them your own name:

```python
ts.crosstab(births, rows="race", columns="low_weight", total="All mothers")
```

### `percent_of=`: what 100% is

Without it, or with `"group"`, 100% is everybody in the group, also those without a value:

```python
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    percent_of="group",
)
```

`"known"` takes everybody in the table, here those with a value at week 8:

```python
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    percent_of="known",
)
```

`"row"` takes everybody in the same line. Of the mothers who smoked, how many had a
child with a low weight?

```python
ts.crosstab(
    births, rows="smokes", columns="low_weight", percent_of="row", total=True
)
```

The column of the columns takes everybody below the same heading. Of the children with a low weight,
how many had a mother who smoked?

```python
ts.crosstab(
    births, rows="smokes", columns="low_weight", percent_of="low_weight", total=True
)
```

A column of `within=` takes everybody with a row in the block:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Value after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "CREAT"]},
    highest="ANRIND",
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    percent_of="PARAM",
)
```

### `missing=`: the line and the column of empty values

Three patients have no result for bilirubin at week 24. They get a column of their own, and you can
name it:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Bilirubin, week 24"},
    where={"PARAMCD": "BILI", "AVISIT": "Week 24"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    missing="Not known",
)
```

`missing=False` leaves it out, and a note says so:

```python
safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Bilirubin, week 24"},
    where={"PARAMCD": "BILI", "AVISIT": "Week 24"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    missing=False,
)
```

### `place=`: where the groups stand

Without it the groups stand `"beside"` each other. `"below"` makes a narrow table:

```python
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": order, "ANRIND": order},
    place="below",
)
```

### `by=`: the groups

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    by="smokes",
    levels={"smokes": {"Did not smoke": "no", "Smoked": "yes"}},
)
```

### `pool=`: one more group that joins others

```python
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": high_or_not, "ANRIND": high_or_not},
    pool={"Any dose": ["Low Dose", "High Dose"]},
)
```

### `id` and `out_of=`: without `ts.subject_data`

`id=` names the subject. `out_of=` is the table with all subjects, and the N of the headings comes
from it:

```python
ts.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    by="TRT01A",
    id="USUBJID",
    out_of=adsl,
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "BNRIND": high_or_not,
        "ANRIND": high_or_not,
    },
)
```

### `labels=`: names for your columns

```python
ts.crosstab(
    births,
    rows="race",
    columns="low_weight",
    labels={"race": "Race of the mother", "low_weight": "Low birth weight"},
)
```

### `.stats()` and `confidence=`: what stands in a cell

Only the count:

```python
ts.crosstab(births, rows="race", columns="low_weight").stats("n")
```

The percent with its 90% interval:

```python
ts.crosstab(
    births, rows="race", columns="low_weight", percent_of="row", confidence=0.90
).stats(categories="% (ci)")
```

All four numbers that PROC FREQ of SAS prints in each cell: the count, and its percent of the whole
table, of its line and of its column:

```python
ts.crosstab(births, rows="smokes", columns="low_weight", total=True).stats(
    ["n", "%", "row %", "column %"]
)
```

`row %` and `column %` always mean the line and the column. `percent_of=` changes only `%`.

### `.tables["cells"]`: the cells as a data frame

For a check of your own numbers, or to go on calculating. It has a line for each cell, without the
sums, and nothing is rounded:

```python
ts.crosstab(births, "smokes", "low_weight", percent_of="known").tables["cells"]
```

The numbers are those of `pandas.crosstab`, which needs four calls for them. An empty value is a line
or a column of its own and part of the 100%. With `missing=False` it is left out, as PROC FREQ of SAS
does.

`cumulative n` and `cumulative %` add up the lines of each column, from the top. For a percent that
ends at 100, the 100% must be the column:

```python
ts.crosstab(
    births, rows="race", columns="smokes", percent_of="smokes"
).stats(["n (%)", "cumulative n (cumulative %)"])
```

### `.p_values()`: do the groups differ?

The test compares the values after baseline between the groups. `strata=` compares only patients
with the same value at baseline:

```python
safety.crosstab(
    week_8,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Creatinine, week 8"},
    levels={"BNRIND": order, "ANRIND": order},
    place="below",
).p_values(strata=["BNRIND"])
```

### When something is wrong

A patient with several visits would stand in several cells. The message says how to choose one:

```{.python .error}
safety.crosstab(later, rows="BNRIND", columns="ANRIND", where={"PARAMCD": "CREAT"})
```

A word that `percent_of=` does not know:

```{.python .error}
ts.crosstab(births, rows="smokes", columns="low_weight", percent_of="column")
```
