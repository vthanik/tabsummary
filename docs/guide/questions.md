# Common errors and questions

The package raises an error when an input is ambiguous or the table could be wrong. The message states the
problem and how to correct it. These are the most common cases:

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
```

## A column name is not in the data

```{.python .error}
ts.summary(lung, ["Age"], by="sex")
```

Column names are case-sensitive: `Age` is not `age`.

## An unknown statistic

```{.python .error}
ts.summary(lung, ["age"], by="sex").stats("mean (stdev)")
```

[All statistics](precision.md#all-statistics-with-formula-and-default-format)

## An unknown reference group

```{.python .error}
safety.summary(["AGE"]).compare("placebo")
```

Write the group exactly as it appears in the column heading.

## The denominator is missing

```{.python .error}
ts.counts(adae, {"AEDECOD": "Preferred term"}, id="USUBJID")
```

Subjects without an adverse event have no row in the adverse event data, so the denominator is unknown.
Name the data set with all subjects in `out_of`, here `out_of=adsl`, or start with `ts.subject_data`.

## Several rows for one subject

```{.python .error}
ts.subject_data(pd.concat([adsl, adsl.head(2)]), id="USUBJID", by="TRT01A")
```

The subject-level data must have one row per subject. Look at the rows first. `.drop_duplicates()` is
correct only if they are identical.

## A missing value in the outcome

```{.python .error}
adsl["DIED"] = adsl["DTHFL"].where(adsl["DTHFL"] == "Y")
ts.model(adsl, kind="logistic", event={"DIED": "Y"}, predictors=["AGE"])
```

A missing value can mean "no event" or "unknown". Only you can decide which one applies.

## Questions

**Why are the percentages not based on the whole group?** In `summary`, the default denominator is the
number of subjects with a non-missing value. Use `percent_of="group"` for the whole group. The footnote
below the table states the denominator.

**Why does my p-value differ from R?** Some defaults of R and SAS differ, and this package follows SAS.
[See the list of differences](proof.md#where-we-differ-from-sas-or-r).

**Can I change the test after I have seen the data?** The code allows it, but the p-value then no longer has
its stated meaning. Choose the test in advance and document it in the analysis plan.

**Does the package change my data?** No. It only reads them.

**How large can the data be?** A table over time with 100,000 rows takes about one second, and so does an
MMRM with 1,000 patients and 9 visits.

**How do I report a problem?** Open an issue on
[GitHub](https://github.com/vthanik/tabular-summary/issues) with the call, the output and the result that
you expected. Use a small simulated data frame. Never send data of real patients.

### Does the package work with Polars?

Yes. Read the file with Polars instead of pandas. The rest of the code is the same:

```python
import polars as pl

patients = pl.read_csv("data/lung.csv")
table = ts.summary(patients, {"age": "Age (years)"}, by="sex")
table
```

The results have the same type as the input. Here `.frame`, the table as shown, is a Polars data frame:

```python
table.frame
```

The same applies to `.numbers`, which has all results without rounding, and to each table in `.tables`. You
can continue with Polars expressions:

```python
table.numbers.filter(pl.col("statistic") == "mean").select("group", "value")
```

With a pandas data frame as input, all of them are pandas data frames. [More about the
results](../reference/results.md#pandas-and-polars).
