{{signature}}

There are two ways to start a table. Both take the same words:

- `ts.table(data, id=...)` if everything is in one data frame.
- `safety.table(...)` if a study has several data frames. `safety` is the result of
  [`ts.subject_data`](subject_data.md), which says once who is counted. The table then needs no `id`.

`table` says what stands where. The rows come from the steps behind it, such as
[`.add_count()`](table/add_count.md). Each step returns a table and leaves the one before it as it was.

## See also

| | |
|---|---|
| [`subject_data`](subject_data.md) | Say once who is counted, for all tables of a study |
| [`Table.add_count`](table/add_count.md), [`Table.add_summary`](table/add_summary.md) | Add rows |
| [`concat`](concat.md) | Put small tables below each other |
| [`Table.add_comparison`](table/add_comparison.md) | Add differences, ratios and p-values |
| [Titles, borders and files](table/look.md) | Titles, footnotes, borders, page size, saving |
| [Cross tables and shift tables](../guide/shift.md) | User guide |

## Parameters

`data`
:   Data frame of pandas or Polars.

    - In `ts.table`: the data of the table, for example `ts.table(adsl, id="USUBJID")`.
    - In `safety.table`: the records that you count, such as adverse events or visits, for example
      `safety.table(adae)`. They are joined with the subjects through `id`, and need no variable with the
      treatment. Subjects without a record still count in N. A subject who is only in the records raises an
      error, because the treatment is unknown.
    - Left out in `safety.table()`: the table is about the subject data themselves, for example the age.
    - Left out in `ts.table()`: a table of [finished numbers](table/add_numbers.md).

`id`
:   Who a row is. Needed in `ts.table` if you give data.

    - The variable with the subject, for example `id="USUBJID"`. A subject may have several rows and counts
      once in each cell. N is the number of subjects in `data`. Adverse events hold only the subjects with an event,
      so start with [`ts.subject_data`](subject_data.md) for the percentage of all subjects.
    - `ts.ROW` if each row is one person, for example `id=ts.ROW`.

    `safety.table` has no `id`: it is in `ts.subject_data`. To count events and not subjects, write `id` in the
    [step](table/add_count.md#id-percentages-of-the-events).

`where`
:   Uses only these records, for example `where={"TRTEMFL": "Y"}`. N in the column labels does not change: to count
    other subjects in N, write `where` in [`ts.subject_data`](subject_data.md). `safety.table` therefore stops if
    the variable belongs to the subjects, such as the sex. For the rows of one step, write `where` in
    [this step](table/add_count.md#where-use-only-some-records).

    - The variable has one value, for example `{"AVISIT": "Week 8"}`.
    - It has one of several values, for example `{"PARAMCD": ["ALT", "BILI"]}`.
    - A comparison with `>`, `>=`, `<` or `<=`, for example `{"AVISITN": ">1"}`. A comma joins two of them:
      `{"AGE": ">=65, <75"}`. The limit can stand in
      [another variable of the same data](../guide/order.md#limits-that-stand-in-the-data), for example
      `{"AVAL": ">3*ANRHI"}`.
    - There is a value, `{"ASTDY": "not missing"}`, or there is none, `{"ASTDY": None}`.
    - Any value except one, or an empty cell, for example `{"AESEV": "!=MILD"}`.
    - A date: `{"ASTDT": "2013-06-15"}` is the whole day and `{"ASTDT": "2013-06"}` the whole month.
      [More on dates and times](../guide/order.md#select-dates-and-times).

    With several variables, all conditions must be true. [All conditions](../guide/order.md#select-rows-with-where).

`columns`
:   What stands beside each other.

    - One variable, for example `columns="TRT01A"`: a column for each treatment.
    - A list, the outer one first, for example `columns=["TRT01A", "SEX"]`: women and men inside each
      treatment. The last ones may come from the records, for example `["TRT01A", "ANRIND"]`.
    - `ts.STATS`: the statistics stand beside each other, for example
      `columns=["TRT01A", ts.STATS]`.
    - `ts.VARIABLES`: the numeric variables stand beside each other, for example value and change.
    - `False`: one column with all subjects.

    Default: the variable `by` of `ts.subject_data`, or one column with all subjects if there is no `by` or if it
    stands in `sections` or `pages`.

`sections`
:   Variables with a label for each value above its rows, for example `sections="PARAM"`, or
    `sections=["PARAM", "AVISIT"]` for the visits inside each test. Default: no sections.

    A subject counts once in each section. A variable of the subjects also works, for example `sections="SEX"`. N
    is then written beside each label, because it differs from section to section.

`subgroups`
:   Variables of the subjects, for example `subgroups=["SEX", "AGEGR1"]`. The rows stand first for all subjects
    and then again for each value, with its own N. Default: no subgroups.

    A variable of the records, such as the visit, belongs in `sections`.

`pages`
:   Variables with a page for each value, for example `pages="PARAM"`. Two variables give a page for each
    combination. Default: one page.

    If the variable belongs to the subjects, for example `pages="SEX"`, N in the column labels is that of the page.

`total`
:   Adds a column with all subjects of the treatments in the table.

    - `True`: the label is "Total".
    - A text: your own label, for example `total="All subjects"`.

    For a column with some of the treatments, use `levels`, for example
    `{"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}`.

`percent_of`
:   What 100 % is. The step `add_count` can write it again for its own rows.

    - `ts.N`: all subjects of the column, as in its label. Someone without a value stays in the 100 %.
    - `ts.NON_MISSING`: the subjects with a value, so that the rows of a variable add up to 100 %.
      In a row with a condition, `rows={"Severe": {"AESEV": "SEVERE"}}`, it is the subjects with a value in each
      variable of the condition.
    - `ts.WITH_RECORD`: the subjects with a record in this column and section, for example with a value at this
      visit. If a step has a `where`, only records that meet it count here. A condition in `rows` does not change who is
      100 %.
    - `ts.ROW`: the total of the row over all columns. If a second variable stands beside the treatment, as in a shift
      table, it is the total within each treatment: of those who were normal at baseline, how many are high later?
    - A variable, for example `percent_of="ANRIND"`: the subjects with the same value of it. For a variable of the
      subjects, such as the sex, these are all of them, also those without a record. For any other variable, only
      records that meet the `where` of a step count, as with `ts.WITH_RECORD`. One exception: in
      `add_count("AEDECOD", where={"AESER": "Y"}, percent_of="AEDECOD")` the variable is the row itself. All subjects
      with this event are 100 %, and `where` says who of them is counted. With `inside="AEBODSYS"`, the row of a class
      has all subjects with an event of this class as 100 %.

    If it is not `ts.N`, a note below the table names it.

`per_subject`
:   Chooses one value for each subject who has several, for example the worst grade.

    - `{"ATOXGR": "highest"}` or `"lowest"` for a number.
    - A list for a text, the lowest value first, for example
      `{"AESEV": ["MILD", "MODERATE", "SEVERE"]}`. The last one that a subject has wins, so write the worst last.
      `None` in the list is a missing value, and it counts at the place where it stands. Without `None`, a missing
      value is used only if the subject has no other one, and a note says how many subjects have both.
      The list can also hold all classes that `levels` gives the variable. With
      [limits that stand in the data](../guide/order.md#limits-that-stand-in-the-data), this takes the highest class,
      and `"highest"` takes the highest value.
    - `{"AESEV": "each"}`: a subject counts in each of its values, so the rows can add up to more than N.

    The choice is made anew in each place of the table: with `add_count("AESEV", inside="AEDECOD")`, once for each
    term. `where` always comes first, in the table and in a step. In `rows`, a condition on another variable
    comes first too. Only a condition in `rows` on the chosen variable itself comes after the choice:
    `rows={"The worst event is mild": {"AESEV": "MILD"}}`. So `{"AVISITN": "highest"}` with the row
    `{"AVAL": "<3.6"}` finds the last low value, and not whether the last value is low. For that, keep only the
    last visit in your data. Without `per_subject`, a table stops with an error if a subject has several numeric
    grades, stands in several columns, or has several values for a mean. A text such as the severity then counts in each of its
    rows, and a note says so.

    A step can have its own [`per_subject`](table/add_count.md#per_subject-one-value-for-each-subject).

`count_stats`
:   The statistics of every [`add_count`](table/add_count.md) of this table, for example
    `count_stats="n (%) [events]"`. So you write them once, and not in each step. A step with its own `stats` uses only
    these: they replace the common ones and are not added to them. Default: `count_stats` of `ts.subject_data`, or
    `"n (%)"`. A dictionary gives a variable its own, as in `stats` of a step: `{"SEX": "n"}`.

`summary_stats`
:   The statistics of every [`add_summary`](table/add_summary.md) of this table, for example
    `summary_stats=["n", "mean (sd)"]`. A step with its own `stats` uses only these. Default: `summary_stats` of
    `ts.subject_data`, or n, mean (SD), median, and min, max. A dictionary gives a variable
    [its own statistics](#summary_stats-the-same-statistics-in-all-summaries), by its name or with a star.

    There are two words because `n` means two things: the number of subjects in a count, and the number of values in a
    summary.

`levels`
:   Order, names and classes of the values of a variable.

    - A list sets the order, for example `{"AVISIT": ["Baseline", "Week 8", "Week 24"]}`.
    - The name of another variable sorts by it, for example `{"AVISIT": "AVISITN"}`.
    - A dictionary also renames, the printed text first, for example `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list on the right combines values, for example `{"ATOXGR": {"Grade 3-4": [3, 4]}}`.
    - A comparison makes classes of a number, for example
      `{"AGE": {"Below 65": "<65", "65 or more": ">=65"}}`. All conditions of `where` work here, also
      [a limit from the data](../guide/order.md#limits-that-stand-in-the-data), `{"AVAL": {"High": ">1*ANRHI"}}`.
      In a variable of dates, `{"June": "2013-06"}` is the whole month.
    - A list can have a class behind its values, for example
      `{"TRT01A": ["Placebo", "Low Dose", "High Dose", {"Any dose": "!=Placebo"}]}`. A subject then counts in the
      column of its dose and in "Any dose".
    - A star in the name of the variable stands for any letters, for example `{"LB*": ["LOW", "NORMAL", "HIGH"]}` for
      every variable that starts with `LB`. The exact name comes before a pattern. Two patterns that disagree about a
      variable stop, and a pattern that no variable fits too. It also stops at a variable that has none of the listed
      values: name the variables, or write a longer pattern.
    - `None` stands for a missing value, for example `{"SEX": ["F", "M", None]}`. By default, missing values have a
      row "Missing" at the end.

    A value that you list is always shown, with 0 if nobody has it. One that you do not list is excluded, and a
    note counts it. The note also names a value that only a class around others holds: with
    `{"DOSE": {"Placebo": "Placebo", "5 mg": "5 mg", "Any dose": "!=Placebo"}}` these are the subjects on another
    dose. By default, the order [comes from the data](../guide/order.md#set-the-order-of-the-values).

`labels`
:   Texts for your variables, for example `{"AGE": "Age (years)"}`. Names that the table does not use are ignored,
    so one dictionary works for all tables. `label` in a step replaces the text in this step. Default: the labels of the
    data frame, or the names of the variables.
    [Labels of a SAS file](../guide/subjects.md#use-the-labels-of-a-sas-file).

`missing`
:   Values that stand for a missing one, always with their variable, for example `{"AGE": [999], "LB*": [-9]}`. A star
    stands for any letters. The values become empty before every `where` reads the data, also in the `data` of a step,
    and a note says how many they are. In a variable with dates and times, `"2099-01-01"` is the whole day, as in
    `where`. Your data frame stays as it is.

    One list for all variables stops, because -9 can be a real change in another variable. Codes of the subjects stand
    in [`ts.subject_data`](subject_data.md#missing-values-that-stand-for-a-missing-one).

`weight`
:   Only in `ts.table`, with `id=ts.ROW`. The variable that says how many persons a row stands for, for example
    `weight="count"`. [Each row counts as often as it says](#weight-data-that-are-counted-already), so N, a mean and a
    confidence interval are those of all persons. Without it, each row counts once.

    Only whole numbers from 0. A value that only rows with 0 have keeps its row, with 0. Weights
    of a survey, such as 1.7, stop, because they change the standard errors too.
    The rows can stand for at most 5,000,000 persons. For more, calculate the numbers yourself and print them with
    [`.add_numbers()`](table/add_numbers.md).

## Examples

The data come from a public CDISC study: `adsl` has one row for each subject, `adae` one for each adverse
event, and `adlb` one for each laboratory test and visit.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
```

### `data`: one data frame

The first word is the data frame. `id` says who a row is, and `columns` what stands beside each other:

```python
ts.table(adsl, id="USUBJID", columns="TRT01A").add_summary("AGE").add_count("SEX")
```

### `id`: the variable with the subject

A subject with several rows counts once. `adae` has 1,191 adverse events, and N is the number of subjects who have one:

```python
ts.table(adae, id="USUBJID").add_count("AESEV")
```

If each row is one person and no variable says who, write `id=ts.ROW`:

```python
penguins = pd.read_csv("data/penguins.csv")
ts.table(penguins, id=ts.ROW, columns="species").add_summary("body_mass")
```

### Several data frames

Give the subjects once with [`ts.subject_data`](subject_data.md). Every table then knows N and the treatment, also for
the adverse events:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.table(adae).add_count(rows="Any adverse event").add_count("AESEV", stats="events")
```

### `where=`: use only some records

`adlb` has all laboratory tests and visits. This table uses only one test at one visit. N in the column labels stays the
same, and `n` counts the subjects with this value:

```python
(
    safety.table(adlb, where={"PARAMCD": "ALT", "AVISIT": "Week 24"})
    .add_summary("AVAL", stats=["n", "mean (sd)"])
)
```

### `columns=`: beside each other

In a list, the outer column comes first:

```python
safety.table(columns=["TRT01A", "SEX"]).add_summary("AGE", stats=["n", "mean (sd)"])
```

`ts.STATS` puts the statistics beside each other. The treatments are then rows, here through `sections`:

```python
(
    safety.table(columns=ts.STATS, sections="TRT01A").add_summary(
        "AGE", "WEIGHTBL", stats=["n", "mean", "sd", "median", "min, max"]
    )
)
```

`ts.VARIABLES` puts the numeric variables beside each other, for example the value and its change:

```python
(
    safety.table(
        adlb,
        columns=["TRT01A", ts.VARIABLES],
        sections="AVISIT",
        where={"PARAMCD": "ALT"},
        levels={"AVISIT": "AVISITN"},
        labels={"AVAL": "Value", "CHG": "Change"},
    ).add_summary("AVAL", "CHG", stats="mean (sd)")
)
```

`False` leaves the treatment out:

```python
safety.table(columns=False).add_count("RACE")
```

### `sections=`: a label for each value

Two variables: the visits stand inside each laboratory test.

```python
(
    safety.table(
        adlb,
        sections=["PARAM", "AVISIT"],
        where={"PARAMCD": ["ALT", "BILI"]},
        levels={"AVISIT": "AVISITN"},
    ).add_summary("AVAL", stats=["n", "mean (sd)"])
)
```

### `subgroups=`: all subjects, then each subgroup

The rows stand first for all subjects, then for the women and for the men:

```python
(
    safety.table(
        subgroups="SEX",
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"SEX": "Sex"},
    ).add_summary("AGE", stats="mean (sd)")
)
```

### `pages=`: a page for each value

Each laboratory test has a page of its own, with the same rows:

```{.python .pages}
(
    safety.table(
        adlb,
        pages="PARAM",
        sections="AVISIT",
        where={"PARAMCD": ["ALT", "BILI"]},
        levels={"AVISIT": "AVISITN"},
    )
    .add_summary("CHG", stats=["n", "mean (sd)"])
    .title("Change from baseline", "{PARAM}")
)
```

`{PARAM}` in a title is the value of the page.

### `total=`: a column with all subjects

The text is the label of the column. With `total=True` it is "Total":

```python
safety.table(total="All subjects").add_count("SEX")
```

### `percent_of=`: what 100 % is

The liver value at the last visit. By default, 100 % is N, so subjects without this visit count too:

```python
last = {"PARAMCD": "ALT", "AVISIT": "Week 24"}
order = {"ANRIND": ["LOW", "NORMAL", "HIGH"]}
safety.table(adlb, where=last, levels=order).add_count("ANRIND")
```

With `ts.WITH_RECORD`, only subjects with a value at this visit count:

```python
(
    safety.table(adlb, where=last, levels=order, percent_of=ts.WITH_RECORD)
    .add_count("ANRIND", stats="n/N (%)")
)
```

A step can have its own 100 % and print it with `n/N (%)`. With `ts.STATS` in `columns`, each statistic has a column.
`n/N (%)` is a different statistic from `n (%)`, so each step has its own column here:

```python
(
    safety.table(columns=["TRT01A", ts.STATS])
    .add_count("EOSSTT", label="Status")
    .add_count(
        "DCSREAS", label="Reason", percent_of=ts.NON_MISSING, stats="n/N (%)", top=3
    )
)
```

With `stats="n (%)"` in both steps, all numbers stand in one column, and only the note says that the 100 % differs.

### `per_subject=`: one value for each subject

A subject with several adverse events counts once, with the most severe one:

```python
(
    safety.table(adae, per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]})
    .add_count("AESEV")
)
```

If your analysis plan counts a missing severity as severe, put `None` last, and into the class:

```python
(
    safety.table(
        adae,
        per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE", None]},
        levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": ["SEVERE", None]}},
    ).add_count("AESEV")
)
```

With `"each"`, a subject with a mild and a severe event counts in both rows, so the percentages add up to more
than 100 %:

```python
safety.table(adae, per_subject={"AESEV": "each"}).add_count("AESEV")
```

### `count_stats=`: the same statistics in all counts

Both steps print subjects and events. The statistics stand only once, in the table:

```python
(
    safety.table(adae, count_stats="n (%) [events]")
    .add_count(rows="Any adverse event")
    .add_count("AESEV")
)
```

`stats` in a step replaces them for this step:

```python
(
    safety.table(adae, count_stats="n (%) [events]")
    .add_count(rows="Any adverse event")
    .add_count(rows="Any serious adverse event", where={"AESER": "Y"}, stats="n (%)")
)
```

### `summary_stats=`: the same statistics in all summaries

```python
(
    safety.table(summary_stats=["n", "mean (sd)"])
    .add_summary("AGE", "WEIGHTBL")
    .add_summary("HEIGHTBL", stats="median (q1, q3)")
)
```

Here, the weight has its own statistics, and every other variable those behind the star:

```python
own = {"WEIGHTBL": "median (q1, q3)", "*": "mean (sd)"}
safety.table(summary_stats=own).add_summary("AGE", "WEIGHTBL")
```

To write them once for all tables of a study, use the same two words in
[`ts.subject_data`](subject_data.md#count_stats-the-same-statistics-in-all-counts).

### A shift table

The rows are the category at baseline and the columns the highest one after it. `percent_of=ts.ROW` answers the
question: of those who were normal, how many became high?

```python
names = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        adlb,
        columns=["TRT01A", "ANRIND"],
        where={"PARAMCD": "ALT", "AVISITN": ">1"},
        percent_of=ts.ROW,
        per_subject={"ANRIND": ["LOW", "NORMAL", "HIGH"]},
        levels={"ANRIND": names, "BNRIND": {"Normal": "NORMAL", "High": "HIGH"}},
        labels={"BNRIND": "Baseline", "ANRIND": "Highest value after baseline"},
    ).add_count("BNRIND")
)
```

### `levels=`: order, names and classes

A list sets the order, here the high dose first. A dictionary also gives other names, the printed text first:

```python
(
    ts.table(
        adsl,
        id="USUBJID",
        columns="TRT01A",
        levels={
            "TRT01A": ["High Dose", "Low Dose", "Placebo"],
            "SEX": {"Women": "F", "Men": "M"},
        },
    ).add_count("SEX")
)
```

A dictionary can also join two treatments, and make classes of a number:

```python
(
    ts.table(
        adsl,
        id="USUBJID",
        columns="TRT01A",
        levels={
            "TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]},
            "AGE": {"Below 65": "<65", "65 to 80": ">=65, <=80", "Above 80": ">80"},
        },
        labels={"AGE": "Age (years)"},
    ).add_count("AGE")
)
```

A star stands for any letters. Here each variable that ends with `FL` has the same two names:

```python
safety.table(levels={"*FL": {"Yes": "Y", "No": ["N", None]}}).add_count("SAFFL", "EFFFL", "DTHFL")
```

### `labels=`: label the variables

The name of the variable comes first, then the text that prints:

```python
(
    safety.table(labels={"AGE": "Age (years)", "SEX": "Sex"})
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
)
```

The text for one step stands in the step, as [`label`](table/add_count.md#label-the-line-above-the-rows). It wins over
`labels`:

```python
(
    safety.table(labels={"AGE": "Age (years)", "SEX": "Sex"})
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX", label="Sex at birth")
)
```

### `missing=`: values that stand for a missing one

Here, the laboratory writes -9 for a value below 10 that it could not measure:

```python
coded = adlb.assign(AVAL=adlb["AVAL"].where(adlb["AVAL"] >= 10, -9))
week24 = {"PARAMCD": "ALT", "AVISIT": "Week 24"}
safety.table(coded, where=week24, missing={"AVAL": [-9]}).add_summary(
    "AVAL", stats=["n", "missing", "max"]
)
```

### `weight=`: data that are counted already

One row stands for many patients here, and the variable `count` says for how many:

```python
counted = pd.DataFrame(
    {
        "arm": ["Placebo", "Placebo", "Active", "Active"],
        "cured": ["Yes", "No", "Yes", "No"],
        "count": [12, 28, 21, 19],
    }
)
ts.table(counted, id=ts.ROW, columns="arm", weight="count").add_count(
    "cured", stats=["n (%)", "% (ci)"]
)
```

### Errors

`data` without `id`:

```{.python .error}
ts.table(adsl, columns="TRT01A")
```

A variable that does not exist:

```{.python .error}
safety.table(sections="GENDER")
```

A statistic of numbers in `count_stats`:

```{.python .error}
safety.table(count_stats="mean (sd)")
```

A statistic in the table that no step uses:

```{.python .error}
print(safety.table(summary_stats="mean (sd)").add_count("SEX"))
```

Subjects with several values, and nobody says which one counts:

```{.python .error}
print(safety.table(adlb, where={"PARAMCD": "ALT"}).add_summary("AVAL"))
```
