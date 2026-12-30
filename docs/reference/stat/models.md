# Models

These functions fit one model and give the result as a `Fit`, with all its numbers.
[`ts.model`](../model.md) fits the same models from a data frame and shows a table.

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv").merge(adsl[["USUBJID", "TRT01P"]])
week_24 = adqs.query("AVISIT == 'Week 24'")
first = {"TRT01P": "Placebo"}
```

## `linear`

{{stat linear}}

**Examples**

Analysis of covariance: the change of the ADAS-Cog score at Week 24, adjusted for baseline.

```python
fit = ts.stat.linear(
    week_24["CHG"], week_24, ["TRT01P", "BASE"], means="TRT01P", reference=first
)
fit.differences
```

The adjusted means:

```python
fit.means
```

## `logistic`

{{stat logistic}}

**Example**

```python
stopped = adsl["EOSSTT"] != "COMPLETED"
fit = ts.stat.logistic(
    stopped, adsl, ["TRT01P", "AGE"], reference=first, per={"AGE": 10}
)
fit.ratios
```

## `ordinal`

{{stat ordinal}}

**Example**

The best response of a tumor, from progressive disease to complete response:

```python
cancer = pd.read_csv("data/cancer_adsl.csv").query("BOR != 'NE'")
fit = ts.stat.ordinal(
    cancer["BOR"],
    cancer,
    ["TRT01P", "STAGE"],
    order=["PD", "SD", "PR", "CR"],
    reference={"TRT01P": "Chemotherapy"},
)
fit.ratios
```

## `poisson`

{{stat poisson}}

**Example**

The number of injuries of each player, with the hours of play as exposure:

```python
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv").groupby("player").size()
players["injuries"] = players["player"].map(injuries).fillna(0)
fit = ts.stat.poisson(
    players["injuries"], players, ["sport", "sex"], exposure=players["hours"]
)
fit.ratios
```

## `negative_binomial`

{{stat negative_binomial}}

**Example**

```python
fit = ts.stat.negative_binomial(
    players["injuries"], players, ["sport", "sex"], exposure=players["hours"]
)
fit.ratios
```

## `cox`

{{stat cox}}

**Example**

```python
adtte = pd.read_csv("data/cancer_adtte.csv").query("PARAMCD == 'OS'")
os = adtte.merge(pd.read_csv("data/cancer_adsl.csv"), on="USUBJID")
fit = ts.stat.cox(
    os["AVAL"],
    os["CNSR"] == 0,
    os,
    ["TRT01P", "AGE", "STAGE"],
    reference={"TRT01P": "Chemotherapy"},
)
fit.ratios
```

## `mmrm`

{{stat mmrm}}

**Example**

The change at all visits together. The result holds the differences at each visit and over all visits.

```python
visits = adqs.query("AVISIT != 'Baseline'")
fit = ts.stat.mmrm(
    visits["CHG"],
    visits,
    ["TRT01P*AVISIT", "BASE*AVISIT"],
    id="USUBJID",
    time="AVISIT",
    means="TRT01P",
    reference=first,
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
)
fit.differences
```

## `crossover`

{{stat crossover}}

**Example**

Is the AUC of a test product equivalent to that of the reference product? The 90% interval must lie between 0.80
and 1.25.

```python
pk = pd.read_csv("data/crossover.csv")
fit = ts.stat.crossover(
    pk["AUC"], pk["TREATMENT"], id=pk["SUBJECT"], period=pk["PERIOD"], reference="Reference"
)
fit.ratios
```

## `emax`

{{stat emax}}

**Examples**

The length of tooth cells of guinea pigs after three doses of vitamin C:

```python
teeth = pd.read_csv("data/teeth.csv")
fit = ts.stat.emax(teeth["length"], teeth["dose"])
fit.estimates
```

The expected response for other doses, with its limits:

```python
fit.predict({"dose": [0.5, 1, 1.5, 2]})
```

## `pool_imputations`

{{stat pool_imputations}}

**Example**

Three imputed data sets gave these differences and standard errors:

```python
ts.stat.pool_imputations([-1.2, -0.9, -1.4], [0.5, 0.5, 0.6], complete_df=80)
```
