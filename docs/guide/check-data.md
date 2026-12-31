# Check study data

Before the first table, look for mistakes: a date that does not exist, a record entered twice, an end before the start.
The checks on this page are the ones that papers on clinical data name most often.

You need two things: `ts.describe` for a single column, and one line of pandas or Polars to compare columns or files.

This small table of adverse events contains mistakes. `dm` holds the subjects:

```python
import pandas as pd
import polars as pl
import tabsummary as ts

dm = pd.DataFrame(
    {
        "USUBJID": ["01", "02", "03", "04", "05"],
        "RFENDTC": ["2023-08-01", "2023-08-08", "2023-09-01", "2023-09-05", "2023-09-12"],
        "DTHFL": [None] * 5,
    }
)
ae = pd.DataFrame(
    {
        "USUBJID": ["01", "01", "02", "02", "03", "04", "04", "09"],
        "AEDECOD": ["Headache", "Rash", "Nausea", "Nausea", "Sudden death", None, "Cough", "Rash"],
        "AESEV": ["MILD", "Mild", "MODERATE", "MODERATE", "SEVERE", "MILD", None, "MILD"],
        "AEOUT": ["RECOVERED"] * 4 + ["FATAL"] + ["RECOVERED"] * 3,
        "AESTDTC": [
            "2023-05-04", "2023-06", "2023-05-20", "2023-05-20", "2023-07-02", "2032-06-11",
            "2023-02-30", "2023-07-01",
        ],
        "AEENDTC": [
            "2023-05-01", "2023-06-20", "2023-05-28", "2023-05-28", "2023-07-02", None,
            "2023-06-09", "2023-07-05",
        ],
    }
)
dm_pl, ae_pl = pl.from_pandas(dm), pl.from_pandas(ae)
```

## Start with every column

```python
ts.describe(ae)
```

Four things to see here:

1. "Look at" names `Mild`, which is written in two ways, and 30 February.
2. Three columns have a missing value. For `AEDECOD`, this is a term that is not coded yet.
3. The first line counts one repeated row.
4. The last start date is in 2032.

## List the rows behind a finding

=== "pandas"

    ```python
    ae[ae["AEDECOD"].isna() | ae["AESTDTC"].isin(["2023-02-30", "2032-06-11"])]
    ```

=== "Polars"

    ```python
    ae_pl.filter(
        pl.col("AEDECOD").is_null()
        | pl.col("AESTDTC").is_in(["2023-02-30", "2032-06-11"])
    )
    ```

## Check the units of each test

One laboratory test needs one unit, but `mmol/L`, `mmol/l` and `MMOL/L` often stand side by side:

```python
lb = pd.DataFrame(
    {
        "LBTEST": ["Glucose"] * 4 + ["Potassium"] * 3,
        "LBSTRESU": ["mmol/L", "mmol/L", "mmol/l", "mg/dL", "mmol/L", "mmol/L", None],
    }
)
ts.describe(lb, "LBSTRESU", by="LBTEST")
```

## Find an end before the start

An incomplete date such as `2023-06` cannot be compared, so both programs leave it out:

=== "pandas"

    ```python
    start = pd.to_datetime(ae["AESTDTC"], format="%Y-%m-%d", errors="coerce")
    end = pd.to_datetime(ae["AEENDTC"], format="%Y-%m-%d", errors="coerce")
    ae[end < start]
    ```

=== "Polars"

    ```python
    start_pl = pl.col("AESTDTC").str.to_date("%Y-%m-%d", strict=False)
    end_pl = pl.col("AEENDTC").str.to_date("%Y-%m-%d", strict=False)
    ae_pl.filter(end_pl < start_pl)
    ```

## Find a date after the end of the study

Add the last day of each subject, then compare in the same way:

=== "pandas"

    ```python
    both = ae.merge(dm[["USUBJID", "RFENDTC"]], on="USUBJID", how="left")
    last = pd.to_datetime(both["RFENDTC"], format="%Y-%m-%d", errors="coerce")
    both[start > last]
    ```

=== "Polars"

    ```python
    last_pl = pl.col("RFENDTC").str.to_date("%Y-%m-%d", strict=False)
    ae_pl.join(dm_pl, on="USUBJID", how="left").filter(start_pl > last_pl)
    ```

## Find records that occur twice

Name the columns that together should occur only once. Both programs show all of these records, not only the second:

=== "pandas"

    ```python
    ae[ae.duplicated(["USUBJID", "AEDECOD", "AESTDTC"], keep=False)]
    ```

=== "Polars"

    ```python
    ae_pl.filter(pl.struct("USUBJID", "AEDECOD", "AESTDTC").is_duplicated())
    ```

## Find subjects who are in one file only

Here an event belongs to subject 09, who is not in the list of subjects:

=== "pandas"

    ```python
    ae[~ae["USUBJID"].isin(dm["USUBJID"])]
    ```

=== "Polars"

    ```python
    ae_pl.join(dm_pl, on="USUBJID", how="anti")
    ```

Swap the two files to see the subjects without an event. With the data of the doses in place of `ae`, these are the
subjects who never received the drug.

`ts.subject_data` checks this too, and stops:

```{.python .error}
ts.subject_data(dm, id="USUBJID").counts(ae, "AEDECOD")
```

## Compare two files that should agree

A subject with a fatal event needs a death flag. Here it is absent:

=== "pandas"

    ```python
    fatal = ae.loc[ae["AEOUT"] == "FATAL", "USUBJID"]
    dm[dm["USUBJID"].isin(fatal) & (dm["DTHFL"] != "Y")]
    ```

=== "Polars"

    ```python
    fatal_pl = ae_pl.filter(pl.col("AEOUT") == "FATAL")
    dm_pl.join(fatal_pl, on="USUBJID", how="semi").filter(
        pl.col("DTHFL").ne_missing("Y")
    )
    ```

## Find an absent visit

A visit that did not take place is not an empty cell. The row does not exist, so no count of missing values finds it:

```python
visits = pd.DataFrame(
    {
        "USUBJID": ["01", "01", "01", "02", "02", "03", "03", "03"],
        "VISIT": ["Week 0", "Week 4", "Week 8", "Week 0", "Week 8", "Week 0", "Week 4", "Week 8"],
    }
)
```

=== "pandas"

    ```python
    grid = pd.crosstab(visits["USUBJID"], visits["VISIT"])
    grid[(grid == 0).any(axis=1)]
    ```

=== "Polars"

    ```python
    visits_pl = pl.from_pandas(visits)
    planned = visits_pl.select(pl.col("USUBJID").unique()).join(
        visits_pl.select(pl.col("VISIT").unique()), how="cross"
    )
    planned.join(visits_pl, on=["USUBJID", "VISIT"], how="anti")
    ```

## Find a code with two names

A visit number and a visit name belong together. This lists each number with more than one name. In these data there is
none:

=== "pandas"

    ```python
    vs = pd.read_csv("data/vs.csv")
    names = vs.groupby("VISITNUM")["VISIT"].nunique()
    names[names > 1]
    ```

=== "Polars"

    ```python
    vs_pl = pl.read_csv("data/vs.csv", infer_schema_length=None)
    vs_pl.group_by("VISITNUM").agg(pl.col("VISIT").n_unique().alias("names")).filter(
        pl.col("names") > 1
    )
    ```

Use the same lines for `LBTESTCD` and `LBTEST`, or `PARAMCD` and `PARAM`.

## See what changed between two versions of a file

The new file has one row more and one changed value. Compare the subjects first, then the values:

=== "pandas"

    ```python
    new = pd.concat([dm, dm.tail(1).assign(USUBJID="06")], ignore_index=True)
    new.loc[1, "RFENDTC"] = "2023-08-18"

    both = dm.merge(new, on="USUBJID", how="outer", suffixes=("_old", "_new"), indicator=True)
    both[(both["_merge"] != "both") | (both["RFENDTC_old"] != both["RFENDTC_new"])]
    ```

=== "Polars"

    ```python
    new_pl = pl.from_pandas(new)
    dm_pl.join(new_pl, on="USUBJID", how="full", suffix="_new").filter(
        pl.col("RFENDTC").ne_missing(pl.col("RFENDTC_new"))
    )
    ```

## What these checks do not replace

They find mistakes in the values. They do not test the rules of CDISC or the FDA: use the validation software of your
organization for that. Report a mistake to data management. Do not repair it in the program.

The checks follow these papers:

- [20 ways of detecting raw data issues](https://pharmasug.org/proceedings/2017/PO/PharmaSUG-2017-PO06.pdf) (PharmaSUG 2017)
- [The most common issues in submission data](https://pharmasug.org/proceedings/2015/SS/PharmaSUG-2015-SS06.pdf) (PharmaSUG 2015)
- [Common programming errors in CDISC data](https://pharmasug.org/proceedings/2017/DS/PharmaSUG-2017-DS15.pdf) (PharmaSUG 2017)
- [An approach to track data issues](https://pharmasug.org/proceedings/2018/AD/PharmaSUG-2018-AD18.pdf) (PharmaSUG 2018)
