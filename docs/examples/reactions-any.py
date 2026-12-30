"""Any reaction after vaccination, one page for each dose

Any reaction, any reaction at the injection site and any systemic reaction, each by the highest grade. The
population of a page is the subjects with a diary for this dose. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day

site = diary["REACTION"].isin(["Pain", "Redness", "Swelling"])
diary["KIND"] = site.map(
    {True: "Reaction at the injection site", False: "Systemic reaction"}
)
rows = pd.concat([diary.assign(KIND="Any reaction"), diary])
rows = rows[rows["GRADE"] > 0]

reports = []
for number, dose in enumerate(["Dose 1", "Dose 2"], 24):
    with_diary = diary.loc[diary["DOSE"] == dose, "USUBJID"].unique()
    subjects = ts.subject_data(
        adsl[adsl["USUBJID"].isin(with_diary)],
        id="USUBJID",
        by="TRT01A",
        levels={"TRT01A": ["Vaccine", "Placebo"]},
    )
    table = (
        subjects.counts(
            rows[(rows["DOSE"] == dose) & rows["USUBJID"].isin(with_diary)],
            {"KIND": "Reaction", "GRADE": "Highest grade"},
            highest="GRADE",
            levels={
                "KIND": [
                    "Any reaction",
                    "Reaction at the injection site",
                    "Systemic reaction",
                ],
                "GRADE": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3},
            },
            across="stats",
        )
        .stats(categories=["n (%)", "percent ci"], percent_ci="exact")
        .blank_lines()
    )
    reports.append(
        tr.Report(table).title(
            f"Table 14.3.1.{number}",
            f"Any reaction within 7 days after {dose.lower()}",
            "Vaccinated subjects with a diary",
        )
    )
tr.save(reports, "reactions-any.pdf", "reactions-any.docx", "reactions-any.rtf")
