# Common questions and errors

First the questions that people ask most often about such tables, then the most common errors. The examples
use these data:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
```

## How do I show a value that nobody has?

Write all values in `levels`, in the order of the table. A value without subjects gets a row with 0. Here
nobody has the ECOG score 4:

```python
ecog = {"ecog": [0, 1, 2, 3, 4]}
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog)
```

## How do I put one row with n above the categories?

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, known=True)
```

## How do I count the missing values of a number?

Categories have a row `Missing` without asking. For numbers, add `missing=True`:

```python
ts.summary(lung, {"weight_loss": "Weight loss (pounds)"}, by="sex", missing=True)
```

## Why do my percentages not add up to what I expect?

Percentages are of the subjects who have a value. To count those without a value too, so that all rows
together are 100% of the group:

```python
ts.summary(lung, {"ecog": "ECOG score"}, by="sex", levels=ecog, percent_of="group")
```

## How do I write mean ± SD, or only the median?

```python
ts.summary(lung, {"age": "Age", "weight_loss": "Weight loss"}, by="sex").stats(
    {"age": "mean ± sd", "weight_loss": "median (q1, q3)"}
)
```

## How do I change the number of decimals?

```python
ts.summary(lung, {"age": "Age"}, by="sex").precision(mean=".2f", sd=".3f")
```

[More on decimals](precision.md)

## How do I leave out one p-value?

```python
safety.summary(["AGE", "SEX"]).p_values({"SEX": False})
```

## How do I write numbers with a decimal comma?

```python
safety.summary(["AGE", "SEX"]).texts(decimal_mark=",")
```

## How do I put the most frequent category first?

```python
safety.summary({"RACE": "Race"}, sort="subjects")
```

## How do I count each subject once for each adverse event?

`counts` does it by itself. It needs one row for each event, and the subjects as the 100%:

```python
safety.counts(adae, {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"}, at_least="15%")
```

[Adverse events](events.md)

## How do I add a column for all subjects?

```python
ts.summary(lung, {"age": "Age"}, by="sex", total="All patients")
```

## How do I get the table into Word, Excel or on a slide?

The end of the file name decides. Excel and a picture need one more package each: `pip install xlsxwriter pypdfium2`.

```{.python .skip}
import tabreport as tr

table = ts.summary(lung, {"age": "Age"}, by="sex")
report = tr.Report(table).title("Table 1", "Baseline characteristics")
report.save("table-1.docx", "table-1.xlsx", "table-1.png")
```

[Files](files.md)

## How do I write m² or CO₂ in a figure?

Put the raised part between `^` and the lowered part between `~`, in `tr.markdown`. It works in every text of a
figure:

```python
import tabreport as tr

plot = ts.plot.boxplot(adsl, "BMIBL", by="TRT01P", id="USUBJID")
plot.y_axis(label=tr.markdown("BMI (kg/m^2^)"))
```

## Common errors

The package raises an error when an input is ambiguous or the table could be wrong. The message states the
problem and how to correct it. These are the most common cases.

### A column name is not in the data

```{.python .error}
ts.summary(lung, ["Age"], by="sex")
```

Column names are case-sensitive: `Age` is not `age`.

### An unknown statistic

```{.python .error}
ts.summary(lung, ["age"], by="sex").stats("mean (stdev)")
```

[All statistics](precision.md#all-statistics-with-formula-and-default-format)

### An unknown reference group

```{.python .error}
safety.summary(["AGE"]).compare("placebo")
```

Write the group exactly as it appears in the column heading.

### The denominator is missing

```{.python .error}
ts.counts(adae, {"AEDECOD": "Preferred term"}, id="USUBJID")
```

Subjects without an adverse event have no row in the adverse event data, so the denominator is unknown.
Name the data set with all subjects in `out_of`, here `out_of=adsl`, or start with `ts.subject_data`.

### Several rows for one subject

```{.python .error}
ts.subject_data(pd.concat([adsl, adsl.head(2)]), id="USUBJID", by="TRT01A")
```

The subject-level data must have one row per subject. Look at the rows first. `.drop_duplicates()` is
correct only if they are identical.

### A missing value in the outcome

```{.python .error}
adsl["DIED"] = adsl["DTHFL"].where(adsl["DTHFL"] == "Y")
ts.model(adsl, kind="logistic", event={"DIED": "Y"}, predictors=["AGE"])
```

A missing value can mean "no event" or "unknown". Only you can decide which one applies.

## More questions

**Why does my p-value differ from R?** Some defaults of R and SAS differ, and this package follows SAS.
[See the list of differences](proof.md#where-we-differ-from-sas-or-r).

**Can I change the test after I have seen the data?** The code allows it, but the p-value then no longer has
its stated meaning. Choose the test in advance and document it in the analysis plan.

**Does the package change my data?** No. It only reads them.

**How large can the data be?** A table over time with 100,000 rows takes about one second, and so does an
MMRM with 1,000 patients and 9 visits.

**How do I report a problem?** Open an issue on
[GitHub](https://github.com/vthanik/tabsummary/issues) with the call, the output and the result that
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
