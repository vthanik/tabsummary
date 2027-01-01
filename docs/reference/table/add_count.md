{{signature}}

A subject counts once in each row, however many records it has. The same step counts the values of a column of
the subjects, such as the sex, and the terms of records, such as adverse events.

## See also

| | |
|---|---|
| [`table`](../table.md) | What stands beside each other, and what 100 % is |
| [`Table.add_summary`](add_summary.md) | Statistics of a numeric column |
| [`Table.add_rate`](add_rate.md) | Events for the time at risk |
| [`Table.add_part`](add_part.md) | Rows from another data frame, or below a heading of their own |
| [`Table.add_comparison`](add_comparison.md) | Differences, ratios and p-values |
| [Adverse events and other events](../../guide/events.md) | User guide |

## Parameters

`variables`
:   Column to count, with a row for each of its values.

    - One column, for example `add_count("SEX")`.
    - Several columns, for example `add_count("SEX", "RACE")`: one below the other. All other words of the call
      then act on each of them.
    - No column, only a `label`: one row with all subjects who have a record that meets `where`.

    A value that nobody has is not shown, unless you name it in `levels` of the [table](../table.md). Missing
    values get their own row "Missing" at the end, because 100% is N. With `percent_of="non-missing"` they are not
    in the 100%, and this row is not printed.

`inside`
:   The column in which this one stands, for example `add_count("AEDECOD", inside="AEBODSYS")` for the terms
    within their class. A list has the outermost one first: `inside=["REGION", "COUNTRY"]`. Each row counts a
    subject once, so a class is not the sum of its terms. A class where nobody has a term has no row below it,
    unless `levels=` names the empty value too, for example `"Not coded": None`.

    `add_count("AEBODSYS", "AEDECOD")` without `inside` stops, because each term belongs to one class and two
    lists below each other are seldom meant. If you want them, write two steps.

`rows`
:   Several rows in one call. Each has its text and its condition, for example
    `rows={"Any event": {}, "Serious": {"AESER": "Y"}}`. `{}` counts all records of the table. `where` in the same
    call acts on all of these rows.

`label`
:   Text of the row, for example `label="Any adverse event"`. Needed if you name no column.

    With a column, it replaces the heading above the values. `label=""` leaves that heading out. Default: the
    label of the column.

`stats`
:   What stands in a cell, written as it should read.

    - `"n (%)"`: number and percentage of subjects. `"n"` and `"%"` print only one of them.
    - `"n/N (%)"`: also the number of subjects that is 100 %.
    - `"events"`: number of records, also repeated ones of one subject. Together:
      `"n (%) [events]"`.
    - `"% (ci)"`: percentage with its 95% confidence interval. The level and the method stand in the word, for
      example `"% (90% exact ci)"`. [All methods](#an-interval-for-the-percentage).
    - `"cumulative n"` and `"cumulative %"`: this row and all rows above it.

    One text gives one row for each value, a list gives several, for example `["n", "%"]`. The keys of a
    dictionary are your own labels, for example `{"Subjects": "n (%)", "Events": "events"}`.

    With braces you also set the decimals: `"{n} ({percent:.2f}%)"`.

`where`
:   Counts only these records in this row, for example `where={"AESER": "Y"}` for serious events. The conditions
    are written as in [`table`](../table.md). With several columns, the same record must meet all of them. N
    stays the same. Default: all records of the table.

`percent_of`
:   What 100 % is in these rows, if it differs from the table: `"N"`, `"non-missing"`, `"with a record"`,
    `"row"`, or a column. [What each of them means](../table.md#percent_of-what-100-is).

`at_risk`
:   Rows for an event that only some subjects can have. The key is the text of the row, and the value says who can
    have the event, for example `at_risk={"Prostatitis": {"SEX": "M"}}`. The percentage is then based on the men
    of each treatment, and a note says so.

    Use columns of the subjects in the condition. Somebody else with the event is not counted, and a note gives the
    number, because the data or the condition may be wrong. The condition also holds for the rows below this one,
    for example the terms of a class or the grades of a term. All other rows stay as they are.

`at_least`
:   Prints only rows that reach this limit in at least one treatment.

    - A percentage, for example `at_least="5%"`.
    - A number of subjects, for example `at_least=10`.
    - A function that gets a row and returns `True` or `False`, for example
      `at_least=lambda row: row.percent["High Dose"] >= 10`. A row has `row.label`, `row.n["High Dose"]` and
      `row.percent["High Dose"]`.

    With several columns the limit applies to the terms. A class prints if one of its terms does, and still counts
    all of its subjects. **A class above the limit is missing if each of its terms is below it.** A total takes
    no part. A note names the limit. Default: all rows.

`sort`
:   Order of the rows.

    - `"frequency"`: the most frequent first, over all treatments. Within a class, the terms are sorted too.
    - The heading of one treatment, for example `sort="High Dose"`: the most frequent there first.

    Classes that `levels` puts in order keep this order, and only the terms inside them are sorted.

    Default: the order of `levels`, or the order [from the data](../../guide/order.md#set-the-order-of-the-values),
    which is alphabetical for most texts.

## Examples

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
```

### Count the values of a column

```python
safety.table(labels={"SEX": "Sex", "RACE": "Race"}).add_count("SEX", "RACE")
```

### `label=`: one row for all subjects with a record

```python
safety.table(adae).add_count(label="Any adverse event")
```

### `where=`: a row for some records

```python
(
    safety.table(adae).add_count(
        rows={
            "Any adverse event": {},
            "Severe": {"AESEV": "SEVERE"},
            "Possibly related": {"AEREL": ["POSSIBLE", "PROBABLE"]},
        }
    )
)
```

### Two columns, `sort=` and `at_least=`

The terms stand inside their class. Only terms that at least 12% of a treatment had are shown, the most frequent
first:

```python
events = safety.table(
    adae, labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"}
)
events.add_count("AEDECOD", inside="AEBODSYS", at_least="12%", sort="frequency")
```

A limit in one treatment, and its order:

```python
events.add_count(
    "AEDECOD",
    at_least=lambda row: row.percent["High Dose"] >= 15,
    sort="High Dose",
)
```

### `stats=`: what stands in a cell

Subjects and events in one cell:

```python
events.add_count("AEDECOD", stats="n (%) [events]", at_least="20%")
```

One row for each, with your own labels:

```python
events.add_count(
    "AEDECOD", stats={"Subjects": "n (%)", "Events": "events"}, at_least="20%"
)
```

Cumulative numbers add up the rows from the top:

```python
(
    safety.table(columns=["TRT01A", "statistics"]).add_count(
        "AGEGR1", stats=["n", "%", "cumulative %"]
    )
)
```

### An interval for the percentage

The default is the Wilson method, which is accurate in small groups too:

```python
safety.table().add_count("SEX", stats="% (ci)")
```

Analysis plans often ask for the exact method. The level stands in front of it:

```python
safety.table().add_count("SEX", stats="n, % (90% exact ci)")
```

| Word | Method |
|---|---|
| `wilson` | Wilson score interval, the default |
| `exact` | Clopper-Pearson. Never too narrow, often wider than needed |
| `wald` | Normal approximation. Inaccurate in small groups and near 0 % and 100 % |
| `jeffreys`, `agresti-coull` | Close to Wilson |
| `mid-p` | Close to the exact method, but narrower |
| `wilson corrected`, `wald corrected` | With a continuity correction, a little wider |

A note below the table names the method.

### `percent_of=`: another 100 % for some rows

A reason exists only for subjects who stopped early, so 100 % of the reasons are the subjects with a value:

```python
(
    safety.table(labels={"EOSSTT": "Status", "DCSREAS": "Reason"})
    .add_count("EOSSTT")
    .add_count("DCSREAS", percent_of="non-missing", sort="frequency")
)
```

### `at_risk=`: events that only some subjects can have

```python
admh = pd.read_csv("data/admh.csv")
(
    safety.table(admh, where={"MHDECOD": ["Hypertension", "Benign prostatic hyperplasia"]})
    .add_count("MHDECOD", at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}})
)
```

### Errors

A column with a typing mistake:

```{.python .error}
safety.table(adae).add_count("AEDECODE")
```

`N` in place of `n`:

```{.python .error}
safety.table().add_count("SEX", stats="N (%)")
```

A limit without a percent sign:

```{.python .error}
safety.table(adae).add_count("AEDECOD", at_least=0.05)
```

Grades are ordered, so a subject belongs in one row. Say which grade counts:

```{.python .error}
cancer = ts.subject_data(
    pd.read_csv("data/cancer_adsl.csv"), id="USUBJID", by="TRT01P"
)
print(cancer.table(pd.read_csv("data/cancer_adae.csv")).add_count("AETOXGR"))
```
