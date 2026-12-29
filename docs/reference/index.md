# API reference

Everything that the package can do: first the tables, then the [figures](plot/index.md). Each
name opens a page with its parameters and with examples that you can copy.

{{boxes}}

Every table is made in the same way: ask one question, add the steps that you need, and take out
what you want.

```{.python .skip}
ts.summary(data, columns, by="group").stats("mean (sd)").p_values()
```

## Which table do I need?

`safety` is `ts.subject_data(adsl, id="USUBJID", by="TRT01A")`, and `terms` is
`{"AEBODSYS": "Class", "AEDECOD": "Term"}`. `severity` is `{"AESEV": ["MILD", "MODERATE", "SEVERE"]}`.

<div class="names" markdown>

| Table | You write |
|---|---|
| Demographics, with a total column | `safety.summary(["AGE", "SEX"], total=True)` |
| A first look at all columns | `safety.describe()` |
| A quick check of one column | `ts.describe(adsl, "RACE")` |
| A quick check of two columns | `ts.crosstab(adsl, "RACE", "TRT01A")` |
| How often each value occurs, added up | `safety.summary(["RACE"], sort="subjects").stats(categories=["n (%)", "cumulative %"])` |
| Medicines by class and name | `safety.counts(adcm, {"CMCLAS": "Class", "CMDECOD": "Name"})` |
| Overview of adverse events | `safety.counts(adae, flags={"Any": {}, "Serious": {"AESER": "Y"}})` |
| Adverse events by class and term | `safety.counts(adae, terms)` |
| Only terms in 5% or more | `safety.counts(adae, terms, at_least="5%")` |
| Worst severity of each term | `safety.counts(adae, {"AEDECOD": "Term", "AESEV": "Severity"}, highest="AESEV", levels=severity)` |
| Laboratory value and change | `safety.over_time(adlb, ["AVAL", "CHG"], time="AVISIT", within="PARAM")` |
| Laboratory shift | `safety.crosstab(adlb, rows="BNRIND", columns="ANRIND", within="PARAM", where={"AVISIT": "Week 24"})` |
| Survival with hazard ratio | `safety.survival(adtte, time="AVAL", event={"CNSR": 0}).compare("Placebo")` |
| Subgroups | the same, then `.subgroups(["SEX", "AGEGR1"])` |

</div>

## The signs in the code

You do not need to know Python well. These are the only signs that you meet in the examples.

| You see | It means |
|---|---|
| `"Placebo"` | A text. It always stands in quotation marks |
| `["age", "sex"]` | A list. The order counts |
| `{"age": "Age, years"}` | A dictionary. On the left the name in your data, on the right what you want for it |
| `by="sex"` | A parameter with its value. A parameter that you leave out keeps its default |
| `.p_values()` | A step. The dot joins it to the table before it |
| `True`, `False` | Yes and no, without quotation marks |
| `None` | Nothing, or not given |
| `# a note` | A note for people. Python does not read it |

## How a page is built

1. **The call**: all parameters with their defaults. You write only those that you want to change.
2. **Parameters**: what each one does, and which kind of value it takes.
3. **Returns**: what you get back.
4. **See also**: pages that go together with this one.
5. **Examples**: code to copy, and right below it what the code makes.
