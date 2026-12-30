"""Exposure-adjusted incidence by highest grade

For each grade three columns: the subjects, the total time on treatment in years, and the rate for 100
years. Only events during treatment count. The time is the same in each block, because every subject of the
group was at risk. `beside=True` puts the tables next to each other. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
adsl["DAYS"] = adsl["TRTDURM"] * 30.4375

# Only events during treatment count, because the years are years on treatment.
adae = adae.merge(adsl[["USUBJID", "DAYS"]])
adae = adae[adae["ASTDY"] <= adae["DAYS"]].drop(columns="DAYS")
# For each subject and term, the event with the highest grade. The rate counts it once.
worst = adae.sort_values("AETOXGR").drop_duplicates(["USUBJID", "AEDECOD"], keep="last")
overall = adae.sort_values("AETOXGR").drop_duplicates("USUBJID", keep="last")
rows = pd.concat([overall.assign(AEDECOD="Any adverse event"), worst])
terms = ["Any adverse event", *sorted(adae["AEDECOD"].unique())]

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"TRT01P": "New drug"},
    labels={"DAYS": "time on treatment"},
    levels={"AEDECOD": terms},
)
grades = {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3, "Grade 4-5": ">=4"}
table = (
    ts.combine(
        {
            grade: safety.counts(
                rows,
                {"AEDECOD": "Preferred term"},
                where={"AETOXGR": value},
                time_at_risk="DAYS",
                time_unit="days",
                per=100,
                across="stats",
            )
            for grade, value in grades.items()
        },
        beside=True,
    )
    .stats(["n (%)", "Years: {years:.0f}", "Rate: {event rate:.1f}"])
    .texts(
        {
            "Event rate = all events, including repeated events, per 100 subject-years at risk.": (
                "Rate: subjects with the event per 100 years on treatment."
            )
        }
    )
)

report = tr.Report(table).title(
    "Table 14.3.1.15",
    "Adverse events per 100 years on treatment, by highest grade",
    "Safety population",
    "Treatment: New drug (N = 80)",
)
report.save(
    "adverse-events-exposure-grade.pdf",
    "adverse-events-exposure-grade.docx",
    "adverse-events-exposure-grade.rtf",
)
