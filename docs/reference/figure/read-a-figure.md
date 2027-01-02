# Read a figure

The numbers behind a figure, as data. The examples read these curves of 228 patients with lung cancer:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    time_unit="days",
    display_unit="months",
).add_comparison("hazard ratio (ci)", "p-value", reference="Men")
plot
```

## `numbers`

{{method numbers}}

**Examples**

What is drawn, one row for each point of the curves:

```python
plot.numbers.head()
```

## `results`

{{method results}}

**Examples**

What was calculated, not rounded, also if the figure does not print it:

```python
plot.results
```

## `notes`

{{method notes}}

**Example**

A tuple with one text for each note:

```python
plot.notes
```

## `alt`

{{method alt}}

**Examples**

For people who cannot see the figure. HTML files and reports use it:

```python
plot.alt
```
