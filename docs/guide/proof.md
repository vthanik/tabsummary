# How we know the numbers are right

A package that checks itself proves nothing. If a formula is wrong, the test made from it is wrong
in the same way. So every expected number here comes from outside, and was written down before the
test ran.

We take the first of these that exists:

1. A number printed in a SAS manual, or in a public SAS output.
2. A published paper or a textbook, and the certified data sets of NIST.
3. R, with the script that makes the number.

[Read the report (PDF)](how-we-validate.pdf): real examples with the numbers of SAS, R, Python and
this package beside each other, and the reason for every number that differs.

The tests compare {{total}} numbers:

{{checked}}

Each line of these files names its source and how far the number may differ. A SAS manual prints 4
decimals, so nobody can check a fifth one against it.

## See one of them

36 of 154 people got better with the drug, and 12 of 77 with placebo. A public output of PROC FREQ
prints a difference of 0.0779, with the limits -0.0271 and 0.1830:

```python
import tabsummary as ts

ts.stat.risk_difference([36, 12], denominator=[154, 77], method="wald")
```

The output is on [the CAMIS
website](https://psiaims.github.io/CAMIS/SAS/ci_for_2indep_prop.html), which compares statistics in
SAS, R and Python.

## Our own run in SAS

A manual prints few digits, and few difficult cases. So on 29 December 2026 we ran 4,041 of the
numbers in SAS 9.4 M9 and compared all digits:

| Result | Numbers |
|---|---|
| Equal to about six digits | 3,642 |
| Different, because SAS ends its search earlier. With stricter limits it gives our number | 383 |
| Different for another reason, each one explained in the report | 16 |

The run also found three mistakes of this package. All are corrected: the standard error of
`cumulative_incidence` if two kinds of event share a time (wrong by up to 0.0017), some standard
errors of an MMRM (wrong by 0.000005), and the p-value of a whole predictor in an MMRM with
Satterthwaite degrees of freedom (0.2003 instead of 0.2021 in our example).

### Models and adjusted means

One data set, the public CDISC pilot study with three groups, went through every kind of model:
analysis of covariance, MMRM, logistic, ordinal, Cox, Poisson and negative binomial, with adjusted
means, all differences and the correction of Dunnett, and a crossover study. SAS and this package agree on all
1,223 numbers. R agrees on 1,101 of the 1,108 that it calculates. The seven others are p-values of
an MMRM where R and SAS count the degrees of freedom in another way.

Change of the ADAS-Cog score at week 24, analysis of covariance:

| | SAS | R | `tabsummary` |
|---|---|---|---|
| Adjusted mean, placebo | 2.473676 | 2.473676 | 2.473676 |
| Adjusted mean, low dose | 2.006893 | 2.006893 | 2.006893 |
| Adjusted mean, high dose | 1.467662 | 1.467662 | 1.467662 |
| High dose - placebo | -1.006014 | -1.006014 | -1.006014 |
| 95% interval | -2.662534 to 0.650506 | -2.662534 to 0.650506 | -2.662534 to 0.650506 |
| p-value | 0.232641 | 0.232641 | 0.232641 |

## Where we differ from SAS or R

We found places where two programs disagree, and some where a program is wrong. These are the ones
that you may meet:

| What | SAS | R | Here |
|---|---|---|---|
| Chi-square test, 2 by 2 | Without correction | `chisq.test` corrects | As SAS |
| Quartiles | Rule 5 | Rule 7 | As SAS |
| Cox model, equal times | Breslow | Efron | Efron. `options={"ties": "breslow"}` in `add_model` gives the default of SAS. `"exact"` and `"discrete"` are named as in SAS; R calls the second one `"exact"` |
| Interval of a correlation | Moves the estimate first | Does not | As SAS |
| Signed rank test, up to 20 changes with equal values | Exact | Normal approximation | As SAS |
| Upper limit of a quartile when the curve ends at 0 | A number | `NA` | As SAS |
| Rounding of 0.125 to two decimals | 0.13 | 0.12 | As SAS |

The full list, with the reason for each one, is the file `validation/FINDINGS.md` in the source code.

## What is not proven

- Our own SAS run covers 4,041 numbers, not every option of every statistic. For the others, "SAS"
  above means printed output. If no output was found, the number is checked against R and the
  formula in the SAS manual, and the source says so.
- Tables and figures are checked by counting again with other code, and by eye. They cannot be
  compared with SAS digit by digit.
- The package is new. Before it goes into a submission, repeat your main result with a second
  program, as you would with any new tool.

## Run the checks yourself

The data, the scripts and the expected numbers are in the folder
[`validation`](https://github.com/vthanik/tabsummary/tree/main/validation) of the source code.
`pip install` leaves them out, so the package stays small. In the folder of the source code:

```bash
python -m pytest tests -q
python validation/run.py
```

The second line writes `validation/report.html`: every number, its source and the difference.
