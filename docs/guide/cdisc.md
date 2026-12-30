# ADaM and SDTM data

The package has no built-in column names. You write the names of your own columns, so ADaM data, SDTM
data and data from any other source work in the same way.

| Term | Meaning |
|---|---|
| SDTM | The CDISC standard for the collected data. `dm` has one row per subject |
| ADaM | The CDISC standard for the analysis data. `adsl` has one row per subject |
| Arm | The planned treatment, or the planned sequence of treatments in a crossover study |

## Which column goes where

| Table | With ADaM | With SDTM |
|---|---|---|
| Subject data set | `adsl` | `dm` |
| Subject identifier | `id="USUBJID"` | `id="USUBJID"` |
| Planned treatment | `by="TRT01P"` | `by="ARMCD"` or `by="ARM"` |
| Actual treatment | `by="TRT01A"` | `by="ACTARMCD"` or `by="ACTARM"` |
| Treated subjects | `where={"SAFFL": "Y"}` | `where={"RFXSTDTC": "!="}`, which means not empty |
| Adverse events | `{"AEBODSYS": "…", "AEDECOD": "…"}` | The same names |
| Treatment-emergent | `where={"TRTEMFL": "Y"}` | Often in `suppae`, see [below](#treatment-emergent-adverse-events) |
| Results at each visit | `"AVAL"`, `time="AVISIT"` | `"VSSTRESN"`, `time="VISIT"` |
| One block for each test | `within="PARAM"` | `within="VSTEST"` |
| Select a test, for example systolic blood pressure | `where={"PARAMCD": "SYSBP"}` | `where={"VSTESTCD": "SYSBP"}` |
| Laboratory range | `"BNRIND"` and `"ANRIND"` | `"LBNRIND"`, one value for each visit |
| Reason for discontinuation | `"DCSREAS"` in `adsl` | `"DSDECOD"` in `ds` |

!!! note

    Analyses for a submission normally come from ADaM. SDTM contains the collected data, so
    populations, analysis visits and changes from baseline are not in it. Use SDTM for a quick look at
    the data, or to check an ADaM data set.

## Define the subjects from `dm`

```python
import pandas as pd
import tabsummary as ts

dm = pd.read_csv("data/dm.csv")

randomized = ts.subject_data(
    dm,
    id="USUBJID",
    by="ARMCD",
    levels={"ARMCD": {"Placebo": "Pbo", "Low dose": "Xan_Lo", "High dose": "Xan_Hi"}},
)
randomized.summary({"AGE": "Age (years)", "SEX": "Sex", "RACE": "Race"})
```

`levels` sets the order of the arms and their names: first the name in the table, then the code in the
data. It also excludes the subjects without a treatment arm. In `dm` they are screen failures, with a
code such as `Scrnfail`, or without any code. The footnote gives their number.

The number of subjects always comes from `dm`, never from `ae` or `vs`: a subject without an adverse event has
no row there.

Use `by="ARMCD"` for the planned arm and `by="ACTARMCD"` for the arm that the subject really had. For
safety tables, use the actual arm and only the treated subjects, who have a date of first treatment in
`RFXSTDTC`. `"!="` selects the rows in which a column is not empty:

```python
arms = {"Placebo": "Pbo", "Low dose": "Xan_Lo", "High dose": "Xan_Hi"}
treated = ts.subject_data(
    dm,
    id="USUBJID",
    by="ACTARMCD",
    where={"RFXSTDTC": "!="},
    levels={"ACTARMCD": arms},
)
```

## Treatment-emergent adverse events

SDTM keeps additional variables in a separate data set, for example `suppae`. It has one row for each
subject, event and variable. The column `QNAM` contains the name of the variable and `QVAL` its value.
The column `IDVAR` names the column that links the row to `ae`, and `IDVARVAL` contains the value of that
column as text:

```python
ae = pd.read_csv("data/ae.csv")
suppae = pd.read_csv("data/suppae.csv", dtype=str, keep_default_na=False)

flag = suppae[suppae["QNAM"] == "AETRTEM"].rename(
    columns={"IDVARVAL": "AESEQ", "QVAL": "AETRTEM"}
)
ae["AESEQ"] = ae["AESEQ"].astype(str)
ae = ae.merge(flag[["USUBJID", "AESEQ", "AETRTEM"]], on=["USUBJID", "AESEQ"], how="left")
```

After this step, `AETRTEM` is used like `TRTEMFL` in ADaM:

```python
treated.counts(
    ae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"AETRTEM": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

The data set `ae` has no treatment column. The package takes the treatment from `dm`.

`dtype=str` keeps `IDVARVAL` as text, and `keep_default_na=False` keeps a value such as `NA`, which pandas
would otherwise read as missing.

### Events that did not occur

Some studies ask for certain events by name. The data then contain a row for each question, also if the
answer is no: the column `CEOCCUR` is `N`, or the column `CESTAT` is `NOT DONE`. Count only the events
that occurred:

```{.python .skip}
treated.counts(
    ce, {"CEDECOD": "Event"}, where={"CEOCCUR": ["Y", None], "CESTAT": None}
)
```

`None` stands for an empty cell. An event that was reported without a question has no value in
`CEOCCUR`.

## Results at each visit

```python
vs = pd.read_csv("data/vs.csv")

treated.over_time(
    vs,
    {"VSSTRESN": "Blood pressure (mmHg)"},
    time="VISIT",
    within="VSTEST",
    where={"VISIT": ["BASELINE", "WEEK 8", "WEEK 16", "WEEK 24"]},
).stats(["n", "mean (sd)"])
```

The column `VSSTRESN` contains the result as a number in the standard unit. The column `VSORRES`
contains the result as it was collected, which can be text or have another unit in another country. A
result such as `<0.1` is only text, so it has no number. The footnote gives the number of these rows.

If two people assess the same scan, the subject has two rows at a visit. Select one of them, for example
`where={"RSEVAL": "INDEPENDENT ASSESSOR"}`. Otherwise the package raises an error and names a column that
separates the rows.

## Disposition

The data set `ds` contains milestones, such as the randomization, and the disposition events. Select the
disposition events, otherwise most subjects have several rows:

```python
ds = pd.read_csv("data/ds.csv")

treated.counts(ds, {"DSDECOD": "Disposition"}, where={"DSCAT": "DISPOSITION EVENT"})
```

## The order of visits and other categories

ADaM and SDTM often have a second column with a number that defines the order. If your data contain it,
the package sorts by it, and you do not have to write anything:

| Text | Number that sorts it |
|---|---|
| `TRT01A`, `TRT01P`, `TRTA` | `TRT01AN`, `TRT01PN`, `TRTAN` |
| `AVISIT`, `ATPT`, `PARAM` | `AVISITN`, `ATPTN`, `PARAMN` |
| `AVALCAT1`, `CHGCAT1` | `AVALCA1N`, `CHGCAT1N` |
| `VISIT` | `VISITNUM` |
| `VSTPT`, `LBTPT` | `VSTPTNUM`, `LBTPTNUM` |

An unscheduled visit often has several numbers. It is then placed at the number that most of its rows have.

`levels` always has priority, see [Order, labels and combined groups](order.md).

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
