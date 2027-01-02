"""Vaccine reactions by highest grade, after each dose

For each reaction and dose, the highest grade that a subject reached within 7 days. `Any dose` takes the highest
grade over both doses. With `percent_of=ts.WITH_RECORD`, 100% is the subjects with a diary for this reaction and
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
            columns=["TRT01A", ts.STATS],
            sections=["REACTION", "DOSE"],
            where={"REACTION": names},
            percent_of=ts.WITH_RECORD,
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
        .section_labels(own_column=True)
        .column_labels(row_labels="Highest grade")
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
