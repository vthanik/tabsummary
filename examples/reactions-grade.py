"""Vaccine reactions by highest grade, after each dose

For each reaction and dose, the highest grade that a subject reached within 7 days. `Any dose` takes the highest
grade over both doses. With `denominator="with_record"`, 100% is the subjects with a diary for this reaction and
this dose. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
# One row for each subject, dose, reaction and day
diary = pd.read_csv("data/vax_diary.csv")
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)


def reactions(names):
    return (
        vaccinated.table(
            diary,
            columns="TRT01A",
            stats_in_columns=True,
            row_groups=["REACTION", "DOSE"],
            where={"REACTION": names},
            denominator="with_record",
            per_subject={"GRADE": "highest"},
            levels={
                "REACTION": names,
                "DOSE": {
                    "Dose 1": "Dose 1",
                    "Dose 2": "Dose 2",
                    "Any dose": ["Dose 1", "Dose 2"],
                },
            },
            labels={"REACTION": "Reaction", "DOSE": "Dose"},
            layout="tabular",
        )
        .add_count(
            rows={
                "Any grade": {"GRADE": ">=1"},
                "Grade 1": {"GRADE": 1},
                "Grade 2": {"GRADE": 2},
                "Grade 3": {"GRADE": 3},
            },
            stats=["n/N (%)", "exact ci"],
        )
        .row_labels(header="Highest grade")
        .page_breaks(keep_together="DOSE")
    )


tables = [
    reactions(["Pain", "Redness", "Swelling"]).title(
        "Table 14.3.1.21",
        "Reactions at the injection site within 7 days",
        "Vaccinated subjects",
    ),
    reactions(["Fatigue", "Headache", "Fever"]).title(
        "Table 14.3.1.22", "Systemic reactions within 7 days", "Vaccinated subjects"
    ),
]
tr.Report(tables).save(
    "reactions-grade.pdf",
    "reactions-grade.docx",
    "reactions-grade.rtf",
    "reactions-grade.xlsx",
)
