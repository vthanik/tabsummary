{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose what stands in a cell |
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Compare the groups |
| [`subject_data`](subject_data.md) | Say once who the subjects are, for many tables |
| [`summary`](summary.md) | Describe the subjects, one row for each |
| [Adverse events and other events](../guide/events.md) | The guide to it |

## Parameters

`data`
:   The table of the events, from pandas or Polars, with one row for each event. It can also hold
    medicines, diagnoses, injuries or laboratory results. One person can have many rows, and people
    without an event are not in it.

`columns`
:   What stands in the lines, from the wide word to the narrow one.

    - One column, `{"AEDECOD": "Adverse event"}`: one line for each term. The name in your data
      stands first, your text for the heading second.
    - Two or more, `{"AEBODSYS": "Class", "AEDECOD": "Adverse event"}`: the terms stand below their
      class. Each line counts a person once, so a class is not the sum of its terms.
    - A list, `["AEBODSYS", "AEDECOD"]`: the heading is the label of the column, or its name.

    You can leave it out if you write `flags=`.

`by`
:   The column that holds the groups, for example the treatment. It is a column of the people, and
    not of the events, so that somebody without an event is also in a group.

    - One name: `by="TRT01A"`.
    - Two names, `by=["TRT01A", "SEX"]`: two headings, the first one above the second.

    If you leave it out, the table has one column with everybody. After `ts.subject_data` the groups
    are known, and `by=` in the call changes them for this table only.

`id`
:   The column that names the person. Both tables must have it. With it, a person who has the same
    event three times counts once.

    After `ts.subject_data` you need it only if the table of the events has another name for the
    person.

`out_of`
:   The table with all people, also those without an event. N, the groups and the 100% come from it.
    If a person has several rows in your data and you forget it, the call stops, because nobody can
    know the 100%.

    After `ts.subject_data` you do not need it.

`flags`
:   A line for each question. Your text stands first, then what must be true for the event:
    `flags={"Serious": {"AESER": "Y"}}`.

    What you can write as a condition:

    - Nothing, `{}`: any event.
    - One value: `{"AESEV": "SEVERE"}`.
    - One of several values: `{"AEREL": ["POSSIBLE", "PROBABLE"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"ASTDY": "<=28"}`. Two rules together:
      `{"ASTDY": ">=1, <=28"}`.
    - An empty cell: `{"AEREL": None}`. In a list, `["PROBABLE", None]`, it counts beside the
      others, and a note says how many rows were empty.

    With two columns in one condition, the same event must fulfil both. With `columns`, the terms
    stand below each question.

`where`
:   Which events are used: `where={"TRTEMFL": "Y"}`. The conditions are those of `flags=`. The
    people stay the same, so N and the 100% do not change.

    It looks only at the table of the events. To pick people, write `where=` in
    [`ts.subject_data`](subject_data.md).

`within`
:   Repeats all lines for each value of this column, with the value as a heading. A list makes
    blocks inside blocks. What 100% is depends on the column:

    - A column of the people, `within="SEX"`: the women of the group in the block of the women.
    - A column of the events, `within="AESEV"`: everybody in the group, in each block.

`highest`
:   Counts each person once, at the highest value of this column, for example the worst severity:
    `highest="AESEV"`. Somebody with a mild and a severe rash is then only in the line "Severe", and
    the lines below a term add up to the term.

    - Make it the last of the columns, `{"AEDECOD": "Adverse event", "AESEV": "Severity"}`: the
      severities stand below each term, and each person counts once for each term.
    - Make it the only column: each person counts once in the whole table.
    - Or use it in the conditions of `flags=`: each person counts there with the worst event only.

    The package must know the order. Numbers such as grades 1 to 5 have one. For words write it in
    `levels=`, from the lowest to the highest. Do the same for numbers below and above 0, such as a
    change from the first visit: `{"CHG": {"30 or less": "<=30", "Above 30": ">30"}}`.

`lowest`
:   The same with the lowest value, for example to find who had a low laboratory result at any
    visit: `lowest="ANRIND"`. The order in `levels=` also goes from the lowest to the highest. Write
    `highest=` or `lowest=`, not both.

`top_rows`
:   Lines above the list. Your text stands first, then one of these words:

    - `"any"`: people with one event or more.
    - `"events"`: the number of all events, also the second and third of a person.
    - `"none"`: people without an event.
    - `"n"`: the number of people alone, without a percent and without grades below it. In a block of
      `within=` it is the N of the block, for example of one laboratory test.
    - `{"SITEID": "distinct"}`: the number of distinct values of a column: a value that comes ten
      times counts once. It looks in your data
      first, then in the table of the people.

    `{"Any adverse event": "any", "Number of events": "events"}` gives two lines. `where=` changes
    them, but `at_least=` and `keep=` do not: they count all events, also those of lines that are
    not shown.

`sort`
:   The order of the lines. If you write nothing, the line with the most people stands first,
    counted over all groups.

    - The name of a group, `"High Dose"`: most people in this group first.
    - `"events"`: most events first.
    - `"alphabet"`: from A to Z.
    - The name of a column with numbers, such as the usual order of the classes: the smallest first.
    - A list, `["High Dose", "events"]`: the second word decides if two lines are equal in the
      first.
    - A dictionary, `{"AEBODSYS": "alphabet", "AEDECOD": "High Dose"}`: a rule for each column.

    Lines that are still equal stand from A to Z, and the line for empty values is always the last.
    A column in `levels=` keeps the order that you wrote there, unless the dictionary names it.

`at_least`
:   Shows only the lines that are frequent enough in one group or more.

    - A text with a percent: `at_least="5%"`. It takes the percent that the table shows, so
      `percent_of=` and `at_risk=` count.
    - A whole number of people: `at_least=10`.

    Only the single groups count, not the columns of `total=` and `pool=`.

    The rule looks at the last column, the terms. A class stays if one of its terms stays, and it
    still counts everybody, also those with a rare term. The lines of `flags=` always stay if there
    are columns below them. A note below the table says the limit.

`others`
:   One line for all lines that `at_least=` or `keep=` leaves out: `others="Other"`. A person with
    two of them counts once in it. If there are classes, each class gets its own such line, and one line at the end joins the
    classes that are rare themselves.

`keep`
:   Your own rule for the lines, if `at_least=` is not enough. It is a small function that gets a
    line and says yes or no: `keep=lambda row: row.n["Placebo"] > 0`.

    What a line has:

    - `row.n["Placebo"]`: people in this group.
    - `row.percent["Placebo"]`: their percent, as a number from 0 to 100.
    - `row.events["Placebo"]`: events in this group.
    - `row.label`: the text of the line.

    Between the brackets stands the heading of the group. With `at_least=`, a line needs both. A
    note names the lines that your rule took away.

`percent_of`
:   Who counts as 100%.

    - `"group"`: everybody in the group, also without an event. This is the N in the heading. For
      adverse events this is the usual choice.
    - `"any event"`: everybody in the group with one event or more.
    - `"row"`: everybody in the line, so the groups of one line add up to 100%.
    - The name of a column, `"PARAM"`: everybody in the group with the same value there. For
      laboratory results these are the people who had the test. Each line must belong to one value
      of this column. So make it one of the columns or write it in `within=`.

    An example: a group has 100 people, 80 had an event and 20 had a rash. The rash is 20% with
    `"group"` and 25% with `"any event"`. The lines of `top_rows=` always take the whole group.

`at_risk`
:   For events that only some people can have, such as a disease of the prostate. The text of the
    line stands first, then who can have it:
    `at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}}`. The 100% of this line is then only the
    men, and a note says so. The other lines do not change.

    The conditions are those of `flags=`. They look first in the table of the people, because it
    also has the men without an event.

    Write the line as it stands in your data, or with its new name from `levels=`. If you joined
    several values there, write the name of the joined line.

`time_at_risk`
:   For rates: the column with the time that each person was watched, such as the days on treatment.
    It is a column of the people, one number for each: `time_at_risk="TRTDURD"`.

    A rate divides the number of events by the time of all people together. It is fair if one group
    was watched for longer than the other. Three things belong together:

    - `time_at_risk=` for the time.
    - `time_unit=` for what it counts.
    - `.stats("event rate (ci)")`, or another cell with a rate. Without it the table does not show
      one.

    The event rate counts all events, also the second and third of a person. For the time until the
    first event, add `until=`. People without a time are left out of the rates, and a note counts
    them.

`until`
:   The column of the events with the day of each one, counted from the start of the time:
    `until="ASTDY"`. Then `.stats("rate (ci)")` works. It counts people, not events, and takes the
    time of each person only until the first event. Somebody without the event gives all the time.

    It needs `time_at_risk=`, and both must count the same, for example days. An event before the
    start, with a day below 0, stops the call. An event after the end, or without a day, counts with
    the whole time, and a note says so.

`time_unit`
:   What the numbers in `time_at_risk=` and `until=` count: `"days"`, `"weeks"`, `"months"` or
    `"years"`. You must write it if you use `time_at_risk=`. A year has 365.25 days or 12 months.

`per`
:   For how many years the rate is. `per=100` means events for 100 years, for example 50 people who
    were each watched for two years. Take a larger number for rare events, so that you do not print
    0.02.

`levels`
:   The order and the names of values. It works for the lines, for the groups in `by=` and for the
    blocks in `within=`. The name of the column stands first, then one of these:

    - A list gives the order: `{"AESEV": ["MILD", "MODERATE", "SEVERE"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"AESEV": {"Mild": "MILD", "Severe": "SEVERE"}}`.
    - A list as the value joins values:
      `{"AEDECOD": {"Itching": ["Pruritus", "Pruritus generalised"]}}`. Somebody with both counts
      once.

    A value that you name prints with 0 if nobody has it, but `at_least=` and `keep=` can still take
    it away. A value that you do not name is left out, and a note counts it.

`pool`
:   One more column for groups that you join: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The
    single groups stay. Use `levels=` if you want the joined column only.

`total`
:   One more column with everybody, at the right side.

    - `True`: the heading is "Total".
    - A text: your own heading, `total="All patients"`.
    - `False`: no such column.

`missing`
:   Empty cells in `columns` are counted in a line of their own, below the others. It appears only
    if there are empty cells.

    - A text is the name of the line: `missing="No answer"`.
    - `False`: no line. A note below the table then counts the rows.

`across`
:   What stands side by side below each group. If you leave it out, everything stands below each
    other.

    - `"stats"`: each statistic has its own column, such as people and events. Choose them with
      [`.stats()`](stats.md): `.stats(["n (%)", "events"])`.
    - `"levels"`: each value of the last column has its own column, such as the severities. You need
      one more column for the lines. With `highest=`, each person counts in one of them only.

`labels`
:   The names of your columns as the reader sees them: `labels={"AEDECOD": "Adverse event"}`. A list
    in `columns` is then enough. You do not need it if your table has labels already, in
    `data.attrs["labels"]`. [Where they come from](../guide/names.md).

`confidence`
:   How sure the intervals are, as a number between 0 and 1. `0.90` gives a 90% interval. It has an
    effect only if the table shows an interval, for example with `.stats("n (%) (ci)")`.

## Examples

The data are from a public CDISC study. `adsl` has one row for each patient, `adae` one row for each
adverse event. We keep the events that began after the first dose.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
```

### Count patients with an event

A patient with three rashes counts once in the line "Rash". `out_of=` names the table with all
patients, because those without an event also belong to the 100%. `id=` is the column that both
tables have. `by=` makes the groups.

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

With [`ts.subject_data`](subject_data.md) you write these three words only once. Most examples below
start from `safety`:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
term = {"AEDECOD": "Adverse event"}
safety.counts(adae, term, at_least="15%")
```

### Two columns: a class and its terms

The wider column stands first. A class counts each patient once, so it is not the sum of its terms.

```python
terms = {"AEBODSYS": "Class", "AEDECOD": "Adverse event"}
safety.counts(adae, terms, at_least="12%")
```

### `by=`: one column, two, or none

A question can have its own groups:

```python
safety.counts(adae, term, by="SEX", at_least="15%")
```

Two columns give two headings, one above the other:

```python
safety.counts(adae, term, by=["TRT01A", "SEX"], at_least="25%")
```

Without groups there is one column:

```python
ts.counts(adae, term, id="USUBJID", out_of=adsl, at_least="15%")
```

### `flags=`: a line for each question

Your text stands first, then what must be true. An empty `{}` means any event:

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

`None` means an empty cell. Here an event without an answer counts as related:

```python
safety.counts(
    adae, flags={"Related to the drug": {"AEREL": ["POSSIBLE", "PROBABLE", None]}}
)
```

With columns, the terms stand below each question:

```python
safety.counts(adae, term, flags={"Serious": {"AESER": "Y"}})
```

### `where=`: only some events

The patients stay the same, so the 100% does not change:

```python
safety.counts(adae, term, where={"AESEV": ["MODERATE", "SEVERE"]}, at_least="8%")
```

### `top_rows=`: lines above the list

`"any"` counts the patients with an event:

```python
safety.counts(adae, term, top_rows={"Any adverse event": "any"}, at_least="15%")
```

`"events"` counts all events, also the second and third of a patient:

```python
safety.counts(adae, term, top_rows={"Number of events": "events"}, at_least="15%")
```

`"none"` counts the patients without an event:

```python
safety.counts(adae, term, top_rows={"No adverse event": "none"}, at_least="15%")
```

`"n"` is only the number. Here it is the N of each test, and 100% of its grades:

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

A column and `"distinct"` give the number of its distinct values. A site with patients in all
groups counts once in each group:

```python
safety.counts(
    adsl,
    {"SITEID": "Site"},
    top_rows={"Number of sites": {"SITEID": "distinct"}},
    at_least="12%",
)
```

### `at_least=`: only the frequent ones

A line stays if one group or more reaches this percent:

```python
safety.counts(adae, term, at_least="20%")
```

A whole number means patients:

```python
safety.counts(adae, term, at_least=18)
```

### `others=`: one line for the rare ones

```python
safety.counts(adae, term, at_least="20%", others="Any other event")
```

A patient with two rare events counts once in this line.

### `keep=`: your own rule

`keep=` is a small function that says yes or no to a line. `row.percent` has the percent of each
group. Here: more frequent with the high dose than with placebo, by 10 percentage points or more.

```python
safety.counts(
    adae,
    term,
    keep=lambda row: row.percent["High Dose"] - row.percent["Placebo"] >= 10,
)
```

`row.n` has the number of patients. With `at_least=`, a line needs both:

```python
safety.counts(
    adae,
    term,
    at_least="10%",
    keep=lambda row: row.n["Placebo"] > row.n["High Dose"],
)
```

`row.events` has the number of events:

```python
safety.counts(adae, term, keep=lambda row: sum(row.events.values()) >= 45)
```

`row.label` is the name of the line:

```python
safety.counts(
    adae,
    term,
    at_least="5%",
    keep=lambda row: row.label.startswith("Application site"),
)
```

### `sort=`: the order of the lines

If you write nothing, the most frequent line stands first, counted over all groups. The name of a
group sorts by this group:

```python
safety.counts(adae, term, at_least="12%", sort="Placebo")
```

`"events"` sorts by the number of events:

```python
safety.counts(adae, term, at_least="12%", sort="events").stats(
    "n (%) [events]"
)
```

`"alphabet"` sorts from A to Z:

```python
safety.counts(adae, term, at_least="12%", sort="alphabet")
```

A list has a second rule for lines that are equal in the first:

```python
safety.counts(adae, term, at_least="12%", sort=["Placebo", "High Dose"])
```

A dictionary has a rule for each column:

```python
safety.counts(
    adae,
    terms,
    at_least="12%",
    sort={"AEBODSYS": "alphabet", "AEDECOD": "High Dose"},
)
```

A column of numbers in your data gives your own order. Here the skin comes first:

```python
first = {
    "Skin and subcutaneous tissue disorders": 1,
    "Nervous system disorders": 2,
}
ordered = adae.assign(CLASSN=adae["AEBODSYS"].map(first).fillna(3))
safety.counts(ordered, terms, at_least="12%", sort={"AEBODSYS": "CLASSN"})
```

### `highest=`: each patient once, at the worst level

A patient with a mild and a severe rash counts only as severe. The package cannot know the order of
the words, so write it in `levels=`, from the lowest to the highest:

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

With the severity alone, each patient counts once in the whole table:

```python
safety.counts(adae, {"AESEV": "Worst severity"}, highest="AESEV", levels=severity)
```

As each patient counts once, the lines can be added up. `cumulative n` and `cumulative %` count a
line together with all lines above it. Here they say how many had "at most this severity":

```python
safety.counts(
    adae, {"AESEV": "Worst severity"}, highest="AESEV", levels=severity
).stats(["n (%)", "cumulative n (cumulative %)"])
```

Without `highest=` or `lowest=` a patient can stand in several lines, and a sum would count this
patient twice. The package then stops and says so.

A change from the first visit can be below or above 0. The order of your lines in `levels=` then
says what is higher. `adlb` has the laboratory values. Each patient counts with the highest change
of all visits:

```python
adlb = pd.read_csv("data/adlb.csv")
safety.counts(
    adlb,
    {"CHG": "Highest change of ALT (U/L)"},
    highest="CHG",
    levels={"CHG": {"10 or less": "<=10", "Above 10": ">10"}},
    where={"PARAMCD": "ALT"},
)
```

The lines of `flags=` can follow the same rule. Each patient then counts in one of the three:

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

### `lowest=`: each patient once, at the lowest level

`adlb` has the laboratory values, with "LOW", "NORMAL" or "HIGH" for each visit. Who was low at one
visit or more counts as low:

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

### `percent_of=`: what 100% is

With `"group"`, 100% is everybody in the group. This is also what you get if you write nothing.

```python
safety.counts(adae, term, at_least="15%", percent_of="group")
```

With `"any event"`, 100% is everybody with an event:

```python
safety.counts(adae, term, at_least="20%", percent_of="any event")
```

With `"row"`, 100% is everybody in the line. The groups of a line add up to 100%:

```python
safety.counts(adae, term, at_least=15, percent_of="row")
```

The name of a column means everybody with the same value there. At Week 24 many patients had left
the study. With `"PARAM"`, 100% is those who had the test:

```python
safety.counts(
    adlb,
    {"PARAM": "Test", "ANRIND": "Result"},
    where={"PARAMCD": ["CA", "K"], "AVISIT": "Week 24"},
    levels=result,
    percent_of="PARAM",
).stats("n/N (%)")
```

It can be a column of the patients. Here 100% is all women, or all men, of the group:

```python
with_sex = adae.merge(adsl[["USUBJID", "SEX"]], on="USUBJID")
safety.counts(
    with_sex,
    {"SEX": "Sex", "AEDECOD": "Adverse event"},
    at_least="25%",
    percent_of="SEX",
).stats("n/N (%)")
```

### `at_risk=`: who can have it

Only men can have a disease of the prostate. `at_risk=` names, for one line, who belongs to the
100%:

```python
safety.counts(
    adae,
    term,
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Pruritus"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats("n/N (%)")
```

Several lines, each with its own rule:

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

If the line has a new name in `levels=`, write either name:

```python
safety.counts(
    adae,
    term,
    levels={"AEDECOD": {"Enlarged prostate": "Benign prostatic hyperplasia"}},
    at_risk={"Enlarged prostate": {"SEX": "M"}},
).stats("n/N (%)")
```

### `time_at_risk=`, `time_unit=`: all events for the time

A patient who took the drug for longer had more time for an event. A rate divides the events by the
time. `time_at_risk=` is the column of `adsl` with the days of each patient, and `time_unit=` says
that it counts days. The rate is for 100 years, the time of all patients together.

```python
safety.counts(
    adae,
    term,
    time_at_risk="TRTDURD",
    time_unit="days",
    at_least="15%",
).stats(["events", "event rate (ci)"])
```

The time can be in weeks, months or years too. The rates stay the same:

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

### `until=`: only the time until the first event

After the first rash, a patient is no longer waiting for a first rash. `until=` is the column of the
events with the day of each one, counted from the first dose. `"rate"` then counts patients, not
events, and `"at risk"` is the number of patients with a known time:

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

### `per=`: for how many years

`per=1` gives the events for one year. Write 1000 for something rare.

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

### `across=`: what stands beside the groups

With `"stats"`, each statistic has its own column:

```python
safety.counts(adae, term, across="stats", at_least="15%").stats(
    ["n (%)", "events"]
)
```

With `"levels"`, each value of the last column has its own column. With `highest=`, each patient
counts only in one of them. An empty answer (`None`) counts as related here:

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

Without `highest=`, a patient with both answers counts in both columns:

```python
safety.counts(
    adae,
    {"AEDECOD": "Adverse event", "AEREL": "Relation to the drug"},
    across="levels",
    levels={"AEREL": related},
    at_least="15%",
)
```

### `within=`: a block for each value

For a column of the patients, 100% is the patients of the block:

```python
safety.counts(adae, term, within="SEX", at_least="20%")
```

For a column of the events, 100% stays everybody in the group:

```python
safety.counts(adae, term, within="AESEV", at_least="10%")
```

### `levels=`: order, names and joined values

What you name always prints, in your order, also if nobody has it. A list as the value joins terms:

```python
special = {
    "Itching": ["Pruritus", "Application site pruritus", "Pruritus generalised"],
    "Rash": ["Rash", "Rash pruritic", "Rash maculo-papular", "Rash erythematous"],
    "Severe allergic reaction": "Anaphylactic reaction",
}
safety.counts(adae, {"AEDECOD": "Special event"}, levels={"AEDECOD": special})
```

It also gives the order and the names of the groups:

```python
doses = {"TRT01A": {"81 mg": "High Dose", "54 mg": "Low Dose", "Placebo": "Placebo"}}
safety.counts(adae, term, levels=doses, at_least="15%")
```

### `missing=`: the line for empty values

For four events nobody wrote if they came from the drug. A line with the name "Missing" counts these
patients. Give the line another name:

```python
safety.counts(adae, {"AEREL": "Related to the drug"}, missing="No answer")
```

Or leave it out. A note then counts the rows:

```python
safety.counts(adae, {"AEREL": "Related to the drug"}, missing=False)
```

### `pool=`: one more column for joined groups

```python
safety.counts(adae, term, pool={"Any dose": ["Low Dose", "High Dose"]}, at_least="15%")
```

### `total=`: a column with everybody

```python
safety.counts(adae, term, total=True, at_least="15%")
```

With your own heading:

```python
safety.counts(adae, term, total="All patients", at_least="15%")
```

### `labels=`: names for your columns

Then a plain list of columns is enough:

```python
names = {"AEBODSYS": "Class", "AEDECOD": "Adverse event"}
safety.counts(adae, ["AEBODSYS", "AEDECOD"], labels=names, at_least="15%")
```

### `confidence=`: how sure an interval is

A confidence interval (CI) is the range where the true percent probably lies. It is a 95% interval
if you write nothing.

```python
safety.counts(adae, term, confidence=0.90, at_least="15%").stats(
    "n (%) (ci)"
)
```

### Other events, and Polars

The same words work for medicines, injuries or diagnoses. A table of Polars works too. Here 220
injuries of 240 players:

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

### When something is wrong

Patients without an event are not in the table of the events. Without `out_of=`, the 100% is not
known:

```{.python .error}
ts.counts(adae, term, id="USUBJID")
```

The order of words such as "MILD" and "SEVERE" is not known either. The message shows what to write:

```{.python .error}
safety.counts(adae, {"AEDECOD": "Adverse event", "AESEV": "Severity"}, highest="AESEV")
```
