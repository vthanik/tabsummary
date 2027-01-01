# Order, names and combined groups

`levels` changes the rows and the columns of a table, and your data stay as they are. It sets the order of the
values, gives them names, combines them, and makes categories of a number. Write it in `ts.subject_data` for all
tables, or in `.table()` for one table.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
patients = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
```

## Set the order of the values

Write a list. The table prints these values, in this order:

```python
patients.table(
    levels={"TRT01A": ["High Dose", "Low Dose", "Placebo"], "SEX": ["M", "F"]}
).add_count("SEX")
```

Without `levels`, the order is the first of these that applies:

1. The order stored in the column, such as a pandas `Categorical`.
2. A column with numbers for the same variable. Its name has the ending N or NUM: `TRT01A` follows `TRT01AN`, and
   `VISIT` follows `VISITNUM`. A long name is shortened: `AVALCAT1` follows `AVALCA1N`. If a value has several
   numbers, the most frequent one is used.
3. Alphabetical order, with numbers sorted by size: Week 2 comes before Week 10.

If the numbers are in a column with another name, write that name: `levels={"VISIT": "DAY"}` sorts the visits by the
column `DAY`. This works in `.table()` and in `ts.subject_data`.

**The most frequent value first.** This belongs to one step, so it is written there. `"frequency"` counts the
subjects of all treatments together. A heading, such as `sort="High Dose"`, sorts by that column only:

```python
patients.table(adae).add_count("AEDECOD", sort="frequency", at_least="15%")
```

## Change the names of the values

Use a dictionary: the name to print first, then the value in the data.

```python
patients.table(levels={"SEX": {"Women": "F", "Men": "M"}}).add_count("SEX")
```

## Combine two values

A list of values combines them under one name:

```python
patients.table(
    levels={"RACE": {"White": "White", "Another": ["Black", "American Indian"]}},
    labels={"RACE": "Race"},
).add_count("RACE")
```

The same works for the columns of the table. Name a value twice to keep its own column beside the combined one:

```python
patients.table(
    levels={
        "TRT01A": {
            "Placebo": "Placebo",
            "Low dose": "Low Dose",
            "High dose": "High Dose",
            "Any dose": ["Low Dose", "High Dose"],
        }
    },
    total=True,
).add_summary("AGE", stats="mean (sd)")
```

`total=True` adds a column with all subjects of the groups in the table. A subject in two columns counts once in it.

## Make categories of a number

A comparison turns a number into a category. `range(65, 75)` means from 65 to below 75, so 74.5 belongs to it:

```python
ages = {"Below 65": "<65", "65 to 74": range(65, 75), "75 or older": ">=75"}
patients.table(levels={"AGE": ages}, labels={"AGE": "Age (years)"}).add_count("AGE")
```

- A subject may fit only one category. If two overlap, such as `<=65` and `>=65`, the table stops with an error.
- A note below the table counts the subjects who fit no category.
- `None` stands for a missing value: `{"Unknown": None, "Below 65": "<65"}`.
- Texts have conditions too: `{"White": "White", "Another race": "!=White"}`, or `{"Died": "not missing"}`.
  [All conditions](#select-rows-with-where)
- The same categories work in `columns`, `sections`, `subgroups` and `pages`.
- `add_summary("AGE")` in the same table still uses the numbers.

## Show a category without subjects

Every value in `levels` is printed, with 0 if no subject has it:

```python
patients.table(
    levels={"RACE": ["White", "Black", "American Indian", "Asian"]}
).add_count("RACE")
```

A value that is in the data and not in the list is left out, and a note below the table says how many subjects have
one.

## Put the missing values first or last

The row "Missing" stands at the bottom, whatever `sort` says about the other rows. To give it another place, write
`None` in `levels`, for example `["Y", None]`. In a dictionary it also gets a name:

```python
patients.table(
    levels={"DTHFL": {"Alive": None, "Died": "Y"}},
    labels={"DTHFL": "Status at the end"},
).add_count("DTHFL")
```

Here, an empty cell means that the patient did not die.

Missing values have a percent, because 100% is N. With `percent_of="non-missing"` in `add_count`, 100% is the number
of subjects with a value. The cells then show this number, and the row "Missing" is not printed:

```python
patients.table(labels={"DCSREAS": "Reason for leaving the study"}).add_count(
    "DCSREAS", sort="frequency", percent_of="non-missing"
)
```

## Select rows with `where`

The same conditions work in `ts.subject_data`, in `.table()` and in every step with `where`.
[What `where` does in each place](subjects.md#what-changes-n)

| Condition | Meaning |
|---|---|
| `{"SEX": "F"}` | Equal to this value |
| `{"RACE": ["White", "Black"]}` | One of these values |
| `{"AGE": ">=65"}` | At least 65 |
| `{"AGE": ">=18, <65"}` | Both comparisons are true |
| `{"AGE": range(18, 65)}` | The same: from 18 to below 65 |
| `{"AGE": ["<18", ">=65"]}` | One of the comparisons is true |
| `{"SEX": "F", "AGE": ">=65"}` | Both columns meet their condition |
| `{"DTHFL": None}` | The value is missing |
| `{"DCSREAS": ["Death", None]}` | This value, or missing |
| `{"DTHFL": "not missing"}` | There is a value |
| `{"RACE": "!=White"}` | Any other value, also a missing one. A note says how many of them are counted |
| `{"RACE": ["!=White", "!=Black"]}` | None of these values |
| `{"TRTSDT": ">=2013-01-01"}` | On or after this date. [More on dates and times](#select-dates-and-times) |
| `{"CLOCK": ">=2024-03-04 08:30"}` | From this date and time |
| `{"TIME": ">=08:30"}` | From this time of the day |

- In one text, a comma means "and". In a list, the parts mean "or". A list of `!=` leaves out all of its values, and
  it cannot also hold values to select.
- The comparisons are `>`, `>=`, `<` and `<=`. For an equal number, write the number: `{"AGE": 65}`.
- `where` reads the values of the data, and the names from `levels` do not matter. Upper and lower case differ.
- A missing value does not meet a comparison. A partial date in the data, such as `2013`, does not meet a limit with
  a month or a day, and a warning says so.

A value that the column never holds stops the table, because it is usually a typing error:

```{.python .error}
patients.table().add_count("SEX", where={"RACE": "white"})
```

If the value is right and nobody has it yet, name it in `levels`, for example
`levels={"RACE": ["White", "Black", "American Indian", "Asian"]}`. The count is then 0.

### Select dates and times

The column can hold real dates and times, or text such as `2024-03-04`, `2024-03-04 08:30` or `08:30`.
Write the year first, and the time with 24 hours:

| Condition | Rows that are kept |
|---|---|
| `{"TRTSDT": ">=2013-01-01"}` | On this day or later |
| `{"TRTSDT": ">=2013-01-01, <2013-07-01"}` | From January to June 2013 |
| `{"TRTSDT": "<=2013-06"}` | Up to the end of June 2013 |
| `{"CLOCK": ">=2024-03-04 08:30"}` | From 08:30 on this day |
| `{"CLOCK": ">=2024-03-04 08:30, <2024-03-04 12:00"}` | Between two times on this day |
| `{"CLOCK": ">=2024-03-04, <=2024-03-04"}` | The whole day, if the column also holds the time |
| `{"TIME": ">=08:30"}` | From 08:30 on any day. The column holds only the time |
| `{"TIME": ["<08:00", ">=20:00"]}` | At night: before 08:00, or from 20:00 |

This table shows the drug levels between 08:30 and 09:30 on the first day:

```python
levels = pd.read_csv("data/twodoses.csv")
drug = ts.table(
    levels,
    id="SUBJECT",
    columns="FORM",
    sections="HOUR",
    where={"CLOCK": ">=2024-03-04 08:30, <=2024-03-04 09:30"},
    labels={"HOUR": "Hours after the dose", "LEVEL": "Drug level"},
)
drug.add_summary("LEVEL", stats="mean (sd)")
```

For the same hours on every day, you need a column with only the time. In this file, `CLOCK` is text, and the time
starts at the 12th character:

```python
levels["TIME"] = levels["CLOCK"].str[11:]
morning = ts.table(
    levels,
    id="SUBJECT",
    columns="FORM",
    sections="HOUR",
    where={"TIME": ">=08:30, <=09:30"},
    labels={"HOUR": "Hours after the first dose", "LEVEL": "Drug level"},
)
morning.add_summary("LEVEL", stats="mean (sd)")
```

If `CLOCK` holds real dates and times, write `levels["CLOCK"].dt.time` instead.

A limit covers all of the unit that you write. `"<=08:30"` keeps 08:30:45 too, and `">08:30"` starts at
08:31. Write the seconds for an exact limit: `">08:30:00"`.
