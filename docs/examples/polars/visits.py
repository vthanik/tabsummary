import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# One row for each subject and planned visit
planned = pl.DataFrame(
    {"AVISIT": ["Week 8", "Week 16", "Week 24"], "DAY": [56, 112, 168]}
)
came = adlb.select("USUBJID", "AVISIT", CAME=pl.lit(True)).unique()
visits = (
    adsl.select("USUBJID", "TRTDURD")
    .join(planned, how="cross")
    .join(came, on=["USUBJID", "AVISIT"], how="left")
)
status = ["Attended", "Did not attend", "Treatment ended before the visit"]
visits = visits.with_columns(
    STATUS=pl.when(pl.col("CAME"))
    .then(pl.lit(status[0]))
    .when(pl.col("TRTDURD") >= pl.col("DAY"))
    .then(pl.lit(status[1]))
    .otherwise(pl.lit(status[2]))
)
(
    safety.table(
        visits,
        row_groups="AVISIT",
        total=True,
        levels={"STATUS": status},
        labels={"AVISIT": "Visit", "STATUS": "Status"},
    )
    .add_count("STATUS")
    .title("Table 14.1.2.5", "Attendance at each visit", "Safety population")
    .save("visits.pdf", "visits.docx", "visits.rtf", "visits.xlsx")
)
