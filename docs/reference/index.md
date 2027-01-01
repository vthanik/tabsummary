# API reference

All functions of the package: first the tables, then the [figures](plot/index.md). Each function has its own page with
its parameters and with examples that you can copy.

{{boxes}}

All tables follow the same pattern. `table` says what stands where, each `.add_` step adds rows or columns, and at the
end you save the table:

```{.python .skip}
(
    ts.table(data, id="patient", columns="treatment")
    .add_summary("age")
    .add_count("sex")
    .add_comparison("p-value")
    .title("Table 1", "Baseline characteristics")
    .save("table-1.pdf", "table-1.docx", "table-1.rtf", "table-1.xlsx")
)
```

## Which call do I need?

In the calls below, `safety` is `ts.subject_data(adsl, id="USUBJID", by="TRT01A")`.

<div class="names" markdown>

| Table | Call |
|---|---|
| Demographics, with a total column | `safety.table(total=True).add_summary("AGE").add_count("SEX")` |
| Overview of all columns of a data frame | `ts.describe(adsl)` |
| Two columns against each other | `safety.table(columns="SEX").add_count("RACE")` |
| Frequencies with cumulative percentages | `safety.table().add_count("RACE", stats="n (%) cumulative %")` |
| Overview of adverse events | `safety.table(adae).add_count(label="Any event").add_count(label="Serious", where={"AESER": "Y"})` |
| Adverse events by class and term | `safety.table(adae).add_count("AEDECOD", inside="AEBODSYS")` |
| Adverse events in at least 5% of a treatment | `safety.table(adae).add_count("AEDECOD", at_least="5%")` |
| Adverse events by highest severity | `safety.table(adae, per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]}).add_count("AESEV", inside="AEDECOD")` |
| Adverse events for each 100 years on treatment | `safety.table(adae).add_rate("AEDECOD", count="subjects", time="TRTDURD", time_unit="days")` |
| Laboratory values and their change from baseline | `safety.table(adlb, sections=["PARAM", "AVISIT"]).add_summary("AVAL", "CHG")` |
| Laboratory shift table | `safety.table(adlb, where={"AVISIT": "Week 24"}, sections="PARAM", columns=["TRT01A", "ANRIND"]).add_count("BNRIND")` |
| Difference and p-value | `safety.table().add_summary("AGE").add_comparison("difference (ci)", "p-value", to="Placebo")` |
| Time to an event with the hazard ratio | `safety.table(adtte).add_survival(time="AVAL", time_unit="days", event={"CNSR": 0}).add_comparison("hazard ratio (ci)", to="Placebo")` |
| Subgroup analysis | `safety.table(subgroups=["SEX", "AGEGR1"]).add_summary("AGE")` |
| Correlation of each pair of measurements | `ts.correlations(adsl, ["AGE", "WEIGHTBL", "HEIGHTBL"])` |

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
| `columns="SEX"` | keyword argument | A parameter with its value. If you leave out a parameter, its default applies |
| `table.add_count("SEX")` | method | A function that belongs to an object, here to the table |
| `( ... )` around several lines | brackets | One long command, with a step on each line |
| `# text` | comment | Python ignores it |

## How to read a page

1. **The call** shows all parameters with their types and defaults. The parameters after `*` must be passed by name.
2. **Parameters** describes each one: the types it accepts, its default, and its meaning.
3. **Returns** and **Raises** describe the result and the possible errors.
4. **See also** links to related pages.
5. **Examples** shows code with its real output. The last example shows a common mistake and its message.
