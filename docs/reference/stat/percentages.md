# Percentages

These functions take counts: how many subjects have the event, and how many subjects there are. The result
is a proportion between 0 and 1. For the same methods in a table, see [`.add_comparison()`](../table/add_comparison.md).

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

All methods:

```python
methods = ["wilson", "wilson corrected", "exact", "mid-p", "blaker"]
methods += ["jeffreys", "agresti-coull", "wald", "wald corrected"]
answers = [ts.stat.proportion(45, 72, method=name) for name in methods]
pd.DataFrame(answers, index=methods)[["conf_low", "conf_high"]]
```

No event in 72 subjects:

```python
answers = [ts.stat.proportion(0, 72, method=name) for name in methods]
pd.DataFrame(answers, index=methods)[["conf_low", "conf_high"]]
```

## `binomial_test`

{{stat binomial_test}}

**Examples**

Is the percentage different from 50%?

```python
ts.stat.binomial_test(45, 72, p=0.5)
```

Are 28 of 75 subjects more than the known 25%? The p-value depends on the method and on `alternative`:

```python
methods = ["exact", "exact by likelihood", "mid-p", "normal", "normal corrected"]
pd.DataFrame(
    {
        side: [
            ts.stat.binomial_test(28, 75, 0.25, name, side).p_value for name in methods
        ]
        for side in ["two-sided", "greater", "less"]
    },
    index=methods,
)
```

## `risk_difference`

{{stat risk_difference}}

**Examples**

High dose minus placebo:

```python
ts.stat.risk_difference([45, 28], denominator=[72, 86])
```

With the method of Miettinen and Nurminen, which also gives a test:

```python
ts.stat.risk_difference([45, 28], denominator=[72, 86], method="miettinen-nurminen")
```

All methods:

```python
methods = ["newcombe", "newcombe corrected", "miettinen-nurminen", "mee"]
methods += ["wald", "wald corrected", "agresti-caffo", "hauck-anderson"]
methods += ["exact", "exact plain"]
answers = [ts.stat.risk_difference([45, 28], [72, 86], name) for name in methods]
pd.DataFrame(answers, index=methods)[["conf_low", "conf_high", "p_value"]]
```

Few events, 2 of 72 against 0 of 86:

```python
answers = [ts.stat.risk_difference([2, 0], [72, 86], name) for name in methods]
pd.DataFrame(answers, index=methods)[["conf_low", "conf_high", "p_value"]]
```

Noninferiority: is the percentage with a response on a new drug, 34 of 80, higher than that on
chemotherapy, 19 of 80, minus 10 percentage points?

```python
ts.stat.risk_difference(
    [34, 19], denominator=[80, 80], not_worse_by=0.10, higher_is_better=True
)
```

Equivalence: is the difference between 34 of 80 and 31 of 80 less than 20 percentage points in both
directions?

```python
ts.stat.risk_difference([34, 31], denominator=[80, 80], equal_within=0.20)
```

## `risk_ratio`

{{stat risk_ratio}}

**Examples**

```python
ts.stat.risk_ratio([45, 28], denominator=[72, 86])
```

All methods, also for 2 events against none:

```python
methods = ["log", "miettinen-nurminen", "koopman"]
answers = [ts.stat.risk_ratio([45, 28], [72, 86], name) for name in methods]
answers += [ts.stat.risk_ratio([2, 0], [72, 86], name) for name in methods]
pd.DataFrame(answers, index=methods * 2)[["estimate", "conf_low", "conf_high", "p_value"]]
```

## `odds_ratio`

{{stat odds_ratio}}

**Examples**

```python
ts.stat.odds_ratio([45, 28], denominator=[72, 86])
```

All methods, also for 2 events against none:

```python
methods = ["log", "miettinen-nurminen", "exact", "mid-p"]
answers = [ts.stat.odds_ratio([45, 28], [72, 86], name) for name in methods]
answers += [ts.stat.odds_ratio([2, 0], [72, 86], name) for name in methods]
pd.DataFrame(answers, index=methods * 2)[["estimate", "conf_low", "conf_high", "p_value"]]
```

## `beta_posterior`

{{stat beta_posterior}}

**Examples**

7 of 20 subjects responded. How probable is it that the true proportion is above 30%?

```python
ts.stat.beta_posterior(7, 20, prior=(1, 1), above=0.3)
```

With a prior that counts like 3 responses in 10 earlier subjects:

```python
ts.stat.beta_posterior(7, 20, prior=(3, 7), above=[0.3, 0.4])
```

## `number_needed`

{{stat number_needed}}

**Examples**

How many subjects need the new drug for one additional response?

```python
ts.stat.number_needed([34, 19], denominator=[80, 80])
```

An event that is bad for the subjects, here the early stop of the treatment on the high dose and on placebo:

```python
ts.stat.number_needed([45, 28], denominator=[72, 86], higher_is_better=False)
```

## `chi_square`

{{stat chi_square}}

**Examples**

The numbers of events with `denominator`:

```python
ts.stat.chi_square([45, 28], denominator=[72, 86])
```

A table of counts, one row for each group, from the data:

```python
ts.stat.chi_square(pd.crosstab(adsl["TRT01A"], adsl["AGEGR1"]))
```

The three tests:

```python
methods = ["pearson", "corrected", "likelihood ratio"]
answers = [ts.stat.chi_square([45, 28], [72, 86], name) for name in methods]
pd.DataFrame(answers, index=methods)[["statistic", "df", "p_value"]]
```

## `fisher`

{{stat fisher}}

[`barnard`](#barnard) and [`boschloo`](#boschloo) are exact too. Fisher's test takes the group sizes and the total
number of events as fixed, the other two only the group sizes. They compare two groups.

**Examples**

Syncope occurred in 2 of 72 subjects on the high dose and in none of 86 on placebo. The same numbers are in the
examples of `barnard` and `boschloo`:

```python
ts.stat.fisher([2, 0], denominator=[72, 86])
```

Three groups:

```python
ts.stat.fisher(pd.crosstab(adsl["TRT01A"], adsl["AGEGR1"]))
```

## `barnard`

{{stat barnard}}

**Example**

```python
ts.stat.barnard([2, 0], denominator=[72, 86])
```

## `boschloo`

{{stat boschloo}}

**Example**

```python
ts.stat.boschloo([2, 0], denominator=[72, 86])
```

## `cochran_armitage`

{{stat cochran_armitage}}

**Example**

Pruritus occurred in 8 of 86 subjects on placebo, 23 of 96 on 54 mg and 26 of 72 on 81 mg. Does the percentage
increase with the dose?

```python
ts.stat.cochran_armitage([8, 23, 26], denominator=[86, 96, 72], scores=[0, 54, 81])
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

With the likelihood ratio:

```python
ts.stat.goodness_of_fit([86, 96, 72], method="likelihood ratio")
```

## `mcnemar`

{{stat mcnemar}}

**Examples**

Is the ECG abnormal more often at Week 8 than at baseline, in the same subjects?

```python
ecg = pd.read_csv("data/adegint.csv").pivot(index="USUBJID", columns="AVISIT", values="AVALC")
abnormal = (ecg != "Normal").where(ecg.notna()).dropna()
counts = pd.crosstab(abnormal["Baseline"], abnormal["Week 8"])
counts = counts.reindex(index=[True, False], columns=[True, False])
ts.stat.mcnemar(counts)
```

The three tests:

```python
methods = ["chi-square", "corrected", "exact"]
answers = [ts.stat.mcnemar(counts, method=name) for name in methods]
pd.DataFrame(answers, index=methods)[["statistic", "p_value"]]
```

The three intervals:

```python
intervals = ["newcombe", "tango", "wald"]
answers = [ts.stat.mcnemar(counts, interval=name) for name in intervals]
pd.DataFrame(answers, index=intervals)[["estimate", "conf_low", "conf_high"]]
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
