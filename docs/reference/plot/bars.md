{{signature}}

## See also

| | |
|---|---|
| [`plot.dots`](dots.md) | Percents of the groups, with the difference between them |
| [`plot.butterfly`](butterfly.md) | Bars of two groups back to back |
| [`Table.add_count`](../table/add_count.md) | The same numbers as a table |
| [Change a figure](../figure.md) | Legend, axes, colors, texts and size: a method for each part |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parts

{{parts}}

## Parameters

`data`
:   Data frame with one row for each subject, such as the best response, or one row for each event,
    such as an adverse event. A subject with the same event several times is counted once. For
    events, the figure also needs all subjects, from [`ts.subject_data`](../subject_data.md) or with
    `id` and `out_of`.

    After `ts.subject_data`, you can leave it out if the variable is in the data frame of the
    subjects, for example `safety.plot.bars("AGEGR1")` for the age groups.

`column`
:   Variable to count, for example `"BOR"`, the best response, or `"AEDECOD"`, the name of the adverse
    event. Each value has a bar for each group in `by`. Empty cells have a bar named
    [`Missing`](#missing-values).

`per_page`
:   Number of categories in one picture, for example `per_page=30`. The others are in the next pictures, with the
    same axis. Default: all in one picture. Not with `stack=True`, where a bar is a whole group.

`stack`
:   Divides the bars into parts.

    - `False`: bars side by side. This is the default.
    - `True`: one bar for each group, with all categories up to 100%. Each subject must have one
      value.
    - A variable, for example `"AESEV"`, the severity of the event: divides each bar by its values. A
      subject is counted once, at the highest value. The order of mild, moderate, severe, and of
      `Grade 1` to `Grade 5`, is known. For other values, list them in `levels`, the lowest first.

`stats`
:   What the bars and their numbers show: `"percent"` of subjects, or `"n"`, the number of subjects.
    `"percent (ci)"` also draws the confidence intervals. Their level and method can stand in the word, as in
    the tables: `"percent (90% exact ci)"`.

`horizontal`
:   Direction of the bars. `True`: horizontal. `False`: upright. Default: upright if all names have
    room below the bars, otherwise horizontal.

`at_least`
:   Shows only categories that reach this frequency in at least one group: a percent,
    `at_least="5%"`, or a number of subjects, `at_least=10`. Default: all. A note states the limit.
    Not available with `stack=True`.

`sort`
:   Order of the bars. If you list the values of the variable in `levels`, that order is used and
    `sort` has no effect. Default: a known order, or most subjects first. Known are the responses CR,
    PR, SD, PD and NE, the severities, the stages I to V, and values with numbers such as `Week 8`.

    - `ts.FREQUENCY`: most subjects first.
    - `ts.EVENTS`: most rows first. A subject can count several times.
    - `ts.ALPHABET`: alphabetical.
    - The name of a group, for example `"High Dose"`: the highest percent in this group first.
    - The name of a numeric variable of your data: the smallest value first.
    - A list of these, for example `["High Dose", ts.ALPHABET]`: the second rule decides where the
      first one finds no difference.

    `ts.FREQUENCY` counts subjects, `ts.EVENTS` counts all events.

`ascending`
:   Direction of `sort`, as in pandas. `True`: smallest number first, or A to Z. `False`: largest
    number first, or Z to A. If `sort` is a list, give one value for each rule. Default: the direction
    named in `sort`.

`at_risk`
:   For events that only some subjects can have. Give the name of the event first, then the condition
    for the subjects who can have it, for example `at_risk={"Prostate cancer": {"SEX": "M"}}`. The
    percent of this event is then calculated only for the men. If another subject has the event, it is
    not counted, and a warning says so. All other events do not change.

`percent_of`
:   What 100% is.

    - `ts.N`: all subjects of the group, also those without an event. This is the default.
    - `ts.WITH_RECORD`: the subjects of the group with at least one row in the data.
    - A variable of the subjects, for example `"STAGE"`, the stage of the disease: the subjects of the
      group with the same value in it, so that each bar has its own 100%. All subjects of a bar must
      have the same value. Otherwise use `panels`.

`percent_ci`
:   Method of the confidence interval that [`.intervals()`](#intervals-confidence-intervals) draws, with
    the same choices as in the tables: `"wilson"` (default), `"wilson corrected"`, `"exact"`,
    `"jeffreys"`, `"agresti-coull"`, `"wald"`, `"wald corrected"`, `"mid-p"` or `"blaker"`.
    [About these methods](../table/add_count.md#an-interval-for-the-percentage).

`confidence`
:   Confidence level of [`.intervals()`](#intervals-confidence-intervals), between 0 and 1, if `stats` names no
    interval. Default: 0.95.

## Examples

`cancer` is a simulated cancer trial with one row for each subject. `adsl` and `adae` come from
a public CDISC study, with one row for each subject and one row for each adverse event. Only
events that began after the first dose are used.

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]
```

### `column=` and `by=`: the percent of each group

`column` is the variable to count. `by` is the variable with the groups. Here: the best response of the tumor,
in the two treatments.

```python
ts.plot.bars(cancer, column="BOR", by="TRT01P")
```

The number of subjects in each group is in the legend. It is the 100% of the group. `column` is the second
parameter, so you can leave out its name:

```python
births = pd.read_csv("data/births.csv")
ts.plot.bars(
    births,
    "low_weight",
    by="smokes",
    levels={"low_weight": {"Below 2500 g": "yes", "2500 g or more": "no"}},
    labels={"low_weight": "Birth weight", "smokes": "Mother smokes"},
)
```

### `levels=`: order and names

A list sets the order, and a dictionary also the names. `ts.subject_data` contains the subjects and their
treatment, so that you say it only once:

```python
trial = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "BOR": {
            "Complete response": "CR",
            "Partial response": "PR",
            "Stable disease": "SD",
            "Progression": "PD",
            "Not evaluable": "NE",
        },
    },
    labels={"BOR": "Best response", "TRT01P": "Treatment", "STAGE": "Stage"},
)
trial.plot.bars("BOR")
```

### Adverse events

The data frame has one row for each event. The 100% are all subjects of `ts.subject_data`, also those
without an event. `at_least` keeps the frequent events:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity", "TRT01A": "Treatment"},
)
safety.plot.bars(adae, "AEDECOD", at_least="10%")
```

### `per_page=`: many categories on several pages

With `per_page=4`, each picture has four events:

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", per_page=4)
```

### `stack=` with a variable: by severity

Each bar is divided by the severity. The light part is mild, the dark one severe. A subject is counted once,
at the highest severity:

```python
severity = {"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}}
safety.plot.bars(adae, "AEDECOD", stack="AESEV", levels=severity, at_least="15%")
```

`panels=` with the variable of the groups gives each group its own plot, and each severity its own color:

```python
safety.plot.bars(
    adae, "AEDECOD", stack="AESEV", panels="TRT01A", levels=severity, at_least="15%"
)
```

Other values need `levels`, the lowest first. `AEREL` states whether the investigator related the event to
the drug:

```python
related = {
    "None": "NONE",
    "Remote": "REMOTE",
    "Possible": "POSSIBLE",
    "Probable": "PROBABLE",
}
safety.plot.bars(
    adae,
    "AEBODSYS",
    stack="AEREL",
    panels="TRT01A",
    at_least="25%",
    levels={"AEREL": related},
    labels={"AEBODSYS": "Body system", "AEREL": "Relation to the drug"},
)
```

### `stack=True`: all categories in one bar

The categories of a group form one bar that adds up to 100%:

```python
doses = pd.read_csv("data/dose_adsl.csv")
ts.plot.bars(doses, "BOR", by="DOSE", stack=True, labels={"BOR": "Best response"})
```

```python
trial.plot.bars("BOR", stack=True, horizontal=True)
```

### `.intervals()`: confidence intervals

```python
trial.plot.bars("BOR").intervals()
```

The note below the figure names the method and the confidence level.

### `percent_ci=`: the interval method

Use the method in your analysis plan. `"exact"` (Clopper-Pearson) is common for response rates, and often
wider than the others:

```python
trial.plot.bars("BOR", percent_ci="exact").intervals()
```

### `confidence=`: the confidence level

```python
trial.plot.bars("BOR", confidence=0.9).intervals()
```

`stats="percent (90% ci)"` gives the same figure. It can also name the method: `"percent (90% exact ci)"`.

### `.add_comparison()`: p-values

`to` is the reference group. Each category has its own p-value, not adjusted for the number of tests. They
stand below the axis:

```python
bars = trial.plot.bars("BOR")
bars.add_comparison("p-value", to="Chemotherapy")
```

`tests` chooses the test: `"chi-square"`, the default, without continuity correction, or `"fisher"`, Fisher's
exact test, also for small counts. If an expected count is below 5, a note says that the chi-square test is
only approximate.

`.add_bracket()` prints the p-value above two bars instead. `x` is the category where it stands:

```python
tested = bars.add_comparison("p-value", to="Chemotherapy", tests="fisher")
tested.add_bracket("Chemotherapy", "New drug", x="Complete response")
```

Without `x`, there is a bracket at each category. `text` changes what it says:

```python
tested.add_bracket("Chemotherapy", "New drug", text="p = {p-value}")
```

`plot.results` has all p-values, not rounded:

```python
results = tested.results
results.loc[results["statistic"] == "p-value", ["name", "versus", "group", "value", "text"]]
```

### `stats=`: the number of subjects

```python
injuries = pd.read_csv("data/injuries.csv")
players = pd.read_csv("data/players.csv")
ts.plot.bars(
    injuries,
    "body_part",
    id="player",
    out_of=players,
    stats="n",
    labels={"body_part": "Body part"},
).y_axis(label="Number of players")
```

### `.data_labels()`: the numbers at the bars

Bold, and in another size:

```python
trial.plot.bars("BOR").data_labels(fontsize=10, bold=True)
```

The percent beside the number, without decimals. The bars keep their length:

```python
trial.plot.bars("BOR").data_labels("n (%)", format=".0f")
```

Without them:

```python
trial.plot.bars("BOR").data_labels(visible=False)
```

### `.axis_table()`: numbers below the bars, or at the right

One row for each group, below upright bars. The words are patterns as in a table, made of `n`, `N` and
`percent`:

```python
trial.plot.bars("BOR").axis_table("n/N").data_labels(visible=False)
```

With horizontal bars they are columns at the right, each number beside its bar:

```python
trial.plot.bars("BOR", horizontal=True).axis_table("n/N", "percent").data_labels(
    visible=False
)
```

### `horizontal=`: the direction of the bars

Bars are horizontal if their names have no room below. `horizontal=False` makes them upright, and the
names and numbers are turned:

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", horizontal=False)
```

With horizontal bars, the category of a bracket stands at the y axis, so its place is `y`:

```python
(
    trial.plot.bars("BOR", horizontal=True)
    .add_comparison("p-value", to="Chemotherapy")
    .add_bracket("Chemotherapy", "New drug", y="Complete response")
)
```

### `at_least=`: frequent categories only

A percent that at least one group must reach:

```python
safety.plot.bars(adae, "AEDECOD", at_least="15%")
```

An integer is a number of subjects:

```python
safety.plot.bars(adae, "AEDECOD", at_least=15)
```

### `sort=`: sort the bars

`ts.EVENTS` counts all events, so a subject with three headaches is counted three times. Here, application site
irritation moves above rash: fewer subjects had it, but more often.

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", sort=ts.EVENTS)
```

By name:

```python
safety.plot.bars(adae, "AEDECOD", at_least="15%", sort=ts.ALPHABET)
```

By the percent in one group, the highest first:

```python
safety.plot.bars(adae, "AEDECOD", at_least="10%", sort="Placebo")
```

### `ascending=`: turn the order around

`ascending=True` puts the smallest first:

```python
safety.plot.bars(adae, "AEDECOD", at_least="15%", sort="High Dose", ascending=True)
```

### `.group()` and `.bars()`: colors and patterns

```python
trial.plot.bars("BOR").group("Chemotherapy", color="lightgray").group(
    "New drug", color="#1D4E9E"
)
```

With a pattern, the groups differ also in black and white:

```python
trial.plot.bars("BOR").group("New drug", hatch="//")
```

In stacked bars, `.group()` takes the name of a part:

```python
trial.plot.bars("BOR", stack=True).group("Progression", color="black")
```

### `.y_axis()`: the axis of the numbers

The axis always starts at 0, because the length of a bar shows the value. For horizontal bars, the axis of
the numbers is `.x_axis()`.

```python
trial.plot.bars("BOR").y_axis(label="Patients (%)", limits=(0, 100), ticks="every 25")
```

A line across the bars:

```python
trial.plot.bars("STAGE").add_refline(y=50, label="Half of the patients")
```

### `panels=`: a plot for each value

The second line of each label has the number of subjects in each group:

```python
trial.plot.bars("BOR", panels="STAGE")
```

### `at_risk=`: events that only some subjects can have

Only men have a prostate. Without `at_risk`, the 100% would include the women, and the percent would be too
small.

```python
safety.plot.bars(
    adae,
    "AEDECOD",
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Hyperhidrosis", "Headache"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
)
```

### `percent_of=`: what 100% is

With `ts.WITH_RECORD`, 100% are the subjects with at least one row in the data frame of events. Here: which
medications were taken by those who took any.

```python
adcm = pd.read_csv("data/adcm.csv")
safety.plot.bars(
    adcm,
    "CMCLAS",
    percent_of=ts.WITH_RECORD,
    at_least="10%",
    labels={"CMCLAS": "Type of medication"},
)
```

With a variable, each bar has its own 100%. Here: the response rate in each stage of the disease. The data are
the subjects with a response, and `percent_of="STAGE"` divides them by all subjects of the group in this
stage:

```python
response = cancer[cancer["BOR"].isin(["CR", "PR"])]
trial.plot.bars(response, "STAGE", percent_of="STAGE").y_axis(label="Response rate (%)")
```

### Missing values

Subjects with an empty cell are part of the 100%, and their bar is named `Missing`. In this data
frame about penguins, the sex of 11 animals is unknown:

```python
penguins = pd.read_csv("data/penguins.csv")
ts.plot.bars(penguins, "sex", by="species")
```

| Setting | Bar for empty cells | Counted in the 100% |
|---|---|---|
| None | `Missing` | Yes |
| `levels={"sex": ["Male", "Female"]}` | `Missing` | Yes |
| `levels={"sex": {"Male": "Male", "Female": "Female", "Not known": None}}` | `Not known` | Yes |
| `where={"sex": ["Male", "Female"]}` | None | No |

`where` leaves them out completely, so the percentages of the others increase:

```python
ts.plot.bars(penguins, "sex", by="species", where={"sex": ["Male", "Female"]})
```

A value that you leave out of `levels` has no bar, but it stays in the 100%. A note counts it.

### `total=`: a bar for all subjects

```python
age = {"AGEGR1": "Age group"}
safety.plot.bars("AGEGR1", total="All subjects", labels=age)
```

A bar for some of the groups together comes from `levels`:

```python
doses = {
    "Placebo": "Placebo",
    "Low Dose": "Low Dose",
    "High Dose": "High Dose",
    "Any dose": ["Low Dose", "High Dose"],
}
safety.plot.bars("AGEGR1", levels={"TRT01A": doses}, labels=age)
```

### Errors

`stack=True` requires a single value for each subject. A subject can have several adverse
events, so the parts would not add up to 100%:

```{.python .error}
safety.plot.bars(adae, "AEDECOD", stack=True)
```

An interval belongs to a whole bar:

```{.python .error}
trial.plot.bars("BOR", stack=True).intervals()
```

The axis cannot begin above 0:

```{.python .error}
trial.plot.bars("BOR").y_axis(limits=(10, 50))
```

`beside=` belongs to the rows below upright bars. At horizontal bars each number has its bar already:

```{.python .error}
trial.plot.bars("BOR", horizontal=True).axis_table("n", beside=True)
```
