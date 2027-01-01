"""Diary cards: entries made by the staff

Here the entries are counted, not the subjects: `id="row"` says that each row of the data counts for
itself. In the first block 100% is all entries, and in the second block the entries that the staff made.
The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv("data/vax_diary.csv")  # one row for each reaction and day
entries = diary.merge(adsl[["USUBJID", "TRT01A"]])
reasons = ["Forgot the entry", "Device problem", "Reaction became worse later", "Other"]
(
    ts.table(
        entries,
        id="row",
        columns="TRT01A",
        percent_of="with a record",
        levels={"TRT01A": ["Vaccine", "Placebo"], "REASON": reasons},
    )
    .add_part("Entries made by")
    .add_count("ENTRYBY", label="", sort="frequency")
    .add_part("Reason for an entry by the staff", where={"ENTRYBY": "Staff"})
    .add_count("REASON", label="")
    .column_headings(n_text="{n} entries")
    .texts(
        {
            "Percentages: 100 % is the records of this column and section.": (
                "Percentages: 100 % is all entries, or all entries by the staff."
            )
        }
    )
    .title("Table 14.3.1.30", "Diary entries made by the staff", "Vaccinated subjects")
    .save("diary-staff.pdf", "diary-staff.docx", "diary-staff.rtf", "diary-staff.xlsx")
)
