"""Diary cards: entries made by the staff

Here the entries are counted, not the subjects: `id=ts.ROW` says that each row of the data counts for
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
        id=ts.ROW,
        columns="TRT01A",
        percent_of=ts.WITH_RECORD,
        levels={"TRT01A": ["Vaccine", "Placebo"], "REASON": reasons},
        labels={"ENTRYBY": "Entries made by"},
        count_stats="n/N (%)",
    )
    .add_count("ENTRYBY", sort=ts.FREQUENCY)
    .add_count(
        "REASON", label="Reason for an entry by the staff", where={"ENTRYBY": "Staff"}
    )
    .column_labels(n_text="{n} entries")
    .title("Table 14.3.1.30", "Diary entries made by the staff", "Vaccinated subjects")
    .save("diary-staff.pdf", "diary-staff.docx", "diary-staff.rtf", "diary-staff.xlsx")
)
