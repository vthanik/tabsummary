import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
diary = pl.read_csv("data/vax_diary.csv")  # one row for each reaction and day
entries = diary.join(adsl.select("USUBJID", "TRT01A"), on="USUBJID")
reasons = ["Forgot the entry", "Device problem", "Reaction became worse later", "Other"]
(
    ts.table(
        entries,
        count_rows=True,
        columns="TRT01A",
        denominator="with_record",
        levels={"TRT01A": ["Vaccine", "Placebo"], "REASON": reasons},
        labels={"ENTRYBY": "Entries made by"},
        count_stats="n/N (%)",
    )
    .add_count("ENTRYBY", sort="frequency")
    .add_count(
        "REASON", label="Reason for an entry by the staff", where={"ENTRYBY": "Staff"}
    )
    .column_headers(n_text="{n} entries")
    .title("Table 14.3.1.30", "Diary entries made by the staff", "Vaccinated subjects")
    .save("diary-staff.pdf", "diary-staff.docx", "diary-staff.rtf", "diary-staff.xlsx")
)
