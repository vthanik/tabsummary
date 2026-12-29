# Which table do I need?

First the tables, then the figures. Each part has a list for a clinical trial and one for an
article. Find your line, open the example, and put your own columns in.

## Words you will see

| Word | What it means |
|---|---|
| Population | The people a table counts. You choose it with `where=` |
| Safety population | Everybody who got the treatment, by the treatment they really got |
| Efficacy population | Everybody who can show if the drug works, by the treatment they were planned to get |
| Baseline | The last value before the treatment |
| ADaM | The usual tables of a trial, ready for analysis: `adsl` has one row for each person, `adae` one for each adverse event |

## Tables

### Tables of a clinical trial

The [examples](../examples/index.md) have the same groups. `tr` is the package `tabular-report`, which
puts a table on a page.

| Group | Table | Your data | You use |
|---|---|---|---|
| Study population | [Analysis populations](../examples/populations.md) | `adsl` | `.counts` |
| | [Enrollment by country and site](../examples/enrolment.md) | `adsl` | `.counts` |
| | [Demographics](../examples/demographics.md) | `adsl` | `.summary` |
| | [Frequencies with a cumulative percent](../examples/frequency.md) | `adsl` | `.summary` |
| | [Medical history](../examples/medical-history.md) | `admh` | `.counts` |
| | [Disposition](../examples/disposition.md): who finished, and why others stopped | `adsl` | `.counts` |
| | [Protocol deviations](../examples/deviations.md) | `addv` | `.counts` |
| Exposure and medications | [Extent of exposure](../examples/exposure.md) | `adsl` or `adex` | `.summary` |
| | [Concomitant medications](../examples/medications.md) | `adcm` | `.counts` |
| Efficacy | [Best overall response](../examples/response.md) | `adrs` | `.summary` |
| | [Overall survival](../examples/survival-trial.md) | `adtte` | `.survival` |
| | [Change from baseline](../examples/ancova.md) | `adqs` or another score | `.over_time` |
| Adverse events | [Adverse events: overview](../examples/adverse-events-overview.md) | `adae` | `.counts` |
| | [By class and term](../examples/adverse-events-class-term.md) | `adae` | `.counts` |
| | [By maximum severity](../examples/adverse-events-severity.md) | `adae` | `.counts` |
| | [By grade group](../examples/adverse-events-grade.md) | `adae` | `.counts` |
| | [For 100 years of treatment](../examples/adverse-events-exposure.md) | `adae` | `.counts` |
| | [By age group](../examples/adverse-events-age.md) | `adae` | `.counts` |
| | [Deaths](../examples/deaths.md) | `adsl` | `.counts` |
| | [Listing of adverse events](../examples/listing.md) | `adae` | `tr.Report` |
| Laboratory | [Laboratory values by visit](../examples/lab-by-visit.md) | `adlb` | `.over_time` |
| | [Laboratory shift](../examples/lab-shift.md) | `adlb` | `.crosstab` |
| | [Worst grade](../examples/lab-grade.md) | `adlb` with grades | `.counts` |
| | [Marked abnormalities](../examples/lab-marked.md) | `adlb` with limits | `.counts` |
| Vital signs, ECG, drug levels | [Vital signs](../examples/vital-below.md) | `advs` | `.over_time` |
| | [ECG: QTc interval](../examples/ecg.md) | `adeg` | `.counts` |
| | [Pharmacokinetic parameters](../examples/concentration.md) | `adpp` | `.summary` |

The CDISC standard for trial data (SDTM) sorts what is recorded into three classes:

| Class | What it holds | Where you find it above |
|---|---|---|
| Interventions | What a person took or was given | Exposure and medications |
| Events | What happened to the person, planned or not | Adverse events, medical history, disposition, deviations |
| Findings | What somebody measured or asked, such as a blood test | Laboratory, vital signs, ECG, drug levels |

Study population and efficacy are parts of the study report. They are not classes of the data.

### Choose the population first

Make one line for each population, and give it the name you use in the study:

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EFFFL": "Y"})
```

| Table | Start with |
|---|---|
| Adverse events, laboratory, vital signs, exposure | `safety.` |
| Response, survival, change of a score | `efficacy.` |

Look at the numbers in the heading. Here `efficacy` counts fewer people:

```python
efficacy.summary(["AGE"]).stats("mean (sd)")
```

### Tables of an article

Journals ask for the parts of a reporting guideline: CONSORT for a randomized trial, STROBE for a
study that only watches people. Both start with who took part, then the results.

| Part of the article | What it shows | Table | You use |
|---|---|---|---|
| Participants | Who they are, the usual Table 1 | [Baseline characteristics](../examples/table-one.md) | `ts.summary` |
| | The same with the look of a journal | [Table 1 of a journal](../examples/table-one-journal.md) | `tr.journal` |
| | How alike randomized groups are | [With standardized differences](../examples/table-one-balance.md) | `.compare` |
| Comparing groups | The mean ± SD of several groups | [Means of three groups](../examples/means-groups.md) | `ts.summary` |
| | How often the outcome happened in each part | [With and without the outcome](../examples/by-outcome.md) | `ts.summary` |
| | A number before and after | [Before and after a therapy](../examples/before-after.md) | `.compare` |
| | Which numbers go together | [Correlation matrix](../examples/correlations.md) | `ts.from_numbers` |
| | A number at several times | [Body weight over time](../examples/growth.md) | `ts.over_time` |
| | How often something happened | [Injuries by sport](../examples/injuries.md) | `ts.counts` |
| | Adverse events of the treatment | [Adverse events compared with placebo](../examples/adverse-events-difference.md) | `ts.counts` |
| | The effect in parts of the people | [Survival by subgroup](../examples/subgroups.md) | `.subgroups` |
| Regression | What goes with an outcome of yes or no | [Predictors, yes or no](../examples/factors-yes-no.md) | `ts.model` |
| | Several models beside each other | [Three linear models](../examples/models-beside.md) | `ts.combine` |
| Survival | Time until something happened | [Survival by sex](../examples/survival-article.md) | `ts.survival` |
| | What goes with it | [Predictors of death](../examples/factors-survival.md) | `ts.model` |
| Diagnosis | How well a test finds the sick | [Sensitivity and specificity](../examples/diagnosis.md) | `ts.stat.diagnostic` |
| Reviews | One line for each study | [Studies of a review](../examples/review-studies.md) | `ts.from_numbers` |

An article has no `SAFFL` and no `adsl`. Write the names of your own columns:
`ts.summary(patients, ["age", "sex"], by="group")`.

## Figures

### Figures of a clinical trial

| Group | What it shows | Figure | You use |
|---|---|---|---|
| Patients and efficacy | How many were asked, took part and stayed | [Patient flow](../examples/figure-flow.md) | `ts.plot.flow` |
| | Who is still alive at each time | [Kaplan-Meier curves](../examples/figure-survival.md) | `table.plot` |
| | The effect in each subgroup | [Forest plot](../examples/figure-forest.md) | `table.plot` |
| | The best change of each patient | [Waterfall](../examples/figure-waterfall.md) | `ts.plot.waterfall` |
| | How long each patient was treated | [Swimmer](../examples/figure-swimmer.md) | `ts.plot.swimmer` |
| | The change of each patient over time | [Spider](../examples/figure-spider.md) | `ts.plot.spider` |
| | How many patients reach each change | [Cumulative distribution](../examples/figure-ecdf.md) | `ts.plot.ecdf` |
| Adverse events | Percent, and difference to placebo | [Dots and intervals](../examples/figure-dots.md) | `ts.plot.dots` |
| | Time until a patient stops because of one | [Time to stopping](../examples/figure-incidence.md) | `ts.plot.cumulative_incidence` |
| | Many events in many groups | [Heat map](../examples/figure-heatmap.md) | `ts.plot.heatmap` |
| | Who had both of two events | [Venn](../examples/figure-venn.md) | `ts.plot.venn` |
| | Which events come together | [Combinations](../examples/figure-upset.md) | `ts.plot.upset` |
| | The events of one patient | [Timeline](../examples/figure-timeline.md) | `ts.plot.timeline` |
| | Everything about one patient | [Patient profile](../examples/figure-profile.md) | `ts.plot.profile` |
| Laboratory and vital signs | The start against the highest value | [Shift plot](../examples/figure-shift.md) | `ts.plot.shift` |
| | Possible liver injury | [Hy's law](../examples/figure-liver.md) | `ts.plot.hys_law` |
| | The mean at each visit | [Mean change](../examples/figure-means.md) | `ts.plot.means` |

### Figures of an article

| What it shows | Figure | You use |
|---|---|---|
| How many took part and stayed | [Flow of the participants](../examples/figure-flow-article.md) | `ts.plot.flow` |
| Do two measurements go together? | [Correlation](../examples/figure-scatter.md) | `ts.plot.scatter` |
| What goes with the outcome? | [Odds ratios of a model](../examples/figure-odds.md) | `table.plot` |
| Time until something happened | [Survival curves](../examples/figure-survival-article.md) | `table.plot` |
| How well does a test find the sick? | [ROC curves](../examples/figure-roc.md) | `ts.plot.roc` |
| Do two devices give the same number? | [Agreement](../examples/figure-agreement.md) | `ts.plot.bland_altman` |
| What did each study of a review find? | [Forest plot of a review](../examples/figure-review.md) | `ts.plot.forest` |

[All kinds of figures](../reference/plot/index.md)

## Layout of the page

These examples change the page, not the numbers:

| What you need | Example |
|---|---|
| The study and the page number at the edges | [Page header and footer](../examples/page-header.md) |
| A page for each test | [One page for each](../examples/one-page-each.md) |
| Room for many columns | [A wide table](../examples/wide-table.md) |
| A table although nobody had it | [Nobody in it](../examples/no-data.md) |
| One file with everything | [Several tables in one file](../examples/several-outputs.md) |
| Your own notes and symbols | [Notes and marks](../examples/footnotes.md) |
| High values that stand out | [Colored cells](../examples/coloured-cells.md) |
| Another look | [Fonts, colors and borders](../examples/fonts-borders.md) |

## Where the groups come from

- Trial: [CDISC SDTM Implementation Guide](https://www.cdisc.org/standards/foundational/sdtmig), and
  [ICH E3](https://database.ich.org/sites/default/files/E3_Guideline.pdf) for the study report. In E3
  the tables stand under 14.1 (demographic data), 14.2 (efficacy) and 14.3 (safety). The table numbers
  of our examples follow that.
- Article: [CONSORT 2025](https://www.equator-network.org/reporting-guidelines/consort/) and
  [STROBE](https://www.strobe-statement.org/).
