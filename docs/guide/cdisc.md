# ADaM and SDTM data

The package has no built-in variable names. You write the names of your own variables, so ADaM data, SDTM
data and data from any other source work in the same way.

| Term | Meaning |
|---|---|
| SDTM | The CDISC standard for the collected data. `dm` has one row for each subject |
| ADaM | The CDISC standard for the analysis data. `adsl` has one row for each subject |
| Arm | The planned treatment, or the planned sequence of treatments in a crossover trial |

## Which variable goes where

| Table | With ADaM | With SDTM |
|---|---|---|
| Subject data | `adsl` | `dm` |
| The subject | `id="USUBJID"` | `id="USUBJID"` |
| Planned treatment | `by="TRT01P"` | `by="ARMCD"` or `by="ARM"` |
| Actual treatment | `by="TRT01A"` | `by="ACTARMCD"` or `by="ACTARM"` |
| Treated subjects | `where={"SAFFL": "Y"}` | `where={"RFXSTDTC": "not missing"}` |
| Adverse events | `.add_count("AEDECOD", inside="AEBODSYS")` | The same names |
| Treatment-emergent | `where={"TRTEMFL": "Y"}` | Often in `suppae`, see [below](#treatment-emergent-adverse-events) |
| Results at each visit | `row_groups="AVISIT"`, `.add_summary("AVAL")` | `row_groups="VISIT"`, `.add_summary("VSSTRESN")` |
| One page for each test | `pages="PARAM"` | `pages="VSTEST"` |
| Select a test, for example systolic blood pressure | `where={"PARAMCD": "SYSBP"}` | `where={"VSTESTCD": "SYSBP"}` |
| Laboratory range | `"BNRIND"` and `"ANRIND"` | `"LBNRIND"`, one value for each visit |
| Reason for discontinuation | `"DCSREAS"` in `adsl` | `"DSDECOD"` in `ds`, see [below](#disposition) |

!!! note

    Analyses for a submission normally come from ADaM. SDTM contains the collected data, so
    populations, analysis visits and changes from baseline are not in it. Use SDTM for a quick look at
    the data, or to check an ADaM data set.

## Define the subjects from `dm`

```python
import pandas as pd
import tabsummary as ts

dm = pd.read_csv("data/dm.csv")
arms = {"Placebo": "Pbo", "Low dose": "Xan_Lo", "High dose": "Xan_Hi"}

randomized = ts.subject_data(
    dm,
    id="USUBJID",
    by="ARMCD",
    levels={"ARMCD": arms},
    labels={"AGE": "Age (years)", "SEX": "Sex", "RACE": "Race"},
)
(
    randomized.table()
    .add_summary("AGE", stats=["mean (sd)", "min, max"])
    .add_count("SEX", "RACE")
)
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

`levels` sets the order of the arms and their names: first the name to print, then the code in the data. Subjects
with another code are not in the table. Here they are the screen failures with the code `Scrnfail`, and the note below
the table gives their number. If `ARMCD` is missing for these subjects in your data, leave them out with
`where={"ARMCD": "not missing"}`.

N always comes from `dm`, never from `ae` or `vs`: a subject without an adverse event has no row there.

Use `by="ARMCD"` for the planned arm and `by="ACTARMCD"` for the arm that the subject really had. For safety tables,
use the actual arm and only the treated subjects, who have a date of first treatment in `RFXSTDTC`:

```python
treated = ts.subject_data(
    dm,
    id="USUBJID",
    by="ACTARMCD",
    where={"RFXSTDTC": "not missing"},
    levels={"ACTARMCD": arms},
)
treated
```

## Treatment-emergent adverse events

SDTM keeps additional variables in a separate data set, for example `suppae`. It has one row for each subject, event and
variable. `QNAM` contains the name of the additional variable and `QVAL` its value. `IDVAR` names the variable that
links the row to `ae`, and `IDVARVAL` contains the value of that variable as text:

=== "pandas"

    ```python
    ae = pd.read_csv("data/ae.csv")
    suppae = pd.read_csv("data/suppae.csv", dtype=str, keep_default_na=False)

    flag = suppae[suppae["QNAM"] == "AETRTEM"].rename(
        columns={"IDVARVAL": "AESEQ", "QVAL": "AETRTEM"}
    )
    ae["AESEQ"] = ae["AESEQ"].astype(str)
    ae = ae.merge(flag[["USUBJID", "AESEQ", "AETRTEM"]], on=["USUBJID", "AESEQ"], how="left")
    ```

=== "Polars"

    ```python
    ae = pl.read_csv("data/ae.csv")
    suppae = pl.read_csv("data/suppae.csv", infer_schema=False)

    flag = suppae.filter(pl.col("QNAM") == "AETRTEM").select(
        "USUBJID", AESEQ="IDVARVAL", AETRTEM="QVAL"
    )
    ae = ae.with_columns(pl.col("AESEQ").cast(pl.String))
    ae = ae.join(flag, on=["USUBJID", "AESEQ"], how="left")
    ```

After this step, `AETRTEM` is used like `TRTEMFL` in ADaM:

```python
(
    treated.table(
        ae,
        where={"AETRTEM": "Y"},
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(rows="Any adverse event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="15%")
)
```

The data set `ae` has no treatment variable. The package takes the treatment from `dm`.

`dtype=str` keeps `IDVARVAL` as text, and `keep_default_na=False` keeps a value such as `NA`, which pandas
would otherwise read as missing. In Polars, `infer_schema=False` keeps every variable as text, and `NA` always stays
a value.

### Events that did not occur

Some studies ask for certain events by name. The data then contain a row for each question, also if the
answer is no: the variable `CEOCCUR` is `N`, or the variable `CESTAT` is `NOT DONE`. Count only the events
that occurred:

```{.python .skip}
treated.table(ce, where={"CEOCCUR": ["Y", None], "CESTAT": None}).add_count("CEDECOD")
```

`None` stands for a missing value. An event that was reported without a question has no value in `CEOCCUR`.

## Results at each visit

```python
vs = pd.read_csv("data/vs.csv")

treated.table(
    vs,
    pages="VSTEST",
    row_groups="VISIT",
    where={"VISIT": ["BASELINE", "WEEK 8", "WEEK 16", "WEEK 24"]},
    labels={"VSTEST": "Test", "VISIT": "Visit", "VSSTRESN": "Result (mmHg)"},
).add_summary("VSSTRESN", stats=["n", "mean (sd)"])
```

`VSSTRESN` contains the result as a number in the standard unit. `VSORRES` contains the result as it was collected,
which can be text or have another unit in another country. A result such as `<0.1` is only text, so it has no number
in `VSSTRESN` and is missing in the mean.

If two people assess the same scan, the subject has two rows at a visit, and the table stops with an error. Select one
of them, for example `where={"RSEVAL": "INDEPENDENT ASSESSOR"}`.

## Disposition

The data set `ds` contains milestones, such as the randomization, and the disposition events. Select the
disposition events:

```python
ds = pd.read_csv("data/ds.csv")

treated.table(
    ds, where={"DSCAT": "DISPOSITION EVENT"}, labels={"DSDECOD": "Disposition"}
).add_count("DSDECOD", sort="frequency")
```

## The order of visits and other categories

ADaM and SDTM often have a second variable with a number that defines the order. If your data contain it,
the package sorts by it, and you do not have to write anything:

| Text | Number that sorts it |
|---|---|
| `TRT01A`, `TRT01P`, `TRTA` | `TRT01AN`, `TRT01PN`, `TRTAN` |
| `AVISIT`, `ATPT`, `PARAM` | `AVISITN`, `ATPTN`, `PARAMN` |
| `AVALCAT1`, `CHGCAT1` | `AVALCA1N`, `CHGCAT1N` |
| `VISIT` | `VISITNUM` |
| `VSTPT`, `LBTPT` | `VSTPTNUM`, `LBTPTNUM` |

An unscheduled visit often has several numbers. It is then placed at the number that most of its rows have.

`levels` is used first, see [Order, names and combined groups](order.md).

## What you derive before the table

These variables are part of ADaM. With SDTM data, calculate them first:

| Variable | Why it is not in SDTM |
|---|---|
| Population flags, `SAFFL`, `ITTFL` | They are defined in the analysis plan |
| Change from baseline, `CHG` | Only the collected values are stored |
| Analysis visits, `AVISIT` | `VISIT` is the visit as it took place, including unscheduled visits |
| Time to event, `AVAL` and `CNSR` | It is calculated from several data sets |
| Categories and grades, `AVALCAT1`, `BNRIND` | They depend on the analysis, or need the value at baseline |

## Next step

Continue with [Adverse events and other events](events.md), or find your table in [Which table do I
need?](which-table.md).
