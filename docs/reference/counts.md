{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose the statistics |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups |
| [`subject_data`](subject_data.md) | Define the subjects once, for many tables |
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [Adverse events and other events](../guide/events.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each event, such as an adverse event, a medication, a diagnosis or a
    laboratory result. A subject can have many rows. Subjects without an event are not in it.

`columns`
:   Columns that define the rows of the table, from the broadest to the most detailed.

    - A dictionary with one column and its heading, for example `{"AEDECOD": "Adverse event"}`: one
      row for each term.
    - A dictionary with two columns, for example `{"AEBODSYS": "System organ class", "AEDECOD":
      "Adverse event"}`: the terms are nested in their class. Each row counts a subject once, so a
      class is not the sum of its terms.
    - A list of columns, for example `["AEBODSYS", "AEDECOD"]`. The heading is the label of the
      column, or its name.

    You can leave it out if you use `flags`.

`by`
:   Column that defines the groups, for example the treatment. It is a column of the subjects, not
    of the events, so that subjects without an event also have a group.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    Default: one column with all subjects. After `ts.subject_data` the groups are known, and `by`
    changes them for this table only.

    If the events have a treatment column with another name, such as `TRTA`, it is not used: name the
    column of the subjects. [More about this](../guide/subjects.md#change-the-columns-the-groups-or-the-names).
    To use a column that only the events have, [add it to the subjects
    first](../guide/subjects.md#group-by-a-column-of-the-analysis-data).

`id`
:   Column that identifies the subject, in both data frames. A subject with the same event three
    times is then counted once.

    After `ts.subject_data` you need it only if the events use another name for this column.

`out_of`
:   Data frame with all subjects, also those without an event. N, the groups and the percentages are
    based on it. Without it, data with several rows for a subject raise an error, because the
    denominator is unknown.

    Not needed after `ts.subject_data`.

`flags`
:   Rows that count the subjects with an event that meets a condition: `flags={"Serious": {"AESER":
    "Y"}}`. The key is the label of the row. In the examples below, `AESEV` is the severity of the
    event, `AEREL` its relation to the drug, and `ASTDY` the day on which it started.

    - `{}`: any event.
    - The column has one value, for example `{"AESEV": "SEVERE"}`.
    - The column has one of several values, for example `{"AEREL": ["POSSIBLE", "PROBABLE"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"ASTDY": ">=1, <=28"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"AEREL": None}`. In a list, for example `["PROBABLE", None]`,
      empty cells count as a match, and a note counts them.
    - Any value except one, or an empty cell, for example `{"AEREL": "!=NONE"}`. `"!="` alone means
      that the cell is not empty.
    - A dictionary in the condition is a row below, for example `{"AESEV": "SEVERE", "Related":
      {"AEREL": "PROBABLE"}}`. It counts the events that meet both conditions.

    If you name several columns, the same event must meet all conditions.
    [All conditions](../guide/order.md#select-rows-with-where), also for
    dates. If you also pass `columns`, the terms are listed below each flag.

    A flag decides only who is counted. Who belongs to 100% is the matter of `percent_of`, or of
    `at_risk` for a single row. A subject with an empty cell does not meet a condition such as
    `">5"`, but still belongs to 100%, and a note counts these subjects.

`where`
:   Selects events, for example the treatment-emergent ones: `where={"TRTEMFL": "Y"}`. The
    conditions are written as in `flags`. A list selects several terms, for example
    `where={"AEDECOD": ["Rash", "Pruritus"]}`.

    N does not change, and neither do percentages of all subjects of the group. With `percent_of`,
    100% can come from the events: `"any event"`, or a column of the events such as `"PARAM"`. It
    then counts only the events that `where` selects.

    To select subjects, use the `where` of [`ts.subject_data`](subject_data.md).

`within`
:   Column that splits the table into blocks, one below the other. A list nests the blocks. The
    denominator depends on the column:

    - A column of the subjects, for example `within="SEX"`: the subjects of the group in this block,
      such as the women.
    - A column of the events, for example `within="AESEV"`: all subjects of the group, in each block.

    A dictionary also prints a label above the rows, for example `within={"AESEV": "Severity"}`.

`highest`
:   Counts each subject once, at the highest value of this column, for example the worst severity:
    `highest="AESEV"`. A subject with a mild and a severe rash is then counted only as severe, and
    the rows below a term add up to the term.

    - As the last of the `columns`, for example `{"AEDECOD": "Adverse event", "AESEV": "Severity"}`:
      each subject is counted once for each term.
    - As the only column: each subject is counted once in the whole table.
    - In the conditions of `flags`: each subject is counted with the worst event only.

    The order must be known. Numbers, such as grades 1 to 5, have one. For text, set it in `levels`,
    from the lowest to the highest, and name every value: a value without a place raises an error. An empty
    cell counts only for a subject without any other value. Do the same for numbers below and above 0, such as a change from
    baseline: `{"CHG": {"30 or less": "<=30", "Above 30": ">30"}}`.

`lowest`
:   Same as `highest`, but at the lowest value, for example the lowest laboratory result of any
    visit: `lowest="ANRIND"`, a column with the values low, normal and high. The order in `levels`
    still goes from the lowest to the highest. You can use only one of the two.

`top_rows`
:   Rows above the list. The key is the label, the value is one of:

    - `"any"`: subjects with at least one event. With `within`, each block has this row.
    - `"overall"`: the same, but once above all blocks.
    - `"events"`: number of events, including repeated events of a subject.
    - `"none"`: subjects without an event.
    - `"n"`: number of subjects with a row in the data, without a percent. With `within`, it is the
      N of the block, for example of one laboratory test.
    - A dictionary with a column and the word `"distinct"`, for example `{"SITEID": "distinct"}` for
      the sites: number of distinct values of this column. The column can be in `data` or in the data
      frame of the subjects.

    For example, `{"Any adverse event": "any", "Number of events": "events"}`. These rows follow
    `where`, but not `at_least` or `keep`: they include events of rows that are not shown.

`sort`
:   Order of the rows. By default, the row with the most subjects over all groups comes first.

    - `"subjects"`: most subjects in all groups together first. This is the default.
    - `"events"`: most events first.
    - `"alphabet"`: alphabetical.
    - `"effect"`: the largest difference or ratio of the first comparison first. Requires
      `.compare()`.
    - The name of one of your groups, for example `"High Dose"`: most subjects in this group first.
      `"Total"` and the names in `pool` work too.
    - The name of a numeric column of your data, for example `"CLASSN"` with the standard order of the
      classes: the smallest value first. If the rows of a term have several values, the smallest one counts.
    - A list of these, for example `["High Dose", "events"]`: the second rule breaks ties of the first.
    - A dictionary with a rule for each column, for example `{"AEBODSYS": "alphabet", "AEDECOD":
      "events"}`: the classes are alphabetical, and the terms with the most events come first. It can
      also name the column of `within`, to sort the blocks.

    Remaining ties are sorted alphabetically. A column in `levels` keeps the order given there, unless
    the dictionary names it.

`ascending`
:   Direction of `sort`, as in pandas. By default, each value of `sort` has the direction described
    above.

    - `True`: smallest number first, or A to Z.
    - `False`: largest number first, or Z to A.
    - A list with one value for each rule, if `sort` is a list: `sort=["Placebo", "High Dose"],
      ascending=[False, True]`.
    - A dictionary with the same columns, if `sort` is a dictionary, for example
      `{"AEBODSYS": False}`.

    Remaining ties are always sorted from A to Z. The rows for missing values and for `others` stay at
    the bottom, and so does a row without a value in the numeric column.


`at_least`
:   Shows only rows that reach this frequency in at least one group.

    - A percent, for example `at_least="5%"`. It is the percent shown in the table, so `percent_of`
      and `at_risk` apply.
    - A number of subjects, for example `at_least=10`.

    A fraction such as `0.05` is not possible. If no term reaches the limit, the table has only the
    rows of `top_rows`, or the single row `Any event`. The columns of `total` and `pool` are not considered. The rule applies to the last column, the
    terms. A class is shown if one of its terms is, and still counts all its subjects. **A class above the
    limit is missing if each of its terms is below it**: with `others="Other"` it stays. Rows of
    `flags` are always shown if `columns` are listed below them. A note states the limit.

`others`
:   Label of a row that combines the rows excluded by `at_least` or `keep`: `others="Other"`. A
    subject with two of them is counted once. If there are classes, each class gets such a row, and
    one more at the end combines the classes that are excluded.

`keep`
:   Function that decides which rows are shown. It receives a row and returns `True` or `False`:
    `keep=lambda row: row.n["Placebo"] > 0`. It is called for each term, in each block of `within`. A class
    is shown if one of its terms is. A row has the attributes below. `"Placebo"` is only an example: write
    the heading of one of your groups, also of `total` or `pool`. With two columns in `by`, write both
    headings, as in `row.n["Placebo | F"]`.

    - `row.n["Placebo"]`: number of subjects in this group.
    - `row.percent["Placebo"]`: percent of subjects, from 0 to 100.
    - `row.events["Placebo"]`: number of events.
    - `row.rate["Placebo"]` and `row.event_rate["Placebo"]`: the two rates, as in the cell. They
      require `time_at_risk`.
    - `row.label`: label of the row.

    If you also use `at_least`, a row must pass both. A note names the excluded rows.

`percent_of`
:   Denominator of the percentages.

    - `"group"`: all subjects of the group, also those without an event. This is the N in the
      heading and the usual choice for adverse events.
    - `"any event"`: the subjects of the group with at least one event.
    - `"row"`: all subjects of the row, so that the groups of a row add up to 100%.
    - The name of one of your columns, for example `"PARAM"`: the subjects of the group with the same
      value in this column, here everybody with this laboratory test. The column must be one of
      `columns` or `within`. For a column of the subjects, for example `"SEX"`, it is all women or all
      men of the group, also those without an event.
    - A list of columns, for example `["PARAM", "AVISIT"]`: the subjects with the same value in all of
      them, here everybody with this test at this visit.

    For another denominator in a single row, for example only the men, use `at_risk`.

    For example, a group has 100 subjects, 80 had an event and 20 had a rash. The rash is 20% with
    `"group"` and 25% with `"any event"`. The rows of `top_rows` always use the whole group. The
    severities below such a row have the same percentages as without it.

`at_risk`
:   For an event that only some subjects can have. Give the name of the row first, then the condition
    for the subjects who can have the event, for example
    `at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}}`. Only men have a prostate, so this row
    counts only men:

    - Both numbers of `n/N` change: the men with the event, out of all men of the group. This row no
      longer follows `percent_of`. Its rates, comparisons and p-values use the same subjects.
    - The rows below it have the same denominator, for example the severities of the event.
    - N in the heading, the class above the row and all other rows stay as they are.
    - If somebody else has the event, here a woman, it is not counted. A warning gives the number of
      these subjects, because the data or the condition may be wrong.

    The name of the row is the one in the data, or the new one from `levels`. Write the condition as in
    `where`, with a column of the subject-level data. A column that only the event data have finds no
    subjects without an event, so the denominator would be too small. A footnote names the condition.

    "At risk" is the statistical term for everybody who can have an event. It does not mean the
    numbers at risk of a survival table, who are still under observation at a certain time. Two related
    names: `time_at_risk` is the column with the time of each subject, and `"at risk"` in `.stats()`
    prints the number of subjects behind a rate. [Example](#at_risk-events-that-only-some-subjects-can-have).

`time_at_risk`
:   Column of the subjects with the time under observation, one number for each subject, for example
    `time_at_risk="TRTDURD"`, the days on treatment. It is the denominator of a rate, which is a fair
    comparison if the groups were observed for different lengths of time.

    If a subject has several rows in the data frame of the subjects, one for each period or
    interval, the times of the same group and block are added up. If `percent_of` is a column of the
    subjects, for example `percent_of="SEX"`, a rate of women uses the time of the women.

    Also set `time_unit`, and ask for a rate in the cell, for example `.stats("event rate (ci)")`. [Which rate
    counts what](#time_at_risk-time_unit-event-rates). Subjects without a time are left out of the rates, and
    a note counts them. A time of 0 is possible, a negative one raises an error.

`until`
:   Column of the events with the day of the event, counted from the start of the observation:
    `until="ASTDY"`. With it, `.stats("rate (ci)")` gives the incidence rate: subjects with an
    event, divided by the time to the first event. Subjects without an event contribute their full
    time.

    Requires `time_at_risk` in the same unit. A negative day, before the first dose, raises an error: leave
    these events out with `where={"ASTDY": [">=0", None]}`. An event after the end, or without a day, counts
    with the full time, and a note says so.

`time_unit`
:   Unit of `time_at_risk` and `until`: `"days"`, `"weeks"`, `"months"` or `"years"`. Required with
    `time_at_risk`. A year has 365.25 days or 12 months.

`per`
:   Number of years that a rate refers to: `per=100`, the default, gives events per 100 years. It always
    counts years, also if `time_unit` is `"days"`. A larger number avoids rates such as 0.02 for rare events.

`unit`
:   What one row of `data` is, if you want to count rows and not subjects, in a word of your own, for
    example `unit="doses"`. n and the percentages then refer to the rows, here the doses, and N in the
    heading stays the number of subjects. The word is used in the notes. Without `unit`, a subject
    counts once in each row of the table.

    Not available together with `.compare()` and `.p_values()` if a subject has several rows,
    because the rows of one subject are not independent.

`levels`
:   Order and names of the values of a column. It applies to the rows, to the groups in `by` and to
    the blocks in `within`.

    - A list sets the order, for example `{"AESEV": ["MILD", "MODERATE", "SEVERE"]}`.
    - A dictionary also renames, for example `{"AESEV": {"Mild": "MILD", "Severe": "SEVERE"}}`. The
      new name comes first, then the value in the data.
    - A list on the right combines values, for example `{"AEDECOD": {"Itching": ["Pruritus", "Pruritus
      generalised"]}}`. A subject with both is counted once.
    - A numeric comparison makes categories, for example `{"AGE": {"Below 65": "<65", "65 or more":
      ">=65"}}`. A range also works: `range(65, 75)` means `">=65, <75"`, so 74.5 belongs to it.
    - A dictionary in the dictionary holds the values below one row, or in one block of `within`. For
      example, `{"DCSREAS": {"Discontinued": {"Adverse event": "Adverse event"}}}` sets the reasons
      below the row `Discontinued`.

    A value that you list is shown with 0 if nobody has it, unless `at_least` or `keep` excludes it.
    A value that you do not list is excluded, and a note counts it. If the blocks have different
    values, such as low and high for one test and negative and positive for another, each block
    shows only its own.

`pool`
:   Adds a column that combines groups: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The key is
    the heading of the new column. The original groups stay in the table. To replace them, use
    `levels`.

    Two combined groups may share a group. With two columns in `by`, `pool` combines groups of the first.

`total`
:   Adds a column at the right with all subjects of the groups in the table. The groups that `levels`
    leaves out are not in it.

    - `True`: with the heading `Total`.
    - `False`: no such column.
    - A string: with your own heading, for example `total="All patients"`.

    With two columns in `by`, there is one such column for each value of the second. Without `by`, `total`
    has no effect.

    With `across="levels"`, a dictionary adds a column with the number of subjects that are 100% in the
    row: `total={"first column": "N"}`, or `"last column"` for the right side. For all groups together,
    write `total=True` in `ts.subject_data`.

`missing`
:   Label of the row for events with an empty cell in `columns`. Like the other rows, it counts subjects:
    those with at least one such event. With `highest` or `lowest`, a subject is in it only if all of the
    cells are empty. The row appears only if there are empty cells.

    - `False`: no such row. A note then counts the events.
    - A string: your own label, for example `missing="No answer"`.
    - A list of columns: only these have the row, for example `missing=["DCSREAS"]`.

    The row is at the bottom. `missing_first=True` [moves it to the top](../guide/order.md#put-the-missing-values-first-or-last).

`missing_first`
:   `True` puts the row for missing values at the top. By default it is at the bottom, whatever `sort`
    and `ascending` say.

`across`
:   Places statistics or categories in columns of their own below each group. By default, everything
    is in rows.

    - `"stats"`: one column for each statistic, such as subjects and events. Choose them with
      [`.stats()`](stats.md): `.stats(["n (%)", "events"])`.
    - `"levels"`: one column for each value of the last of the `columns`, such as the severities. At
      least one other column is needed for the rows. With `highest`, each subject is in one of them
      only.
    - `["levels", "stats"]`: both, with the statistics below each value.

`place`
:   Position of the groups if `across` shows the values as columns.

    - `"beside"`: the groups stand beside each other. This is the default.
    - `"below"`: the groups are rows, with N behind the name of the group.

`labels`
:   Labels for your columns: `labels={"AEDECOD": "Adverse event"}`. A list in `columns` is then
    enough. Not needed if the data frame has its labels in `data.attrs["labels"]`. [Where labels
    come from](../guide/names.md).

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    has an effect only if the table shows an interval, for example with `.stats("n (%) (ci)")`.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adae` one row
for each adverse event. The examples use treatment-emergent events only. Three more data frames have one row
for each event: `adcm` for the medications, `admh` for the medical history, and `addv` for the protocol
deviations, which are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
adcm = pd.read_csv("data/adcm.csv")
admh = pd.read_csv("data/admh.csv")
addv = pd.read_csv("data/addv.csv")
```

### Count subjects with an event

A subject with three rashes is counted once in the row `Rash`. `out_of` is the data frame with
all subjects, because subjects without an event belong to the denominator too. `id` is the
column that both data frames have, and `by` defines the groups.

```python
ts.counts(
    adae,
    {"AEDECOD": "Adverse event"},
    id="USUBJID",
    out_of=adsl,
    by="TRT01A",
    at_least="15%",
)
```

With [`ts.subject_data`](subject_data.md), you set these three parameters only once. Most of the
examples below use `safety`:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
term = {"AEDECOD": "Adverse event"}
safety.counts(adae, term, at_least="15%")
```

### Two columns: a class and its terms

The broader category comes first. A class counts each subject once, so its count is not the sum
of its terms.

```python
terms = {"AEBODSYS": "System organ class", "AEDECOD": "Adverse event"}
safety.counts(adae, terms, at_least="12%")
```

### Medications, medical history and protocol deviations

The same two columns, a group and its members, exist for other events. Medications by their class:

```python
drugs = {"CMCLAS": "Medication class", "CMDECOD": "Medication"}
safety.counts(adcm, drugs, top_rows={"Any medication": "any"}, at_least="8%")
```

Diseases that the subjects had before the study:

```python
history = {"MHBODSYS": "System organ class", "MHDECOD": "Disease"}
safety.counts(admh, history, top_rows={"Any disease": "any"}, at_least="15%")
```

Protocol deviations by category:

```python
deviations = {"DVCAT": "Category", "DVTERM": "Deviation"}
safety.counts(addv, deviations, top_rows={"Any deviation": "any"})
```

### `by=`: one column, two, or none

A single table can have other groups:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, by="SEX", at_least="15%")
```

Two columns give two levels of headings:

```python
safety.counts(adae, term, by=["TRT01A", "SEX"], at_least="25%")
```

Without groups, the table has a single column:

```python
ts.counts(
    adcm, {"CMDECOD": "Medication"}, id="USUBJID", out_of=adsl, at_least="5%"
)
```

### `flags=`: count conditions

The key is the row label, the value the condition. An empty dictionary, `{}`, means any event:

```python
safety.counts(
    adae,
    flags={
        "Any adverse event": {},
        "Severe": {"AESEV": "SEVERE"},
        "Severe and related to the drug": {
            "AESEV": "SEVERE",
            "AEREL": ["POSSIBLE", "PROBABLE"],
        },
    },
)
```

`None` means an empty cell. Here, events without a causality assessment count as related:

```python
safety.counts(
    adae, flags={"Related to study drug": {"AEREL": ["POSSIBLE", "PROBABLE", None]}}
)
```

A dictionary in the condition adds a row below. It counts the severe events that are also related:

```python
safety.counts(
    adae,
    flags={
        "Severe": {
            "AESEV": "SEVERE",
            "Related to the drug": {"AEREL": ["POSSIBLE", "PROBABLE"]},
        },
    },
)
```

The conditions can use any column of the data, here the category of a protocol deviation:

```python
safety.counts(
    addv,
    flags={
        "Any deviation": {},
        "Eligibility": {"DVCAT": "Eligibility"},
        "Wrong dose taken": {"DVTERM": "Wrong dose taken"},
    },
)
```

With `columns`, the terms are listed below each flag:

```python
safety.counts(adae, term, flags={"Serious": {"AESER": "Y"}})
```

### `where=`: select events

`where` selects events, not subjects. The percentages still refer to all subjects of the group:

```python
safety.counts(adae, term, where={"AESEV": ["MODERATE", "SEVERE"]}, at_least="8%")
```

Only the medications of two classes:

```python
heart = {"CMCLAS": ["Cardiovascular system", "Blood and blood forming organs"]}
safety.counts(adcm, drugs, where=heart)
```

### `top_rows=`: add rows at the top

`"any"` counts the subjects with at least one event:

```python
safety.counts(adae, term, top_rows={"Any adverse event": "any"}, at_least="15%")
```

With `within`, each block has this row. `"overall"` prints it once, above all blocks:

```python
safety.counts(
    adae,
    term,
    within="AEBODSYS",
    at_least="15%",
    top_rows={"Any adverse event": "overall", "In this class": "any"},
)
```

`"events"` counts all events, including repeated events of a subject:

```python
safety.counts(
    addv, {"DVTERM": "Deviation"}, top_rows={"Number of deviations": "events"}
)
```

`"none"` counts the subjects without an event:

```python
safety.counts(
    adcm,
    {"CMCLAS": "Medication class"},
    top_rows={"No medication": "none", "Any medication": "any"},
)
```

`"n"` shows only the number of subjects. Here, it is the N of each laboratory test, which is the
denominator of the grades:

```python
grades = pd.read_csv("data/adlbgr.csv")
safety.counts(
    grades[grades["PARAMCD"].isin(["ALT", "AST"])],
    {"ATOXGR": "Worst grade"},
    highest="ATOXGR",
    within="PARAM",
    percent_of="PARAM",
    top_rows={"N": "n"},
)
```

A column with `"distinct"` shows the number of its distinct values. A site with subjects in all
groups is counted once in each group:

```python
safety.counts(
    adsl,
    {"SITEID": "Site"},
    top_rows={"Number of sites": {"SITEID": "distinct"}},
    at_least="12%",
)
```

### `at_least=`: show frequent terms only

A row is shown if at least one group reaches this percent:

```python
safety.counts(adae, term, at_least="20%")
```

A whole number is a number of subjects:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, at_least=12)
```

### `others=`: combine rare terms

```python
safety.counts(adae, term, at_least="20%", others="Any other event")
```

A subject with two rare events is counted once in this row. With two columns, each class has such a row, and
the rare classes are combined in one more row at the end:

```python
safety.counts(adcm, drugs, at_least="10%", others="Any other medication")
```

### `keep=`: filter with your own function

`keep` is a function that returns `True` for the rows to show. `row.percent` contains the
percent of each group. This example shows the events that are more frequent with the high dose
than with placebo, by at least 10 percentage points:

```python
safety.counts(
    adae,
    term,
    keep=lambda row: row.percent["High Dose"] - row.percent["Placebo"] >= 10,
)
```

`row.n` contains the number of subjects. If you also set `at_least`, a row must meet both
conditions:

```python
safety.counts(
    adae,
    term,
    at_least="10%",
    keep=lambda row: row.n["Placebo"] > row.n["High Dose"],
)
```

`row.events` contains the number of events:

```python
safety.counts(adae, term, keep=lambda row: sum(row.events.values()) >= 45)
```

`row.label` is the row label:

```python
safety.counts(
    adae,
    term,
    at_least="5%",
    keep=lambda row: row.label.startswith("Application site"),
)
```

With `time_at_risk`, a row also has its rates:

```python
safety.counts(
    adae,
    term,
    time_at_risk="TRTDURD",
    time_unit="days",
    per=100,
    keep=lambda row: row.event_rate["High Dose"] > 70,
).stats("event rate")
```

With two columns in `by`, a bar separates the two headings. These events are frequent in women with
the high dose:

```python
safety.counts(
    adae,
    term,
    by=["TRT01A", "SEX"],
    keep=lambda row: row.percent["High Dose | F"] >= 20,
)
```

### `sort=`: sort the rows

By default, the rows are sorted by the number of subjects in all groups, the most frequent
first. The name of a group sorts by this group:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, at_least="12%", sort="Placebo")
```

`"events"` sorts by the number of events:

```python
safety.counts(adae, term, at_least="12%", sort="events").stats(
    "n (%) [events]"
)
```

`"alphabet"` sorts alphabetically:

```python
safety.counts(adcm, {"CMCLAS": "Medication class"}, sort="alphabet")
```

A list adds a second criterion for ties:

```python
safety.counts(adcm, {"CMCLAS": "Medication class"}, sort=["Placebo", "High Dose"])
```

`"effect"` starts with the largest difference between two groups. It needs a comparison:

```python
safety.counts(adae, term, at_least="15%", sort="effect").compare("Placebo")
```

### `ascending=`: the other direction

Numbers of subjects start with the largest one, and names with A. `ascending=True` puts the smallest
number first:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, at_least="12%", sort="Placebo", ascending=True)
```

`ascending=False` sorts names from Z to A:

```python
safety.counts(adcm, {"CMCLAS": "Medication class"}, sort="alphabet", ascending=False)
```

With a list in `sort`, give one value for each rule. Here, ties in the placebo group start with the smallest
number in the high dose group:

```python
safety.counts(
    adcm,
    {"CMCLAS": "Medication class"},
    sort=["Placebo", "High Dose"],
    ascending=[False, True],
)
```

With a dictionary in `sort`, give a dictionary. Here, the classes go from Z to A, and the terms
keep their usual direction:

```python
safety.counts(
    adae,
    terms,
    at_least="12%",
    sort={"AEBODSYS": "alphabet", "AEDECOD": "High Dose"},
    ascending={"AEBODSYS": False},
)
```

With `sort="effect"`, the smallest difference of the first comparison comes
first:

```python
safety.counts(
    adae, term, at_least="15%", sort="effect", ascending=True
).compare("Placebo")
```

### `missing_first=`: the row for missing values at the top

Here, the missing values are the subjects who did not discontinue:

```python
safety.counts(adsl, {"DCSREAS": "Reason"}, missing_first=True)
```

### `sort=` with a dictionary: a rule for each column

A dictionary sets the order of each column separately. Here, the most frequent class comes first, and
the terms of each class are alphabetical:

```python
safety.counts(
    adae,
    terms,
    at_least="12%",
    sort={"AEBODSYS": "subjects", "AEDECOD": "alphabet"},
)
```

A numeric column of the data can set the order. Here, skin disorders come first:

```python
first = {
    "Skin and subcutaneous tissue disorders": 1,
    "Nervous system disorders": 2,
}
ordered = adae.assign(CLASSN=adae["AEBODSYS"].map(first).fillna(3))
safety.counts(ordered, terms, at_least="12%", sort={"AEBODSYS": "CLASSN"})
```

### `highest=`: count each subject once, at the worst level

A subject with a mild and a severe rash is counted as severe only. Set the order of the
severities in `levels`, from the lowest to the highest:

```python
severity = {"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}}
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AESEV": "Severity"},
    highest="AESEV",
    levels=severity,
    at_least="20%",
)
```

With severity as the only column, each subject is counted once in the table:

```python
safety.counts(adae, {"AESEV": "Worst severity"}, highest="AESEV", levels=severity)
```

The counts can then be added up. `cumulative n` and `cumulative %` count a row together with all
rows above it, here the subjects with at most this severity:

```python
safety.counts(
    adae, {"AESEV": "Worst severity"}, highest="AESEV", levels=severity
).stats(["n (%)", "cumulative n (cumulative %)"])
```

Without `highest` or `lowest`, a subject can be counted in several rows, and a cumulative count
would count this subject twice. This raises an error.

A change from baseline can be positive or negative. The order in `levels` defines what counts as
higher. In `adlb`, the laboratory data, each subject is counted with the highest change of all
visits:

```python
adlb = pd.read_csv("data/adlb.csv")
safety.counts(
    adlb,
    {"CHG": "Highest change"},
    highest="CHG",
    within="PARAM",
    levels={"CHG": {"10 or less": "<=10", "Above 10": ">10"}},
    where={"PARAMCD": ["ALT", "BILI"]},
)
```

The rows of `flags` can follow the same rule. Each subject is then counted in one of the three:

```python
safety.counts(
    adae,
    flags={
        "Mild at worst": {"AESEV": "MILD"},
        "Moderate at worst": {"AESEV": "MODERATE"},
        "Severe": {"AESEV": "SEVERE"},
    },
    highest="AESEV",
    levels=severity,
)
```

### `lowest=`: count each subject once, at the lowest level

`adlb` contains the category `LOW`, `NORMAL` or `HIGH` for each visit. A subject with at least
one low value counts as low:

```python
adlb = pd.read_csv("data/adlb.csv")
result = {"ANRIND": {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}}
safety.counts(
    adlb,
    {"PARAM": "Test", "ANRIND": "Result"},
    lowest="ANRIND",
    levels=result,
    where={"PARAMCD": ["CA", "K"], "AVISIT": ["Week 8", "Week 16", "Week 24"]},
)
```

### `percent_of=`: choose the denominator

With `"group"`, the default, the denominator is the number of subjects in the group:

```python
safety.counts(adae, term, at_least="15%", percent_of="group")
```

With `"any event"`, it is the number of subjects with at least one event, here those with a deviation:

```python
safety.counts(addv, deviations, percent_of="any event")
```

With `"row"`, it is the number of subjects in the row, so the groups of a row add up to 100%:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, at_least=12, percent_of="row")
```

With the name of a column, the denominator is the number of subjects with the same value in this
column. At Week 24, many subjects had left the study. With `"PARAM"`, the denominator is the
number of subjects with this test:

```python
safety.counts(
    adlb,
    {"PARAM": "Test", "ANRIND": "Result"},
    where={"PARAMCD": ["CA", "K"], "AVISIT": "Week 24"},
    levels=result,
    percent_of="PARAM",
).stats("n/N (%)")
```

It can also be a column of the subjects. Here, the percentages refer to all women or all men of
the group, also those without an event:

```python
with_sex = adae.merge(adsl[["USUBJID", "SEX"]], on="USUBJID")
safety.counts(
    with_sex,
    {"SEX": "Sex", "AEDECOD": "Adverse event"},
    at_least="25%",
    percent_of="SEX",
).stats("n/N (%)")
```

With a list, it is the number of subjects with the same value in each of the columns, here with this test at
this visit:

```python
safety.counts(
    adlb,
    {"ANRIND": "Result"},
    within=["PARAM", "AVISIT"],
    where={"PARAMCD": ["CA", "K"], "AVISIT": ["Week 8", "Week 24"]},
    levels=result,
    percent_of=["PARAM", "AVISIT"],
).stats("n/N (%)")
```

### `at_risk=`: events that only some subjects can have

Only men can have a disorder of the prostate. Without `at_risk`, the percentage is based on all
subjects, also on the women, so it is too small:

```python
two = {"AEDECOD": ["Benign prostatic hyperplasia", "Pruritus"]}
safety.counts(adae, term, where=two).stats("n/N (%)")
```

With `at_risk`, the row of the prostate counts only men. In the placebo group, 1 of 86 subjects
becomes 1 of 33 men. The row `Pruritus` does not change:

```python
safety.counts(
    adae,
    term,
    where=two,
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats("n/N (%)")
```

Several rows, each with its own condition:

```python
safety.counts(
    adae,
    term,
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Vaginal mycosis"]},
    at_risk={
        "Benign prostatic hyperplasia": {"SEX": "M"},
        "Vaginal mycosis": {"SEX": "F"},
    },
).stats("n/N (%)")
```

If `levels` renames the row, you can use either name:

```python
safety.counts(
    adae,
    term,
    levels={"AEDECOD": {"Enlarged prostate": "Benign prostatic hyperplasia"}},
    at_risk={"Enlarged prostate": {"SEX": "M"}},
).stats("n/N (%)")
```

### `time_at_risk=`, `time_unit=`: event rates

Subjects who were treated for longer had more time for an event. A rate divides the number of
events by the total time. `time_at_risk` is the column of `adsl` with the time of each subject,
and `time_unit` its unit. There are two rates:

| In `.stats()` | Counts | Time of each subject |
|---|---|---|
| `"event rate"` | All events | The full time |
| `"rate"` with `until` | Subjects with an event | Up to the first event, or the full time without one |
| `"rate"` without `until` | Subjects with an event | The full time, also after the event |

The rate is given per 100 years:

```python
safety.counts(
    adae,
    term,
    time_at_risk="TRTDURD",
    time_unit="days",
    at_least="15%",
).stats(["events", "event rate (ci)"])
```

The time can also be in weeks, months or years. The rates do not change:

```python
adsl["WEEKS"] = adsl["TRTDURD"] / 7
weeks = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
weeks.counts(adae, term, time_at_risk="WEEKS", time_unit="weeks", at_least="20%").stats(
    "event rate"
)
```

```python
adsl["MONTHS"] = adsl["TRTDURD"] / (365.25 / 12)
months = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
months.counts(
    adae, term, time_at_risk="MONTHS", time_unit="months", at_least="20%"
).stats("event rate")
```

```python
adsl["YEARS"] = adsl["TRTDURD"] / 365.25
years = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
years.counts(adae, term, time_at_risk="YEARS", time_unit="years", at_least="20%").stats(
    "event rate"
)
```

### `until=`: time at risk until the first event

After the first rash, a subject is no longer at risk of a first rash. `until` is the column with
the day of each event, counted from the first dose. `"rate"` then counts subjects instead of events.

In `.stats()`, `"at risk"` prints how many subjects the rate is based on: those with a known time. In
the placebo group, these are 85 of 86. If `at_risk` limits a row, for example to men, the number is
that of the men with a known time:

```python
safety.counts(
    adae,
    term,
    time_at_risk="TRTDURD",
    until="ASTDY",
    time_unit="days",
    at_least="15%",
).stats(["n", "at risk", "rate (ci)"])
```

### `per=`: the unit of the rate

`per=1` gives the number of events per year. For rare events, use 1000.

```python
safety.counts(
    adae,
    term,
    time_at_risk="TRTDURD",
    time_unit="days",
    per=1,
    at_least="15%",
).stats("event rate")
```

### `across=`: compare columns side by side

With `"stats"`, each statistic has its own column:

```python
safety.counts(adae, term, across="stats", at_least="15%").stats(
    ["n (%)", "events"]
)
```

With `"levels"`, each value of the last column has its own column. With `highest`, a subject is
counted in only one of them. An empty value (`None`) counts as related here:

```python
related = {
    "Not related": ["NONE", "REMOTE"],
    "Related": ["POSSIBLE", "PROBABLE", None],
}
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AEREL": "Relation to the drug"},
    highest="AEREL",
    across="levels",
    levels={"AEREL": related},
    at_least="15%",
)
```

Without `highest`, a subject with both values is counted in both columns:

```python
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AEREL": "Relation to the drug"},
    across="levels",
    levels={"AEREL": related},
    at_least="15%",
)
```

Both words together give each value its own columns for the statistics:

```python
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AEREL": "Relation to the drug"},
    highest="AEREL",
    across=["levels", "stats"],
    levels={"AEREL": related},
    at_least="15%",
).stats(["n", "%"])
```

### `place=`: groups as rows

With `place="below"` the values stand in columns once, and the groups are rows. Use it if the
columns of several groups are too many for one page:

```python
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AESEV": "Severity"},
    highest="AESEV",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    across="levels",
    place="below",
    at_least="20%",
)
```

### `unit=`: count rows and not subjects

By default, a subject counts once in each row of the table. With `unit` each row of the data counts.
`percent_of="any event"` makes all events of the group 100%:

```python
safety.counts(
    adae,
    {"AESEV": "Severity"},
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    unit="events",
    percent_of="any event",
)
```

### `within=`: one block for each value

If `within` is a column of the subjects, the denominator is the number of subjects in the block:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, within="SEX", at_least="20%")
```

If it is a column of the events, the denominator stays the number of subjects in the group:

```python
safety.counts(adae, term, within="AESEV", at_least="10%")
```

For laboratory results, use `percent_of` to count only the subjects with a result at the visit:

```python
safety.counts(
    adlb,
    flags={"Above the normal range": {"ANRIND": "HIGH"}},
    within=["PARAM", "AVISIT"],
    percent_of=["PARAM", "AVISIT"],
    where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISITN": ">1"},
).stats("n/N (%)")
```

### `levels=`: order, names and combined values

The values that you name are always shown, in your order, also with a count of 0. A list on the
right combines terms:

```python
special = {
    "Itching": ["Pruritus", "Application site pruritus", "Pruritus generalised"],
    "Rash": ["Rash", "Rash pruritic", "Rash maculo-papular", "Rash erythematous"],
    "Severe allergic reaction": "Anaphylactic reaction",
}
safety.counts(adae, {"AEDECOD": "Special event"}, levels={"AEDECOD": special})
```

`levels` also sets the order and the names of the groups:

```python
doses = {"TRT01A": {"81 mg": "High Dose", "54 mg": "Low Dose", "Placebo": "Placebo"}}
safety.counts(adae, term, levels=doses, at_least="15%")
```

A numeric comparison makes categories of a number:

```python
safety.counts(
    adsl,
    {"AGE": "Age (years)"},
    levels={"AGE": {"Below 65": "<65", "65 to 74": range(65, 75), "75 or more": ">=75"}},
)
```

The reasons belong to one status only. A dictionary with the name of this row lists the reasons that
stand below it:

```python
safety.counts(
    adsl,
    {"EOSSTT": "Status", "DCSREAS": "Reason"},
    levels={
        "EOSSTT": {"Completed": "COMPLETED", "Discontinued": "DISCONTINUED"},
        "DCSREAS": {
            "Discontinued": {
                "Adverse event": "Adverse event",
                "Withdrawal": "Withdrawal by subject",
                "Other reason": [
                    "Study terminated by sponsor",
                    "Protocol violation",
                    "Lack of efficacy",
                    "Death",
                    "Physician decision",
                    "Lost to follow-up",
                ],
            }
        },
    },
    missing=False,
)
```

### `missing=`: show missing values

The causality is missing for four events of two subjects. The row `Missing` counts the subjects, and
`events` the events. Set another label:

```python
safety.counts(adae, {"AEREL": "Related to study drug"}, missing="No answer").stats(
    ["n (%)", "events"]
)
```

`False` removes the row. A note then gives the number of events:

```python
safety.counts(adae, {"AEREL": "Related to study drug"}, missing=False)
```

### `pool=`: add a combined group

```python
safety.counts(
    adcm,
    {"CMCLAS": "Medication class"},
    pool={"Any dose": ["Low Dose", "High Dose"]},
)
```

### `total=`: add a total column

```python
safety.counts(addv, deviations, total=True)
```

With your own label:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, total="All patients", at_least="15%")
```

If the values of the last column stand in columns, a dictionary adds a column with the number of
subjects that are 100% in each row. Here these are the subjects of the low dose with a value of the test:

```python
low_dose = ts.subject_data(
    adsl, id="USUBJID", where={"SAFFL": "Y", "TRT01A": "Low Dose"}
)
low_dose.counts(
    pd.read_csv("data/adlbgr.csv"),
    {"PARAM": "Laboratory test", "ATOXGR": "Worst grade"},
    highest="ATOXGR",
    across="levels",
    levels={"ATOXGR": {"Grade 0": 0, "Grade 1": 1, "Grade 2 or 3": [2, 3]}},
    percent_of="PARAM",
    total={"first column": "N"},
)
```

### `labels=`: label the columns

The columns can then be a simple list:

```python
names = {"CMCLAS": "Medication class", "CMDECOD": "Medication"}
safety.counts(adcm, ["CMCLAS", "CMDECOD"], labels=names, at_least="8%")
```

### `confidence=`: the confidence level

By default, confidence intervals have a confidence level of 95%:

```python
safety.counts(adae, term, confidence=0.90, at_least="15%").stats(
    "n (%) (ci)"
)
```

### Other studies and Polars

The function works for events of any study, such as injuries, and with Polars data frames. This example counts 220 injuries of 240 players:

```python
import polars as pl

ts.counts(
    pl.read_csv("data/injuries.csv"),
    {"body_part": "Injured part"},
    id="player",
    out_of=pl.read_csv("data/players.csv"),
    by="sport",
    top_rows={"Any injury": "any"},
)
```

### Errors

Subjects without an event are not in the data frame of the events. Without `out_of`, the
denominator is unknown:

```{.python .error}
ts.counts(adae, term, id="USUBJID")
```

The order of values such as `MILD` and `SEVERE` is unknown too. The message shows how to set it:

```{.python .error}
safety.counts(adae, {"AEDECOD": "Adverse event", "AESEV": "Severity"}, highest="AESEV")
```

A column with the number of subjects stands beside other columns, so it needs `across="levels"`:

```{.python .error}
safety.counts(adae, term, total={"first column": "N"})
```
