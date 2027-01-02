import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
shown = adae.filter(pl.col("TRTEMFL") == "Y", pl.col("AESER") == "N")
# Terms that at least 15 patients had, over all treatments
frequent = shown.filter(pl.col("USUBJID").n_unique().over("AEDECOD") >= 15)
statistics = {"Number of subjects, n (%)": "n (%)", "Number of events": "events"}
(
    safety.table(frequent, count_stats=statistics)
    .add_count(rows="Any of these events")
    .add_count("AEDECOD", sections="AEBODSYS", label=False)
    .column_labels(row_labels="System organ class, preferred term")
    .row_labels(width="45%")
    .title(
        "Table 14.3.1.3",
        "Non-serious adverse events in at least 15 patients",
        "Safety population",
    )
    .save(
        "adverse-events-rows.pdf",
        "adverse-events-rows.docx",
        "adverse-events-rows.rtf",
        "adverse-events-rows.xlsx",
    )
)
