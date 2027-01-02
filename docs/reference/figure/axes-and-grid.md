# Axes and grid

The two axes, their labels and numbers, and the lines behind the data. The examples change these curves of
228 patients with lung cancer:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", display_unit="months"
)
plot
```

## `x_axis`

{{method x_axis}}

**Examples**

A label, a tick every 6 months and two short ticks between them:

```python
plot.x_axis(label="Months since diagnosis", ticks="every 6", minor_ticks=2)
```

The first year only. The median still uses all data:

```python
plot.x_axis(limits=(0, 12), ticks="every 3")
```

Your own words at the ticks, turned by 45 degrees:

```python
plot.x_axis(ticks={"Diagnosis": 0, "Year 1": 12, "Year 2": 24}, rotation=45)
```

Visits at the same distance from each other, although 8 and 16 weeks lie between them:

```python
advs = pd.read_csv("data/advs.csv")
pulse = {"where": {"PARAMCD": "PULSE"}, "labels": {"AVAL": "Pulse rate (beats/min)"}}
visits = {"AVISIT": ["Baseline", "Week 8", "Week 24"]}
means = ts.plot.means(advs, "AVAL", x="AVISIT", id="USUBJID", levels=visits, **pulse)
means.x_axis(scale="equal")
```

Shorter names of the visits. The new text comes first, then the name in the data:

```python
means.x_axis(ticks={"BL": "Baseline", "W8": "Week 8", "W24": "Week 24"})
```

From right to left, with one digit after the decimal point:

```python
plot.x_axis(reverse=True, format=".1f")
```

## `y_axis`

{{method y_axis}}

**Examples**

The upper half:

```python
plot.y_axis(label="Alive (%)", limits=(50, 100), ticks="every 10")
```

A log axis, for the values of another study:

```python
liver = pd.read_csv("data/liver.csv")
box = ts.plot.boxplot(liver, "bilirubin", x="stage", by="treatment")
box.y_axis(label="Bilirubin (mg/dL)", scale="log")
```

Each panel with its own range:

```python
vitals = ts.plot.boxplot(advs, "AVAL", x="AVISIT", id="USUBJID", panels="PARAM")
vitals.y_axis(shared=False)
```

One range for two of the panels. `panel=` takes one label or a list of them, in every method that has this word:

```python
pressures = ["Systolic Blood Pressure (mmHg)", "Diastolic Blood Pressure (mmHg)"]
vitals.y_axis(shared=False).y_axis(limits=(40, 200), panel=pressures)
```

A word of another package is an error that names the right one:

```{.python .error}
plot.y_axis(lim=(0, 50))
```

## `x2_axis`

{{method x2_axis}}

**Examples**

The same numbers once more at the top:

```python
plot.x2_axis()
```

Years at the top, months at the bottom:

```python
plot.x_axis(ticks="every 6").x2_axis(label="Years", multiply=1 / 12, ticks="every 1")
```

Words at the top, at places of the months below:

```python
plot.x2_axis(ticks={"First year": 6, "Second year": 18})
```

Another unit needs a name:

```{.python .error}
plot.x2_axis(multiply=1 / 12)
```

## `y2_axis`

{{method y2_axis}}

**Examples**

Bilirubin in both units that laboratories use:

```python
box.y_axis(label="Bilirubin (mg/dL)", scale="log").y2_axis(
    label="Bilirubin (µmol/L)", multiply=17.1
)
```

Degrees Fahrenheit beside degrees Celsius. The zero is another one, so `add` is needed too:

```python
fever = pd.DataFrame({"hour": [0, 4, 8, 12, 24], "celsius": [36.8, 38.4, 39.1, 38.2, 37.0]})
curve = ts.plot.Figure(fever, x="hour").add_line(y="celsius")
curve.y_axis(label="Temperature (°C)").y2_axis(label="Temperature (°F)", multiply=1.8, add=32)
```

## `axis_labels`

{{method axis_labels}}

**Example**

Larger, bold labels at both axes:

```python
plot.axis_labels(fontsize=11, bold=True)
```

## `tick_labels`

{{method tick_labels}}

**Example**

Smaller gray numbers at the x axis only:

```python
plot.tick_labels(axis="x", color="gray", fontsize=7)
```

## `axis_lines`

{{method axis_lines}}

**Examples**

The axis on the left without its line and ticks, as in many magazines:

```python
plot.axis_lines(axis="y", visible=False)
```

## `grid`

{{method grid}}

**Examples**

Lines in both directions:

```python
plot.grid()
```

No lines:

```python
plot.grid(visible=False)
```

Only across the y axis, dotted:

```python
plot.grid(axis="y", color="gray", linestyle="dotted")
```

## `minor_grid`

{{method minor_grid}}

**Examples**

A finer line at each month:

```python
plot.x_axis(ticks="every 6", minor_ticks="every 1").grid().minor_grid(axis="x")
```

## `borders`

{{method borders}}

**Example**

A line of 1 point around the plot:

```python
plot.borders(linewidth=1)
```
