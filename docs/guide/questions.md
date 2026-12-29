# Questions and mistakes

The package stops when a table could be wrong. The message says what is wrong and what to write.
These are the ones that people meet first.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
```

## A name is not in the data

```{.python .error}
ts.summary(lung, ["Age"], by="sex")
```

Column names are read letter by letter, so `Age` is not `age`.

## A word that the package does not know

```{.python .error}
ts.summary(lung, ["age"], by="sex").stats("mean (stdev)")
```

[All words for a cell](stats.md).

## The group to compare with

```{.python .error}
safety.summary(["AGE"]).compare("placebo")
```

Write it as it stands in the heading of the table.

## The table with everybody is missing

```{.python .error}
ts.counts(adae, {"AEDECOD": "Term"}, id="USUBJID")
```

People without an adverse event are not in the list of adverse events. Say who they are:
`out_of=adsl`, or start with `ts.subject_data`.

## Two rows for one person

```{.python .error}
ts.subject_data(pd.concat([adsl, adsl.head(2)]), id="USUBJID", by="TRT01A")
```

The table of the subjects has one row for each. `.drop_duplicates()` helps only if the rows are
really equal, so look at them first.

## An empty value in a yes or no column

```{.python .error}
adsl["DIED"] = adsl["DTHFL"].where(adsl["DTHFL"] == "Y")
ts.model(adsl, kind="logistic", event={"DIED": "Y"}, predictors=["AGE"])
```

Empty can mean "no" or "nobody knows". Only you can say it.

## Questions

**Why is the percent not of the whole group?** In `summary`, 100% is everybody with a value. Write
`percent_of="group"` for the whole group. The note below the table always says which one it is.

**Why is my p-value different from R?** R and SAS have some different defaults, and
this package follows SAS. [The list](proof.md#where-we-differ-from-sas-or-r).

**Can I change the test after I see the data?** You can, but the p-value then says less than it
seems to. Decide before you look, and write it in your plan.

**Does it change my data?** No. It reads them.

**How large may the data be?** A table over time with 100,000 rows takes about a second,
and so does an MMRM with 1,000 patients and 9 visits.

**Where do I report a mistake?** Send the call, what came out, and what you expected. A small
made-up data frame is best. Never send data of real patients.

### Does it work with Polars?

Yes. Read your file with Polars instead of pandas. Everything else is written in the same way:

```python
import polars as pl

patients = pl.read_csv("data/lung.csv")
table = ts.summary(patients, {"age": "Age (years)"}, by="sex")
table
```

The kind of table that you put in is the kind that you get back. Here `.frame` (the table as you see
it) is a data frame of Polars:

```python
table.frame
```

It is the same with `.numbers` (every number, not rounded) and with each table in `.tables`. So you
can go on with the words of Polars:

```python
table.numbers.filter(pl.col("statistic") == "mean").select("group", "value")
```

If you put in a pandas data frame, all of them are pandas data frames. [More about what comes
out](../reference/results.md#pandas-and-polars).
