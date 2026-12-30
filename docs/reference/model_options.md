# Options of a model

Each type of model has a function that sets its options. Pass the result to the `kind` parameter
of [`ts.model`](model.md), in place of the name of the model:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
rash = adae.loc[adae["AEDECOD"] == "Rash", "USUBJID"]

ts.model(
    adsl.assign(rash=adsl["USUBJID"].isin(rash)),
    kind=ts.logistic(ci="profile"),
    event={"rash": True},
    predictors=["TRT01A", "AGE"],
    reference={"TRT01A": "Placebo"},
)
```

If you do not need options, the name is enough: `kind="logistic"`.

## `logistic`

{{logistic}}

[Examples](model.md#kindtslogistic-options-of-a-logistic-model)

## `cox`

{{cox}}

[Examples](model.md#kindtscox-options-of-a-cox-model)

## `linear`

{{linear}}

[Example](model.md#kindtslinear-options-of-a-linear-model)

## `mmrm`

{{mmrm}}

The structures of `covariance`, for `k` visits. A structure with fewer parameters needs fewer subjects:

| `covariance` | Variance | Correlation of two visits | Parameters |
|---|---|---|---|
| `"unstructured"` | One for each visit | One for each pair | k(k + 1)/2 |
| `"heterogeneous toeplitz"` | One for each visit | One for each distance | 2k - 1 |
| `"toeplitz"` | The same for all | One for each distance | k |
| `"heterogeneous ar(1)"` | One for each visit | Decreases by the same factor with each visit | k + 1 |
| `"ar(1)"` | The same for all | Decreases by the same factor with each visit | 2 |
| `"heterogeneous compound symmetry"` | One for each visit | The same for all pairs | k + 1 |
| `"compound symmetry"` | The same for all | The same for all pairs | 2 |

The distance is the number of visits between two visits, not the time. With three visits, `"unstructured"` has 6
parameters. Use the structure that your analysis plan names. If the model does not converge, use the next one
of the plan.

The methods of `df`:

- `"kenward-roger"`: also corrects the standard errors for a small number of subjects.
- `"satterthwaite"`: calculates only the degrees of freedom.
- `"between-within"`: counts the subjects and the visits, without an estimate.

Examples: [in `ts.model`](model.md#kindtsmmrm-options-of-an-mmrm) and [in
`.compare()`](compare.md#methodtsmmrm-a-mixed-model-for-all-visits)

## `ordinal`

{{ordinal}}

[Example](model.md#kindtsordinal-options-of-an-ordinal-model)

## `poisson`

{{poisson}}

[Examples](model.md#kindtspoisson-options-of-a-poisson-model)

## `negative_binomial`

{{negative_binomial}}

[Example](model.md#kindtsnegative_binomial-options-of-a-negative-binomial-model)
