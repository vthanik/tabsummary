# SAS and R equivalents

Use `ts.stat.find` to look up a statistic by its name in SAS or R:

```python
import tabsummary as ts

ts.stat.find("PROC FREQ RISKDIFF")
```

```python
ts.stat.find("wilcox.test")
```

The table lists all methods. The column **Here** shows how to request the method in a table, then the
function in `ts.stat`. The SAS and R names are there for orientation. Similar names do not always mean
identical methods: the documentation of each function states which option gives the same result.

{{catalogue}}

## The data frames in `.tables`

`table.tables` lists the data frames behind a table. This is where the same numbers stand in the output
of SAS and R. If you type the SAS name, for example `.tables["OddsRatios"]`, the message gives the name
used here.

| Analysis | Name in `.tables` | SAS (ODS table) | R |
|---|---|---|---|
| Survival | `curve` | `ProductLimitEstimates` | `tidy()` |
| | `medians` | `Quartiles` | `quantile()` |
| | `events` | `CensoredSummary` | `glance()` |
| Regression | `estimates` | `ParameterEstimates` | `tidy()` |
| | `odds ratios` | `OddsRatios` | `tidy(exponentiate = TRUE)` |
| | `hazard ratios` | `HazardRatios` | `tidy(exponentiate = TRUE)` |
| | `tests` | `ModelANOVA`, in older SAS `Type3` | |
| | `overall test` | `GlobalTests`, `OverallANOVA` | |
| | `fit` | `FitStatistics`, `NObs` | `glance()` |
| | `goodness of fit` | `LackFitChiSq` | |
| | `goodness of fit groups` | `LackFitPartition` | |
| | `outcome` | `ResponseProfile`, `CensoredSummary` | |
| | `levels` | `ClassLevelInfo`, `ClassLevels` | |
| | `fitted` | `OUTPUT` statement | `augment()` |
| | `adjusted means` | `LSMeans` | `emmeans()` |
| | `differences` | `Diffs`, `LSMeanDiffCL` | `pairs()` |
| Mixed model | `model tests` | `Tests3` | `car::Anova()` |
| | `model fit` | `FitStatistics` | `glance()` |
| | `covariance` | `R` | `VarCorr()` |
| Comparison | `comparisons` | `Diffs` | `tidy()` |
| | `tests` | | `tidy()` |
| Cross table | `cells` | `CrossTabFreqs` | |
| Correlations | `correlations` | `PearsonCorr`, `SpearmanCorr`, `KendallCorr` | `cor.test()` |
| Description | `numbers` | `Summary` | |
| | `percentiles` | `Quantiles` | |
| | `extremes` | `ExtremeObs` | |
| | `categories` | `NLevels` | |
| | `value counts` | `OneWayFreqs` | |
