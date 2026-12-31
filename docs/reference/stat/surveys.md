# Surveys

A survey draws people with different probabilities. Each row then has a weight: how many people of
the population it stands for. First describe the sample once with `survey_design`, then give the
result to the other functions.

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts
```

Twelve adults from two regions. In each region, three towns were drawn first:

```python
people = pd.DataFrame(
    {
        "region": ["North"] * 6 + ["South"] * 6,
        "town": [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
        "weight": [210, 180, 250, 230, 190, 200, 420, 390, 450, 410, 380, 400],
        "sex": ["F", "M"] * 6,
        "smoker": ["No", "Yes", "No", "No", "Yes", "Yes", "No", "Yes", "No", "No", "No", "Yes"],
        "bp": [118, 131, 122, 127, 135, 142, 115, 138, 121, 125, 119, 133],
    }
)
```

## `survey_design`

{{stat survey_design}}

**Examples**

```python
design = ts.stat.survey_design(
    people["weight"], strata=people["region"], clusters=people["town"]
)
```

What the options change in the mean blood pressure. In the first town the values are missing, and the population has
20 towns in each region:

```python
holes = people["bp"].where(people["town"] != 1)
drawn = {"strata": people["region"], "clusters": people["town"]}
options = {
    "default": {},
    "missing keep": {"missing": "keep"},
    "total": {"total": 20},
    "df": {"df": 2},
}
answers = [
    ts.stat.survey_mean(holes, ts.stat.survey_design(people["weight"], **drawn, **some))
    for some in options.values()
]
pd.DataFrame(answers, index=options)[["std_error", "df", "conf_low", "conf_high"]]
```

If only one town was drawn in the North, its region has no standard error of its own:

```python
single = people[people["town"] >= 3]
one = ts.stat.survey_design(
    single["weight"],
    strata=single["region"],
    clusters=single["town"],
    one_cluster="zero",
)
ts.stat.survey_mean(single["bp"], one)
```

## `survey_mean`

{{stat survey_mean}}

**Examples**

```python
ts.stat.survey_mean(people["bp"], design)
```

Only the women:

```python
ts.stat.survey_mean(people["bp"], design, where=people["sex"] == "F")
```

## `survey_total`

{{stat survey_total}}

**Example**

How many people smoke in the population?

```python
ts.stat.survey_total(people["smoker"] == "Yes", design)
```

## `survey_sd`

{{stat survey_sd}}

**Example**

```python
ts.stat.survey_sd(people["bp"], design)
```

## `survey_quantile`

{{stat survey_quantile}}

**Examples**

```python
ts.stat.survey_quantile(people["bp"], design)
```

As R, with a value of the data:

```python
ts.stat.survey_quantile(people["bp"], design, method="step")
```

## `survey_proportion`

{{stat survey_proportion}}

**Examples**

```python
ts.stat.survey_proportion(people["smoker"] == "Yes", design)
```

All methods. In this small sample the Wald interval starts below 0:

```python
methods = ["wald", "logit", "exact", "wilson"]
smokes = people["smoker"] == "Yes"
answers = [ts.stat.survey_proportion(smokes, design, method=name) for name in methods]
pd.DataFrame(answers, index=methods)[["estimate", "conf_low", "conf_high"]]
```

## `survey_risk_difference`

{{stat survey_risk_difference}}

**Example**

```python
ts.stat.survey_risk_difference(
    people["smoker"] == "Yes", people["sex"], design, reference="F"
)
```

## `survey_t_test`

{{stat survey_t_test}}

**Example**

```python
ts.stat.survey_t_test(people["bp"], people["sex"], design, reference="F")
```

## `survey_anova`

{{stat survey_anova}}

**Example**

```python
ts.stat.survey_anova(people["bp"], people["region"], design)
```

## `survey_chi_square`

{{stat survey_chi_square}}

**Examples**

```python
ts.stat.survey_chi_square(people["sex"], people["smoker"], design)
```

As R:

```python
ts.stat.survey_chi_square(
    people["sex"], people["smoker"], design, method="second order"
)
```

## `survey_rank_test`

{{stat survey_rank_test}}

**Example**

```python
ts.stat.survey_rank_test(people["bp"], people["sex"], design)
```
