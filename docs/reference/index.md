# API reference

All functions of the package: first the tables, then the [figures](plot/index.md). Each function has
its own page with its parameters and with examples that you can copy. Only the options of a model
stand together on one page, and the single statistics on one page for each topic.

{{boxes}}

All tables follow the same pattern. A function creates the table, methods change it, and at the
end you print or save it:

```{.python .skip}
ts.summary(data, columns, by="group").stats("mean (sd)").p_values()
```

## Which function do I need?

In the calls below, `safety` is `ts.subject_data(adsl, id="USUBJID", by="TRT01A")`, `terms` is
`{"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"}`, and `severity` is `{"AESEV": ["MILD", "MODERATE",
"SEVERE"]}`.

<div class="names" markdown>

| Table | Call |
|---|---|
| Demographics, with a total column | `safety.summary(["AGE", "SEX"], total=True)` |
| Overview of all columns of a data frame | `ts.describe(adsl)` |
| One column in detail | `ts.describe(adsl, "RACE")` |
| Two columns | `ts.crosstab(adsl, "RACE", "TRT01A")` |
| Frequencies with cumulative percentages | `safety.summary(["RACE"], sort="subjects").stats(categories=["n (%)", "cumulative %"])` |
| Medications by class and name | `safety.counts(adcm, {"CMCLAS": "Class", "CMDECOD": "Name"})` |
| Overview of adverse events | `safety.counts(adae, flags={"Any": {}, "Serious": {"AESER": "Y"}})` |
| Adverse events by class and term | `safety.counts(adae, terms)` |
| Adverse events in at least 5% of a group | `safety.counts(adae, terms, at_least="5%")` |
| Adverse events by worst severity | `safety.counts(adae, {"AEDECOD": "Preferred term", "AESEV": "Severity"}, highest="AESEV", levels=severity)` |
| Laboratory values and their change from baseline | `safety.over_time(adlb, ["AVAL", "CHG"], time="AVISIT", within="PARAM")` |
| Correlation of each pair of measurements | `safety.correlations(["AGE", "WEIGHTBL", "HEIGHTBL"])` |
| Laboratory shift table | `safety.crosstab(adlb, rows="BNRIND", columns="ANRIND", within="PARAM", where={"AVISIT": "Week 24"})` |
| Each single value, with statistics below | `ts.listing(adpc, "AVAL", rows="USUBJID", columns="HOUR").stats(["n", "mean (sd)"])` |
| Time to an event with the hazard ratio | `safety.survival(adtte, time="AVAL", event={"CNSR": 0}).compare("Placebo")` |
| Subgroup analysis | the same, then `.subgroups(["SEX", "AGEGR1"])` |

</div>

## Python syntax in the examples

If you are new to Python, this is all the syntax that the examples use:

| Code | Name | Meaning |
|---|---|---|
| `"Placebo"` | string (`str`) | A text, always in quotation marks |
| `12`, `0.95` | number (`int`, `float`) | Without quotation marks |
| `True`, `False` | `bool` | Yes or no, without quotation marks |
| `None` | `None` | No value |
| `["AGE", "SEX"]` | list (`list`) | Several values. Their order matters |
| `{"AGE": "Age (years)"}` | dictionary (`dict`) | Pairs of a key and a value, here a column and its label |
| `(7.2, 3.9)` | `tuple` | A fixed number of values, here width and height |
| `by="SEX"` | keyword argument | A parameter with its value. If you leave out a parameter, its default applies |
| `table.p_values()` | method | A function that belongs to an object, here to the table |
| `# text` | comment | Python ignores it |

## How to read a page

1. **The call** shows all parameters with their types and defaults. The parameters after `*` must be passed by name.
2. **Parameters** describes each one: the types it accepts, its default, and its meaning.
3. **Returns** and **Raises** describe the result and the possible errors.
4. **See also** links to related pages.
5. **Examples** shows code with its real output. The last example shows a common mistake and its message.
