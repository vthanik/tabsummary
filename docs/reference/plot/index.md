# Figures

Write `ts.plot.` before the name: `ts.plot.survival(...)`. Each name opens a page with its
parameters and with examples that you can copy.

{{boxes}}

`patients.plot.waterfall(...)` is the same with the people of `ts.subject_data`: `id=`, `by=` and
`out_of=` are then known. [Examples](../../guide/figures.md)

## Words of all figures

Each figure takes the words that make sense for it. Its own page lists them.

{{figure_words}}

## What comes out

| | |
|---|---|
| `figure.save("figure.pdf")` | A file: `.pdf`, `.png`, `.svg` or `.html` |
| `figure.numbers` | The numbers that are drawn, as a data frame |
| `figure.notes` | Who is not shown, and which methods |
| `figure.axes`, `figure.pages` | The normal objects of matplotlib |
| `tr.figure(figure)` | On a page, with a title: PDF, Word and RTF |

## Parameters

`id`
:   The column that names the patient: `id="USUBJID"`. You need it if a patient has several rows, if
    you use `out_of=`, or if the figure draws one line for each patient. After
    [`ts.subject_data`](../subject_data.md) it is known.

`by`
:   The column with the groups, for example the treatment. Each group gets its own color, and in
    many figures its own line type and symbol.

    - One name: `by="TRT01A"`.
    - Two names: `by=["TRT01A", "SEX"]`. Each pair, such as "Placebo, F", is a group.

    If you leave it out, everybody is in one group. After `ts.subject_data` you can write another
    column here, and it holds for this figure only.

`out_of`
:   The table with all patients, one row for each. You need it if your data do not know the group of
    a patient, or if patients without an event are not in them: `out_of=adsl`. The figure finds the
    patient through `id=`, so both tables must have this column. After `ts.subject_data` it is
    known.

`where`
:   Which rows of your data are drawn. The column stands first, then the condition.

    - One value: `{"PARAMCD": "SYSBP"}`.
    - One of several values: `{"AVISIT": ["Week 8", "Week 16"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"AGE": ">=65"}`. Two rules together:
      `{"AGE": ">=65, <75"}`.
    - An empty cell: `{"DTHMONTH": None}`.

    With two columns, both conditions must be true. If you leave it out, all rows are used.

`levels`
:   The order and the names of values: of the groups, the visits, the small figures of `panels=`,
    and of the values in `marks=`. The column stands first, then one of these:

    - A list gives the order: `{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list as the value joins values:
      `{"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}`.

    A value that you do not name is left out, and a note counts it. So this is also the way to
    choose groups. The new names are those that you write in `colors=`, `line_types=` and
    `symbols=`.

`pool`
:   One more group that joins others: `pool={"Any dose": ["Low Dose", "High Dose"]}`. The single
    groups stay. Use `levels=` if you want only the joined one.

`total`
:   One more group with everybody. `True` calls it "Total", a text is your own name:
    `total="All patients"`.

`labels`
:   The names of your columns as the reader sees them, on the axes, in the legend and as headings:
    `labels={"AVAL": "Systolic blood pressure (mmHg)"}`. One dictionary can serve all your figures.
    If your table has labels, as a file of SAS has, you do not need it. For one axis alone write
    `"label"` in `x_axis=` or `y_axis=`.

`colors`
:   The color of each group, or of each part of a bar:
    `colors={"Placebo": "#8A8F98", "High Dose": "firebrick"}`. The name in the legend stands first,
    then the color.

    - A code with six signs, `"#C0392B"`, as you find it in every drawing program.
    - An English name: `"orange"`, `"firebrick"`, `"navy"`, `"grey"`. All names of matplotlib work.

    A group that you do not name keeps its color. The colors that you get can be told apart by
    color-blind readers and in a grey print. Look at your own ones in grey too.

`line_types`
:   How the line of each group is drawn, so that the groups stay apart without color. The words are
    `"solid"`, `"dashed"`, `"dotted"`, `"dash-dot"` and `"long dash"`.

    - A dictionary: `{"Placebo": "solid", "High Dose": "dotted"}`. A group that you do not name
      keeps its line.
    - One word for all groups: `"solid"`.

    If you leave it out, each group has its own line type.

`symbols`
:   The symbol of each group on the points. The words are `"circle"`, `"square"`, `"triangle"`
    (points up), `"down"` (a triangle that points down), `"diamond"`, `"star"`, `"plus"`, `"cross"`
    and `"line"` (a short upright line).

    - A dictionary: `{"Placebo": "circle", "High Dose": "square"}`.
    - One word for all groups: `"circle"`.

    If you leave it out, each group has its own symbol. On survival curves the symbols mark the
    censored patients.

`x_axis`
:   The lower axis. Write a dictionary with only the words that you want to change:

    - `"label"`: the text under the axis.
    - `"ticks"`: where the marks with a number stand. `"every 3"` is the easiest way.
      `"0 to 24 by 6"` says from where to where, and you can add single places with a comma:
      `"0 to 12 by 3, 24"`. A list gives the places, `[0, 6, 12]`. A dictionary gives your own
      texts, `{"Start": 0, "One year": 12}`.
    - `"min"` and `"max"`: where the axis begins and ends. Values outside are not seen, and in many
      figures a note counts them.
    - `"scale"`: `"linear"` is the normal axis. On a `"log"` axis the same factor is always the same
      distance: from 1 to 10 is as far as from 10 to 100. Take it if a few values are much higher
      than the others. It has no place for 0 and for values below 0.
    - `"base"`: only for a log axis. The marks stand at 1, 10, 100, and with `2` at 1, 2, 4, 8.
    - `"show"`: how the numbers look. `"number"` is what you get. `"percent"` multiplies by 100 and
      adds the sign, so 0.2 becomes 20%. For a log axis there are `"power"`, which prints 10², and
      `"exponent"`, which prints only the 2.
    - `"reverse"`: `True` turns the axis round, so that the smallest value stands at the other end.

    `"log"` alone is short for `{"scale": "log"}`.

`y_axis`
:   The axis at the left, with the same words as `x_axis=`:
    `{"label": "Change (mmHg)", "min": -20, "max": 10}`.

`x_lines`
:   Upright lines that help the reader, for example the end of the treatment.

    - A dictionary: the place first, then the text. `{24: "End of treatment"}`.
    - A list of places, for lines without a text: `[8, 16]`.
    - One number: `24`.

    The axis gets longer if a line needs it. A line beyond your own `"min"` or `"max"` stops with a
    message.

`y_lines`
:   The same for lines from left to right: `{0: "No change"}`.

`panels`
:   A column that cuts the figure into small figures, one for each value: `panels="SEX"`. All have
    the same axes, so you can compare them. Order and names come from `levels=`. Up to three stand
    side by side.

`marks`
:   Events with a symbol of their own, in figures with a lane, a bar or a line for each patient.
    Your name for the legend stands first, then a dictionary:
    `{"Death": {"day": "DTHMONTH", "symbol": "square"}}`. The number after the name in the legend
    counts the patients. The words of the inner dictionary:

    - `"day"`: the column with the time of the event, in the unit of the figure. An empty cell means
      that it did not happen. Without it the symbol stands at the end of the lane.
    - `"data"`: the table with the events, if it is not the table of the patients.
    - `"where"`: which rows, with the conditions of `where=`.
    - `"keep"`: `"first"` or `"last"` draws one event for each patient. Without it all are drawn.
    - `"split"`: a column. Each of its values gets its own symbol and its own place in the legend.
    - `"symbol"`: one of the words of `symbols=`, or `"arrow"` for something that goes on.
    - `"color"`: a color as in `colors=`.
    - `"fill"`: `False` draws the symbol empty.
    - `"id"`: the column with the patient, if `"data"` calls it something else.

    You can leave out every word. Symbols and colors are then chosen so that no two marks look the
    same.

`numbers_below`
:   Rows of numbers under the axis of time, one for each group.

    - Figures of means and boxes: the words of [`.stats()`](../stats.md), `["n", "mean (sd)"]`. You
      get `"n"`, the number of patients at each visit.
    - Survival and cumulative incidence: `"at risk"` (how many are still followed), `"events"` and
      `"censored"` (how many until then). You get `"at risk"`.
    - One word, `"n"`, for one block of rows.
    - `False`: no numbers.

`legend`
:   Where the legend stands: `"bottom"` below the figure, which you get, `"right"` or `"top"`.
    `False` leaves it out. It never covers the data.

`size`
:   Width and height in inches: `size=(7.2, 3.9)`. This is what most figures get, and it fits on a
    page of a report. The letters keep their size, so a larger figure has more room and not larger
    texts.

`decimal_mark`
:   `","` prints 1,5 and not 1.5, for readers in many countries of Europe. It changes the axes, the
    legend and all printed numbers.

`per_page`
:   How many rows or patients stand on one page: `per_page=10`. The rest goes on the next page, with
    the same axes. If you leave it out, a page has at most 20.

## Examples

Most examples show the blood pressure in a public CDISC study: `adsl` has one row for each patient,
`advs` one row for each patient and visit. `chicks` has the weight of young chickens with four kinds
of food. Each figure takes these words in the same way.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
chicks = pd.read_csv("data/chicks.csv")
```

### `id` and `by=`: who, and in which group

```python
ts.plot.means(chicks, "weight", time="day", id="chick", by="diet")
```

Two columns in `by=` make a group of each pair:

```python
ts.plot.boxplot(adsl, "AGE", by=["TRT01A", "SEX"])
```

### `out_of=`: the groups are in another table

`advs` has no treatment. It comes from `adsl`, where the patient has the same `USUBJID`:

```python
pressure = {"PARAMCD": "SYSBP"}
ts.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    id="USUBJID",
    by="TRT01A",
    out_of=adsl,
)
```

With `ts.subject_data` you say this once, and all figures know it:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AVAL": "Systolic blood pressure (mmHg)", "AVISIT": "Visit"},
)
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure)
```

### `where=`: only some rows

A text or a number means "equal", a list means "one of these":

```python
some = {"PARAMCD": "SYSBP", "AVISIT": ["Baseline", "Week 24"]}
safety.plot.means(advs, "AVAL", time="AVISIT", where=some)
```

A rule for numbers, here for patients with a high value at the start:

```python
high = {"PARAMCD": "SYSBP", "BASE": ">=140"}
safety.plot.means(advs, "AVAL", time="AVISIT", where=high)
```

### `levels=`: order, names and joined groups

A list gives the order, and only these groups are drawn:

```python
two = {"TRT01A": ["High Dose", "Placebo"]}
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure, levels=two)
```

A dictionary gives new names. A list inside joins groups:

```python
joined = {"TRT01A": {"Control": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}
safety.plot.means(advs, "AVAL", time="AVISIT", where=pressure, levels=joined)
```

### `pool=`: one more group for joined groups

```python
safety.plot.boxplot("AGE", pool={"Any dose": ["Low Dose", "High Dose"]})
```

### `total=`: one more group with everybody

```python
safety.plot.boxplot("AGE", total=True)
```

With your own name:

```python
safety.plot.boxplot("AGE", total="All patients")
```

### `labels=`: the names of your columns

```python
safety.plot.boxplot("AGE", labels={"AGE": "Age (years)"})
```

### `colors=`: your own colors

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    colors={"Placebo": "grey", "Low Dose": "orange", "High Dose": "#C0392B"},
)
```

### `line_types=`: all five line types

`liver` has patients with a liver disease, in four stages. `total=` adds a fifth curve:

```python
liver = pd.read_csv("data/liver.csv")
ts.plot.survival(
    liver,
    time="days",
    event={"outcome": "died"},
    by="stage",
    total="All stages",
    line_types={
        "1": "solid",
        "2": "dashed",
        "3": "dotted",
        "4": "dash-dot",
        "All stages": "long dash",
    },
    censored=False,
    medians=False,
    time_unit="days",
    show_in="years",
)
```

One word for all groups. Color and symbol still tell them apart:

```python
growth = {"time": "day", "id": "chick", "by": "diet"}
ts.plot.means(chicks, "weight", **growth, line_types="solid")
```

### `symbols=`: all nine symbols

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    total="All diets",
    symbols={
        "Diet 1": "circle",
        "Diet 2": "square",
        "Diet 3": "triangle",
        "Diet 4": "down",
        "All diets": "diamond",
    },
)
```

The other four:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    symbols={"Diet 1": "star", "Diet 2": "plus", "Diet 3": "cross", "Diet 4": "line"},
)
```

One word for all groups:

```python
ts.plot.means(chicks, "weight", **growth, symbols="circle")
```

### `x_axis=` and `y_axis=`: the axes

`"label"` is the text at the axis. `"ticks"` says where the marks stand, and `"every 7"` is one mark
for each week:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"label": "Age (days)", "ticks": "every 7"},
    y_axis={"label": "Weight (g)"},
)
```

`"min"` and `"max"` are the ends of the axis. `"ticks"` can also say from where to where, with
single places after a comma:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"ticks": "0 to 14 by 7, 21"},
    y_axis={"min": 0, "max": 300, "ticks": "0 to 300 by 100"},
)
```

A list gives the places, and a dictionary your own texts:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_axis={"ticks": {"Born": 0, "1 week": 7, "2 weeks": 14, "3 weeks": 21}},
    y_axis={"ticks": [50, 100, 200]},
)
```

### `"scale"`, `"base"` and `"show"`: a log axis

Bilirubin is a yellow substance in the blood, and a few patients with a liver disease have very much
of it. On the normal axis the boxes are pressed together:

```python
bilirubin = {"by": "stage", "labels": {"bilirubin": "Bilirubin (mg/dL)"}}
ts.plot.boxplot(liver, "bilirubin", **bilirubin)
```

`"log"` alone is short for `{"scale": "log"}`:

```python
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis="log")
```

`"base": 2` puts a mark at each doubling:

```python
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis={"scale": "log", "base": 2})
```

`"show": "power"` prints the marks as powers:

```python
powers = {"scale": "log", "base": 2, "show": "power"}
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis=powers)
```

`"show": "exponent"` prints only the small number. Say in the label what it is:

```python
exponents = {
    "scale": "log",
    "base": 2,
    "show": "exponent",
    "label": "Bilirubin, log2 of mg/dL",
}
ts.plot.boxplot(liver, "bilirubin", **bilirubin, y_axis=exponents)
```

### `"show": "percent"`: a share as a percent

`share` is the change divided by the start, so 0.1 means 10%:

```python
shares = advs.assign(share=advs["CHG"] / advs["BASE"])
later = {"AVISIT": ["Week 8", "Week 16", "Week 24"]}
safety.plot.means(
    shares,
    "share",
    time="AVISIT",
    where=pressure,
    levels=later,
    y_axis={"show": "percent", "label": "Change of blood pressure"},
)
```

### `"reverse"`: an axis that is turned round

In this memory test more points mean a worse memory. With the axis turned round, a line that goes
down means that it gets worse:

```python
memory = pd.read_csv("data/adqs.csv")
safety.plot.means(
    memory,
    "CHG",
    time="AVISIT",
    levels=later,
    y_axis={"reverse": True, "label": "Change of the memory score"},
)
```

### `x_lines=` and `y_lines=`: lines that help the reader

A dictionary has the place first, then the text:

```python
ts.plot.means(
    chicks,
    "weight",
    **growth,
    x_lines={14: "Two weeks"},
    y_lines={41: "Weight at birth"},
)
```

A list or one number makes lines without a text:

```python
ts.plot.means(chicks, "weight", **growth, x_lines=[7, 14], y_lines=100)
```

### `panels=`: a small figure for each value

`levels=` gives the names and the order:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    panels="SEX",
    levels={"SEX": {"Women": "F", "Men": "M"}},
)
```

### `marks=`: events with a symbol

Each lane is a patient with cancer, and its length is the time on treatment. The patients are made
up. `"day"` is the column with the time. A mark without `"day"` stands at the end of the lane:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
responses = pd.read_csv("data/cancer_adrs.csv")
scans = pd.read_csv("data/cancer_adtr.csv")
patients = ts.subject_data(
    cancer,
    id="USUBJID",
    where={"STAGE": "III", "AGE": ">=65", "TRT01P": "New drug"},
    labels={"USUBJID": "Patient", "TRTDURM": "Months"},
)
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment goes on": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
)
```

`"data"` is another table with events. `"split"` gives each value of a column its own symbol:

```python
patients.plot.swimmer(
    "TRTDURM",
    marks={"Response": {"data": responses, "day": "STARTM", "split": "AVALC"}},
)
```

`"keep"` takes only the first or the last event of each patient. `"fill": False` draws it empty.
`"id"` is needed here because the other table has another name for the patient:

```python
other = scans.rename(columns={"USUBJID": "patient_no"})
smaller = {
    "data": other,
    "id": "patient_no",
    "day": "MONTH",
    "where": {"PCHG": "<=-30"},
}
patients.plot.swimmer(
    "TRTDURM",
    marks={
        "First scan with 30% less": {**smaller, "keep": "first", "symbol": "triangle"},
        "Last one": {**smaller, "keep": "last", "symbol": "down", "fill": False},
    },
)
```

### `numbers_below=`: numbers under the axis

In a figure of means you can take the words of a table:

```python
safety.plot.means(
    advs,
    "AVAL",
    time="AVISIT",
    where=pressure,
    numbers_below=["n", "mean (sd)"],
)
```

Under a curve over time there are three words:

```python
lung = pd.read_csv("data/lung.csv")
survival = {"time": "days", "event": {"died": 1}, "by": "sex"}
ts.plot.survival(lung, **survival, numbers_below=["at risk", "events", "censored"])
```

One word is enough for one block:

```python
ts.plot.survival(lung, **survival, numbers_below="events")
```

`False` takes the numbers away:

```python
ts.plot.survival(lung, **survival, numbers_below=False)
```

### `legend=`: all places

`"bottom"` is what you get if you write nothing:

```python
ts.plot.means(chicks, "weight", **growth, legend="bottom")
```

Beside the figure:

```python
ts.plot.means(chicks, "weight", **growth, legend="right")
```

Above the figure:

```python
ts.plot.means(chicks, "weight", **growth, legend="top")
```

`False` leaves it out:

```python
ts.plot.means(chicks, "weight", **growth, legend=False)
```

### `size=`: width and height

In inches. Here the figure is small enough for one column of a journal:

```python
ts.plot.means(chicks, "weight", **growth, size=(3.5, 3))
```

### `decimal_mark=`: a comma

```python
ts.plot.boxplot(liver, "albumin", by="stage", decimal_mark=",")
```

### `per_page=`: so many patients on each page

```python
patients.plot.swimmer("TRTDURM", per_page=6)
```

### When something is wrong

A word that an axis does not know stops, and the message shows the nearest one:

```{.python .error}
ts.plot.means(chicks, "weight", **growth, x_axis={"tick": "every 7"})
```

Not every word has a meaning in every figure:

```{.python .error}
ts.plot.means(chicks, "weight", **growth, marks={"Death": {"day": "day"}})
```
