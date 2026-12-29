{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | Adverse events with the difference between two groups |
| [`plot.bars`](bars.md) | The same percents as bars |
| [`plot.scatter`](scatter.md) | Two of the columns, with every person |
| [Words of all figures](index.md#words-of-all-figures) | Order, names, axes and size |
| [Counts and shapes](../../guide/figures/counts.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars. What a row is depends on the figure that you want:

    - Means: one row for each value that was measured, `heatmap(adlb, "CHG", rows="PARAM")`.
    - Percents: one row for each event or each person, `heatmap(adae, "AEBODSYS")`. If the rows are
      events, all patients are also needed. [`ts.subject_data`](../subject_data.md) gives them.
    - Correlations: one row for each person and one column for each thing that was measured.

`value`
:   What the cells show. It decides which of the three figures you get.

    - One column and `rows=`: the mean of these numbers in each cell.
    - One column without `rows=`: the percent of people who have each of its values.
    - A list of columns, `["AGE", "WEIGHT", "BMI"]`: how strongly each two of them go together, from
      -1 to 1. At 0 they have no common trend. At 1 both grow together, at -1 one falls while the
      other grows.

`rows`
:   The column that makes the rows, for example `rows="PARAM"` for one row for each laboratory test.
    The cells then show means. The order comes from the data or from `levels=`.

    Leave it out for percents and for correlations.

`columns`
:   The column that makes the columns, for example `columns="AVISIT"`. It needs `rows=`. If you
    leave it out, the groups of `by=` are the columns.

`stat`
:   Which number stands in the cell if `rows=` is given.

    - `"mean"`: the mean.
    - `"median"`: the value in the middle. Take it if some values are very large, because they pull
      the mean up.

    It needs `rows=`. For percents and correlations you get an error.

`method`
:   How the correlation is calculated, if you give a list of columns.

    - `"pearson"`: how close the points are to a straight line. One extreme value can change it a
      lot.
    - `"spearman"`: the same with the ranks (1st, 2nd, 3rd). Take it if the line is bent, or if
      there are extreme values.
    - `"kendall"`: compares all pairs of people. Does the one with more of the first also have more
      of the second? Good for few people and many equal values. Its numbers are usually closer to 0
      than those of the other two.

`sort`
:   Which row comes first. It works only for percents. With `rows=`, write the order in `levels=`.

    - `"subjects"`: what most people have. This is also what you get if you leave it out.
    - `"events"`: what happened most often.
    - `"alphabet"`: by name.
    - The name of a group, `sort="Placebo"`: what is most frequent there.

    If you write the values in `levels=`, your own order wins.

`at_least`
:   Leaves out rare rows. It works only for percents. A row stays if at least one group reaches the
    limit: a percent, `at_least="5%"`, or a number of people, `at_least=10`.

`limits`
:   The values at both ends of the colors: `limits=(-20, 20)`, the lower one first. Values beyond
    them get the last color, and the number in the cell stays right. Write the same limits in two
    figures if a reader will compare their colors.

    If you leave it out, the limits come from your numbers, and for correlations they are -1 and 1.
    If there are values below 0, there are two hues, and 0 is white.

`per_page`
:   How many rows stand on one page: `per_page=15`. The other rows go to the next pages. If you
    leave it out, a page has at most 20 rows, because more cannot be read in a printed report.

## Examples

`adsl`, `adae` and `adlb` are from a public CDISC study: patients, adverse events and laboratory
values. We keep the events that began after the first dose. `liver` has one row for each patient of
a trial in a liver disease.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
adlb = pd.read_csv("data/adlb.csv")
liver = pd.read_csv("data/liver.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AEBODSYS": "Class", "AEDECOD": "Adverse event"},
)
```

### Percent of patients

One column with events is enough. Each cell shows the percent of patients in the group who had it.
You can leave out `value=`, as the next examples do.

```python
safety.plot.heatmap(adae, value="AEBODSYS", at_least="15%")
```

### `rows=`: the mean in each cell

Each laboratory test has its own unit, so we first make a percent of the value at the start. Blue
means lower than at the start, and red means higher. The two colors meet at 0.

```python
adlb["PCHG"] = 100 * adlb["CHG"] / adlb["BASE"]
adlb = adlb.replace({"PARAM": r" \(.*"}, "", regex=True)
names = {"PCHG": "Change from baseline (%)", "PARAM": "Test", "AVISIT": "Visit"}
safety.plot.heatmap(
    adlb, "PCHG", rows="PARAM", where={"AVISIT": "Week 8"}, labels=names
)
```

### `columns=`: your own columns

Without `columns=`, the groups are the columns, as above. Here the visits are the columns:

```python
high = {"TRT01A": "High Dose", "AVISITN": ">1"}
ts.plot.heatmap(
    adlb.merge(adsl[["USUBJID", "TRT01A"]]),
    "PCHG",
    rows="PARAM",
    columns="AVISIT",
    where=high,
    labels=names,
)
```

### `stat="median"`: the median

`"mean"` is what you get if you write nothing. One very high value can pull the mean up. The median,
the value in the middle, hardly changes.

```python
safety.plot.heatmap(
    adlb,
    "PCHG",
    rows="PARAM",
    stat="median",
    where={"AVISIT": "Week 8"},
    labels=names,
)
```

### `limits=`: where the colors end

If you write nothing, the largest number has the strongest color. With `limits=` two figures have
the same colors, and you can compare them.

```python
safety.plot.heatmap(
    adlb,
    "PCHG",
    rows="PARAM",
    limits=(-30, 30),
    where={"AVISIT": "Week 8"},
    labels=names,
)
```

### Correlations: which columns go together?

Give a list of columns. 1 means that two columns rise together, -1 that one falls when the other
rises, and 0 that there is no common trend.

```python
values = ["bilirubin", "albumin", "cholesterol", "copper", "platelets"]
ts.plot.heatmap(liver, values)
```

### `method=`: how the correlation is calculated

`"pearson"` is what you get if you write nothing. It looks for a straight line. `"spearman"` takes
the ranks (first, second, third) and not the values, so a few very high values do not matter:

```python
ts.plot.heatmap(liver, values, method="spearman")
```

`"kendall"` compares each pair of patients. Its numbers are usually closer to 0:

```python
ts.plot.heatmap(liver, values, method="kendall")
```

### `at_least=`: only frequent rows

A percent, as in the first figure, or a number of patients. One group must reach it:

```python
safety.plot.heatmap(adae, "AEDECOD", at_least=12)
```

### `sort=`: which row comes first

`"subjects"` is what you get if you write nothing: what most patients had comes first. `"alphabet"`
sorts by name:

```python
safety.plot.heatmap(adae, "AEDECOD", at_least=12, sort="alphabet")
```

The name of a group puts first what was most frequent there:

```python
safety.plot.heatmap(adae, "AEDECOD", at_least=12, sort="Placebo")
```

### `per_page=`: a long figure on several pages

If you write nothing, a page has at most 20 rows.

```python
safety.plot.heatmap(adae, "AEDECOD", at_least="10%", per_page=5)
```

### `panels=`: a small figure for each value

```python
ts.plot.heatmap(
    liver, ["bilirubin", "albumin", "copper"], panels="treatment", size=(7.2, 2.6)
)
```

### When something is wrong

`columns=` alone is not enough. The figure needs to know what the rows are:

```{.python .error}
safety.plot.heatmap(adlb, "PCHG", columns="AVISIT")
```

`limits=` needs two numbers:

```{.python .error}
safety.plot.heatmap(adlb, "PCHG", rows="PARAM", limits=30)
```
