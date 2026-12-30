"""Vaccine reactions by highest grade, after each dose

For each reaction and dose, the subjects who returned a diary and the highest grade they reached within 7
days. `Any dose` takes the highest grade over both doses. `percent_of` with two columns makes the subjects
with a diary for this reaction and this dose 100%. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)

rows = pd.concat([diary, diary.assign(DOSE="Any dose")])
highest = rows.groupby(["USUBJID", "REACTION", "DOSE"], as_index=False)["GRADE"].max()


def reactions(names):
    return (
        vaccinated.counts(
            highest,
            flags={
                "Any grade": {"GRADE": ">=1"},
                "Grade 1": {"GRADE": 1},
                "Grade 2": {"GRADE": 2},
                "Grade 3": {"GRADE": 3},
            },
            where={"REACTION": names},
            within=["REACTION", "DOSE"],
            percent_of=["REACTION", "DOSE"],
            top_rows={"Subjects with a diary": "n"},
            levels={"REACTION": names, "DOSE": ["Dose 1", "Dose 2", "Any dose"]},
            across="stats",
        )
        .stats(categories=["n (%)", "percent ci"], percent_ci="exact")
        .headings("column", names=["Reaction", "Dose", "Highest grade"])
        .blank_lines(after="DOSE")
    )


reports = [
    tr.Report(reactions(["Pain", "Redness", "Swelling"])).title(
        "Table 14.3.1.21",
        "Reactions at the injection site within 7 days",
        "Vaccinated subjects",
    ),
    tr.Report(reactions(["Fatigue", "Headache", "Fever"])).title(
        "Table 14.3.1.22", "Systemic reactions within 7 days", "Vaccinated subjects"
    ),
]
tr.save(reports, "reactions-grade.pdf", "reactions-grade.docx", "reactions-grade.rtf")
