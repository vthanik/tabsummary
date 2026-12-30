# Percentages

These functions take counts: how many subjects have the event, and how many subjects there are. The result
is a proportion between 0 and 1. For the same methods in a table, see [`.compare()`](../compare.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts
```

In the example study, 45 of 72 subjects on the high dose and 28 of 86 subjects on placebo stopped treatment early.
You can also count them from the data:

```python
adsl = pd.read_csv("data/adsl.csv")
stopped = adsl["EOSSTT"] != "COMPLETED"
stopped.groupby(adsl["TRT01A"]).agg(["sum", "count"]).reset_index()
```

## `proportion`

{{stat proportion}}

**Examples**

```python
ts.stat.proportion(45, 72)
```

With the exact interval (Clopper-Pearson):

```python
ts.stat.proportion(45, 72, method="exact")
```

## `binomial_test`

{{stat binomial_test}}

**Example**

Is the percentage different from 50%?

```python
ts.stat.binomial_test(45, 72, share=0.5)
```

## `risk_difference`

{{stat risk_difference}}

**Examples**

High dose minus placebo:

```python
ts.stat.risk_difference([45, 28], out_of=[72, 86])
```

With the method of Miettinen and Nurminen, which also gives a test:

```python
ts.stat.risk_difference([45, 28], out_of=[72, 86], method="miettinen-nurminen")
```

Noninferiority: is the percentage with a response on a new drug, 34 of 80, higher than that on
chemotherapy, 19 of 80, minus 10 percentage points?

```python
ts.stat.risk_difference(
    [34, 19], out_of=[80, 80], not_worse_by=0.10, higher_is_better=True
)
```

## `risk_ratio`

{{stat risk_ratio}}

**Example**

```python
ts.stat.risk_ratio([45, 28], out_of=[72, 86])
```

## `odds_ratio`

{{stat odds_ratio}}

**Example**

```python
ts.stat.odds_ratio([45, 28], out_of=[72, 86])
```

## `beta_posterior`

{{stat beta_posterior}}

**Example**

7 of 20 subjects responded. How probable is it that the true proportion is above 30%?

```python
ts.stat.beta_posterior(7, 20, prior=(1, 1), above=0.3)
```

## `number_needed`

{{stat number_needed}}

**Example**

How many subjects need the new drug for one additional response?

```python
ts.stat.number_needed([34, 19], out_of=[80, 80])
```

## `chi_square`

{{stat chi_square}}

**Examples**

The numbers of events with `out_of`:

```python
ts.stat.chi_square([45, 28], out_of=[72, 86])
```

A table of counts, one row for each group, from the data:

```python
ts.stat.chi_square(pd.crosstab(adsl["TRT01A"], adsl["AGEGR1"]))
```

## `fisher`

{{stat fisher}}

**Example**

Syncope occurred in 2 of 72 subjects on the high dose and in none of 86 on placebo.

```python
ts.stat.fisher([2, 0], out_of=[72, 86])
```

## `barnard`

{{stat barnard}}

**Example**

```python
ts.stat.barnard([2, 0], out_of=[72, 86])
```

## `boschloo`

{{stat boschloo}}

**Example**

```python
ts.stat.boschloo([2, 0], out_of=[72, 86])
```

## `cochran_armitage`

{{stat cochran_armitage}}

**Example**

Pruritus occurred in 8 of 86 subjects on placebo, 23 of 96 on 54 mg and 26 of 72 on 81 mg. Does the percentage
increase with the dose?

```python
ts.stat.cochran_armitage([8, 23, 26], out_of=[86, 96, 72], scores=[0, 54, 81])
```

## `goodness_of_fit`

{{stat goodness_of_fit}}

**Examples**

Were the subjects divided equally between three groups?

```python
ts.stat.goodness_of_fit([86, 96, 72])
```

Your own percentages:

```python
ts.stat.goodness_of_fit([20, 30, 50], [25, 25, 50])
```

## `mcnemar`

{{stat mcnemar}}

**Example**

Is the ECG abnormal more often at Week 8 than at baseline, in the same subjects?

```python
ecg = pd.read_csv("data/adegint.csv").pivot(index="USUBJID", columns="AVISIT", values="AVALC")
abnormal = (ecg != "Normal").where(ecg.notna()).dropna()
counts = pd.crosstab(abnormal["Baseline"], abnormal["Week 8"])
ts.stat.mcnemar(counts.reindex(index=[True, False], columns=[True, False]))
```

## `bowker`

{{stat bowker}}

**Example**

The same question for all three results of the ECG:

```python
ts.stat.bowker(pd.crosstab(ecg["Baseline"], ecg["Week 8"]))
```

## `cochran_q`

{{stat cochran_q}}

**Example**

One column for each visit:

```python
ts.stat.cochran_q(abnormal["Week 8"], abnormal["Week 16"], abnormal["Week 24"])
```

## `standardized_difference_shares`

{{stat standardized_difference_shares}}

**Example**

Women and men on the high dose, 35 and 37, and on placebo, 53 and 33:

```python
ts.stat.standardized_difference_shares([35, 37], [53, 33])
```
