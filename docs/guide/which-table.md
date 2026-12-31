# Which table do I need?

This page lists the common tables and figures, for a clinical trial and for a journal article. Find
the one you need, open the example, and replace the columns with your own.

To check new data before you create a table, start with [Get to know your data](first-look.md) and
[Check study data](check-data.md).

## Terms

| Term | Meaning |
|---|---|
| Analysis population | The subjects included in a table. Select them with `where` |
| Safety population | All subjects who received the study treatment, grouped by the treatment they actually received |
| Efficacy population | The subjects defined in the analysis plan for the efficacy analysis, usually grouped by planned treatment |
| Baseline | The last value before the first dose |
| ADaM | The CDISC standard for analysis data sets: `adsl` has one row per subject, `adae` one row per adverse event |

## Tables

### Tables of a clinical trial

The [examples](../examples/index.md) are arranged in similar groups. `tr` is the package
`tabreport`, which lays out a table on pages.

| Group | Table | Data set | Function |
|---|---|---|---|
| Study population | [Analysis populations](../examples/populations.md) | `adsl` | `.counts` |
| | [Enrollment by country and site](../examples/enrolment.md) | `adsl` | `.counts` |
| | [Demographics](../examples/demographics.md) | `adsl` | `.summary` |
| | [Frequencies and cumulative percentages](../examples/frequency.md) | `adsl` | `.summary` |
| | [Medical history](../examples/medical-history.md) | `admh` | `.counts` |
| | [Disposition](../examples/disposition.md): completion and reasons for discontinuation | `adsl` | `.counts` |
| | [Disposition with detailed reasons](../examples/disposition-reasons.md) | `adds` | `.counts` |
| | [Disposition in each study period](../examples/disposition-periods.md) | `adds` | `.counts` |
| | [Visits attended](../examples/visits.md) | `adlb` | `.counts` |
| | [Inclusion and exclusion criteria not met](../examples/criteria.md) | `adscreen` and `adie` | `.counts` |
| | [Protocol deviations](../examples/deviations.md) | `addv` | `.counts` |
| | [Reasons for exclusion from a population](../examples/populations-reasons.md) | `adexcl` | `.counts` |
| | [Questionnaires completed](../examples/questionnaires.md) | `adcoa` | `.summary` |
| | [Tobacco, alcohol and caffeine](../examples/substance-use.md) | `adsu` | `.summary` |
| Exposure and medications | [Extent of exposure](../examples/exposure.md) | `adsl` or `adex` | `.summary` |
| | [Dose, duration and patient-years](../examples/exposure-dose.md) | your own data | `.summary` |
| | [Cycles and dose intensity](../examples/exposure-cycles.md) | `adex` | `.summary` |
| | [Dose delays, interruptions and reductions](../examples/exposure-changes.md) | `adex` | `.counts` |
| | [Vaccine doses received](../examples/exposure-vaccine.md) | your own data | `.counts` |
| | [Concomitant medications](../examples/medications.md) | `adcm` | `.counts` |
| Efficacy | [Best overall response](../examples/response.md) | `adrs` | `.summary` |
| | [Overall survival](../examples/survival-trial.md) | `adtte` | `.survival` |
| | [Progression-free survival at fixed times](../examples/survival-time-points.md) | `adtte` | `.survival` |
| | [One page for each subgroup](../examples/survival-stage.md) | `adtte` | `.split_by` |
| | [Response in several subgroups](../examples/response-subgroups.md) | `adsl` or `adrs` | `ts.combine` |
| | [Response by dose, one page for each line of therapy](../examples/response-dose.md) | `adsl` or `adrs` | `.split_by` |
| | [Change from baseline](../examples/ancova.md) | `adqs` or similar | `.over_time` |
| | [Change at each visit, one row for each treatment](../examples/ancova-visits.md) | `adqs` or similar | `.over_time` |
| | [Intercurrent events](../examples/intercurrent-events.md) | `adice` | `.counts` |
| | [Intercurrent events up to each visit](../examples/intercurrent-events-visits.md) | `adice` | `.counts` |
| Adverse events | [Adverse events: overview](../examples/adverse-events-overview.md) | `adae` | `.counts` |
| | [Overview with serious events in their own block](../examples/adverse-events-overview-serious.md) | `adae` | `.counts` |
| | [Serious events: subjects, events, related and fatal](../examples/serious-adverse-events.md) | `adae` | `.counts` |
| | [One event of interest: characteristics and outcome](../examples/adverse-events-of-interest.md) | `adae` | `.counts` |
| | [Events of special interest with confidence intervals](../examples/adverse-events-special-interest.md) | `adae` | `.counts` |
| | [By system organ class and preferred term](../examples/adverse-events-class-term.md) | `adae` | `.counts` |
| | [With a row for any event in each class](../examples/adverse-events-any-event.md) | `adae` | `.counts` |
| | [Subjects and events in separate rows](../examples/adverse-events-rows.md) | `adae` | `.counts` |
| | [By descending frequency](../examples/adverse-events-descending.md) | `adae` | `.counts` |
| | [By maximum severity](../examples/adverse-events-severity.md) | `adae` | `.counts` |
| | [One column for each severity, one page for each treatment](../examples/adverse-events-severity-class.md) | `adae` | `.counts` |
| | [By grade group](../examples/adverse-events-grade.md) | `adae` | `.counts` |
| | [One column for each grade](../examples/adverse-events-grade-columns.md) | `adae` | `.counts` |
| | [After each dose](../examples/adverse-events-dose.md) | your own data | `.counts` |
| | [Dose-limiting toxicities](../examples/dose-limiting-toxicity.md) | `adae` | `.counts` |
| | [Application site events, counted as events](../examples/application-site-events.md) | `adae` | `.summary` |
| | [Per 100 patient-years](../examples/adverse-events-exposure.md) | `adae` | `.counts` |
| | [Per 100 patient-years, by highest grade](../examples/adverse-events-exposure-grade.md) | `adae` | `.counts` |
| | [By age group](../examples/adverse-events-age.md) | `adae` | `.counts` |
| | [Deaths](../examples/deaths.md) | `adsl` | `.counts` |
| | [Deaths with the numbers of the subjects](../examples/deaths-subjects.md) | `adae` | `tr.Report` |
| | [Listing of adverse events](../examples/listing.md) | `adae` | `tr.Report` |
| Vaccines and injections | [Vaccine reactions by highest grade](../examples/reactions-grade.md) | your own data | `.counts` |
| | [Any reaction after vaccination](../examples/reactions-any.md) | your own data | `.counts` |
| | [Fever, by temperature](../examples/reactions-fever.md) | your own data | `.counts` |
| | [Duration of reactions](../examples/reactions-duration.md) | your own data | `.summary` |
| | [Diary cards: returned and complete](../examples/diary.md) | your own data | `.counts` |
| | [Diary cards: entries on each day](../examples/diary-days.md) | your own data | `.counts` |
| | [Diary cards: entries made by the staff](../examples/diary-staff.md) | your own data | `.counts` |
| | [Injection site events: injections and events](../examples/injection-events.md) | your own data | `.counts` |
| | [Injection site events: size and effect](../examples/injection-size.md) | your own data | `.summary` |
| | [Injection site events: each subject](../examples/injection-subjects.md) | your own data | `.counts` |
| | [Injection site events at each visit](../examples/injection-visits.md) | your own data | `.counts` |
| Laboratory | [Laboratory values by visit](../examples/lab-by-visit.md) | `adlb` | `.over_time` |
| | [Laboratory shift table](../examples/lab-shift.md) | `adlb` | `.crosstab` |
| | [Shift at each visit](../examples/lab-shift-visits.md) | `adlb` | `.crosstab` |
| | [Shift with a row for missing values](../examples/lab-shift-missing.md) | `adlb` | `.counts` |
| | [Change to low, normal or high](../examples/lab-change-range.md) | `adlb` | `.crosstab` |
| | [Increase of the grade](../examples/lab-grade-increase.md) | `adlbgr` | `.crosstab` |
| | [Shift table by toxicity grade](../examples/lab-shift-grade.md) | `adlb` with grades | `.crosstab` |
| | [Grade at each visit](../examples/lab-grade-visit.md) | `adlb` with grades | `.crosstab` |
| | [Worst grade](../examples/lab-grade.md) | `adlb` with grades | `.counts` |
| | [Worst grade, grades in columns](../examples/lab-grade-columns.md) | `adlbgr` | `.counts` |
| | [Marked abnormalities](../examples/lab-marked.md) | `adlb` with limits | `.counts` |
| | [Low or high, by group of tests](../examples/lab-low-high.md) | `adlb` | `.counts` |
| | [Urinalysis: increase from baseline](../examples/urinalysis.md) | `adur` | `.counts` |
| | [Liver events](../examples/liver-events.md) | `adliver` | `.summary` |
| | [Liver biopsy and imaging](../examples/liver-biopsy.md) | `adliver` | `.counts` |
| | [Treatment started again after a liver event](../examples/liver-restart.md) | `adliver` | `.counts` |
| | [Times around a restart](../examples/liver-restart-times.md) | `adliver` | `.summary` |
| Vital signs, ECG, pharmacokinetics | [Vital signs](../examples/vital-below.md) | `advs` | `.over_time` |
| | [Categories of the change, treatments below each other](../examples/vital-change-rows.md) | `advs` | `.crosstab` |
| | [ECG: QTc interval](../examples/ecg.md) | `adeg` | `.counts` |
| | [Statistics in columns, treatments below each other](../examples/vital-statistics.md) | `advs` | `.over_time` |
| | [ECG: categories of the value and of the increase](../examples/ecg-categories.md) | `adeg` | `.over_time` |
| | [ECG: categories of the increase, treatments below each other](../examples/ecg-increase-rows.md) | `adeg` | `.crosstab` |
| | [ECG findings by visit](../examples/ecg-findings.md) | `adeg` | `.over_time` |
| | [Concentrations of each subject](../examples/concentration-subjects.md) | `adpc` | `ts.listing` |
| | [Concentrations: all statistics beside each other](../examples/concentration-statistics.md) | `adpc` | `.over_time` |
| | [Drug concentration over two days](../examples/figure-concentration.md) | `twodoses` | `ts.plot.concentration` |
| | [Drug concentration of each subject, with the mean](../examples/figure-concentration-subjects.md) | `twodoses` | `ts.plot.lines` |
| | [Pharmacokinetic parameters](../examples/concentration.md) | `adpp` | `.summary` |
| | [Pharmacokinetic parameters: all statistics](../examples/pk-parameters.md) | `adpp` | `.summary` |
| | [Groups compared with a ratio](../examples/pk-cohorts.md) | your own data | `.summary` |
| | [Dose proportionality](../examples/dose-proportionality.md) | your own data | `ts.model` |
| | [Food effect](../examples/food-effect.md) | your own data | `ts.model` |
| | [Crossover trial: ratio of geometric means](../examples/crossover.md) | `adpp` | `ts.model` |

The CDISC standard for collected data (SDTM) assigns most observations to three classes:

| Class | Content | Tables above |
|---|---|---|
| Interventions | Treatments that the subject took or received | Exposure and medications |
| Events | Planned and unplanned occurrences during or before the study | Adverse events, medical history, disposition, deviations |
| Findings | Results of measurements, tests and questionnaires | Laboratory, vital signs, ECG, pharmacokinetics |

Study population and efficacy are sections of the study report, not classes of the data.

### Define the analysis populations first

Create one object per population and give it a clear name:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EFFFL": "Y"})
```

| Table | Start with |
|---|---|
| Adverse events, laboratory, vital signs, exposure | `safety.` |
| Response, survival, change of a score | `efficacy.` |

The column headings show the size of each group. The efficacy population is smaller than the safety
population:

```python
efficacy.summary(["AGE"]).stats("mean (sd)")
```

### Tables of an article

Most journals ask authors to follow a reporting guideline: CONSORT for randomized trials, STROBE for
observational studies. Both start with the participants, then the results.

| Section | Content | Table | Function |
|---|---|---|---|
| Participants | Characteristics at baseline, the usual Table 1 | [Baseline characteristics](../examples/table-one.md) | `ts.summary` |
| | The same table in a journal layout | [Table 1 in a journal layout](../examples/table-one-journal.md) | `tr.journal` |
| | Balance between randomized groups | [Standardized differences](../examples/table-one-balance.md) | `.compare` |
| Comparing groups | Mean ± SD of several groups | [Means of three groups](../examples/means-groups.md) | `ts.summary` |
| | Means with letters that show which groups differ | [Means with letters](../examples/means-letters.md) | `.p_values` |
| | Frequency of the outcome by characteristic | [With and without the outcome](../examples/by-outcome.md) | `ts.summary` |
| | Measurements before and after treatment | [Before and after therapy](../examples/before-after.md) | `.compare` |
| | Correlation between measurements | [Correlation matrix](../examples/correlations.md) | `ts.correlations` |
| | Measurements at several times | [Body weight over time](../examples/growth.md) | `ts.over_time` |
| | Number of participants with an event | [Injuries by sport](../examples/injuries.md) | `ts.counts` |
| | Adverse events by treatment | [Adverse events compared with placebo](../examples/adverse-events-difference.md) | `ts.counts` |
| | Treatment effect in subgroups | [Survival by subgroup](../examples/subgroups.md) | `.subgroups` |
| Regression | Predictors of a binary outcome | [Logistic regression](../examples/factors-yes-no.md) | `ts.model` |
| | Several models side by side | [Three linear models](../examples/models-beside.md) | `ts.combine` |
| Survival | Time to an event | [Survival by sex](../examples/survival-article.md) | `ts.survival` |
| | Predictors of survival | [Predictors of death](../examples/factors-survival.md) | `ts.model` |
| Diagnosis | Accuracy of a diagnostic test | [Sensitivity and specificity](../examples/diagnosis.md) | `ts.stat.diagnostic` |
| Reviews | One row per study | [Studies in a review](../examples/review-studies.md) | `ts.from_numbers` |

Data for an article seldom have an `adsl` file or a `SAFFL` column. Use the names of your own
columns, for example `ts.summary(patients, ["age", "sex"], by="group")`.

## Figures

### Figures of a clinical trial

| Group | Content | Figure | Function |
|---|---|---|---|
| Patients and efficacy | Patients screened, randomized and analyzed | [Patient flow](../examples/figure-flow.md) | `ts.plot.flow` |
| | Survival over time | [Kaplan-Meier curves](../examples/figure-survival.md) | `table.plot` |
| | Hazard in intervals of time | [Hazard](../reference/plot/hazard.md) | `ts.plot.hazard` |
| | Treatment effect in each subgroup | [Forest plot](../examples/figure-forest.md) | `table.plot` |
| | Best change in tumor size of each patient | [Waterfall](../examples/figure-waterfall.md) | `ts.plot.waterfall` |
| | Time on treatment of each patient | [Swimmer](../examples/figure-swimmer.md) | `ts.plot.swimmer` |
| | Change over time in each patient | [Spider](../examples/figure-spider.md) | `ts.plot.spider` |
| | Percent of patients in each state over time | [States over time](../reference/plot/states.md) | `ts.plot.states` |
| | Distribution of the change from baseline | [Cumulative distribution](../examples/figure-ecdf.md) | `ts.plot.ecdf` |
| Adverse events | Percentages and difference from placebo | [Dot plot](../examples/figure-dots.md) | `ts.plot.dots` |
| | Time to discontinuation due to an adverse event | [Cumulative incidence](../examples/figure-incidence.md) | `ts.plot.cumulative_incidence` |
| | Many events in several groups | [Heat map](../examples/figure-heatmap.md) | `ts.plot.heatmap` |
| | Profile of adverse events of each group | [Radar plot](../reference/plot/radar.md) | `ts.plot.radar` |
| | Overlap of two events | [Venn diagram](../examples/figure-venn.md) | `ts.plot.venn` |
| | Events that occur together | [UpSet plot](../examples/figure-upset.md) | `ts.plot.upset` |
| | Adverse events of one patient | [Timeline](../examples/figure-timeline.md) | `ts.plot.timeline` |
| | Laboratory values and events of one patient | [Patient profile](../examples/figure-profile.md) | `ts.plot.profile` |
| Laboratory and vital signs | Baseline against the highest value | [Shift plot](../examples/figure-shift.md) | `ts.plot.shift` |
| | Potential drug-induced liver injury | [Hy's law](../examples/figure-liver.md) | `ts.plot.hys_law` |
| | Mean change at each visit | [Mean change](../examples/figure-means.md) | `ts.plot.means` |
| | A figure and a table on one page | [Figure with a table](../examples/figure-with-table.md) | `tr.one_page` |

### Figures of an article

| Content | Figure | Function |
|---|---|---|
| Participants screened, enrolled and followed up | [Participant flow](../examples/figure-flow-article.md) | `ts.plot.flow` |
| Correlation of two measurements | [Scatter plot](../examples/figure-scatter.md) | `ts.plot.scatter` |
| Correlation of several measurements | [Scatter plots of all pairs](../reference/plot/pairs.md) | `ts.plot.pairs` |
| Predictors of the outcome | [Odds ratios of a model](../examples/figure-odds.md) | `table.plot` |
| Time to an event | [Survival curves](../examples/figure-survival-article.md) | `table.plot` |
| Accuracy of a diagnostic test | [ROC curves](../examples/figure-roc.md) | `ts.plot.roc` |
| Agreement of two devices | [Bland-Altman plot](../examples/figure-agreement.md) | `ts.plot.bland_altman` |
| Results of the studies in a review | [Forest plot of a review](../examples/figure-review.md) | `ts.plot.forest` |

[All figures](../reference/plot/index.md)

## Page layout

These examples change the page layout, not the results:

| Layout | Example |
|---|---|
| Study name and page number in the header or footer | [Page header and footer](../examples/page-header.md) |
| Page by: one page per laboratory test, in one document | [One page for each](../examples/one-page-each.md) |
| Many columns | [A wide table](../examples/wide-table.md) |
| A table when nobody had an event | [No events](../examples/no-data.md) |
| Several outputs in one file | [Several tables in one file](../examples/several-outputs.md) |
| Your own footnotes and symbols | [Footnotes and symbols](../examples/footnotes.md) |
| High values highlighted | [Colored cells](../examples/coloured-cells.md) |
| Fonts, colors and borders | [Fonts, colors and borders](../examples/fonts-borders.md) |

## Sources

- Clinical trials: the [CDISC SDTM Implementation
  Guide](https://www.cdisc.org/standards/foundational/sdtmig), and [ICH
  E3](https://database.ich.org/sites/default/files/E3_Guideline.pdf) for the study report. E3 places
  the tables in sections 14.1 (demographic data), 14.2 (efficacy) and 14.3 (safety), and the table
  numbers of the examples follow this scheme.
- Articles: [CONSORT 2025](https://www.equator-network.org/reporting-guidelines/consort/) and
  [STROBE](https://www.strobe-statement.org/).
