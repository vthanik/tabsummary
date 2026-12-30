"""Diary cards: entries made by the staff

Here one entry is the unit, not one subject: `unit` counts the rows of the data. `.show_n(False)` hides the
numbers of the headings, because the first row of each block shows them. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
entries = diary.merge(adsl[["USUBJID", "TRT01A"]]).drop(columns="USUBJID")

arms = {"TRT01A": ["Vaccine", "Placebo"]}
table = (
    ts.combine(
        {
            "Entries made by": ts.counts(
                entries,
                {"ENTRYBY": "Entry"},
                by="TRT01A",
                levels=arms,
                unit="entries",
                top_rows={"All entries": "n"},
            ),
            "Reason for an entry by the staff (% of these entries)": ts.counts(
                entries,
                {"REASON": "Reason"},
                by="TRT01A",
                levels={
                    **arms,
                    "REASON": [
                        "Forgot the entry",
                        "Device problem",
                        "Reaction became worse later",
                        "Other",
                    ],
                },
                where={"ENTRYBY": "Staff"},
                percent_of="any event",
                unit="entries",
                top_rows={"All entries by the staff": "n"},
            ),
        }
    )
    .show_n(False)
    .texts(
        {  # The first row and the heading of each block say it.
            "n = number of entries.": "",
            "Percentages are based on all entries in the group.": "",
        }
    )
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.30", "Diary entries made by the staff", "Vaccinated subjects"
)
report.save("diary-staff.pdf", "diary-staff.docx", "diary-staff.rtf")
