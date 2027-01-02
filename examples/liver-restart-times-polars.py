import polars as pl

import tabsummary as ts

adliver = pl.read_csv("data/adliver.csv")
again = adliver.filter(pl.col("RESTART") == "Yes")
(
    ts.table(
        again,
        id="USUBJID",
        levels={"RESULT": ["Restarted without a new rise", "New rise, stopped again"]},
        labels={
            "PAUSE": "Days without treatment",
            "RETREAT": "Days on treatment after the restart",
            "TIMERISE": "Days from the restart to a new rise",
            "RESULT": "After the restart",
        },
    )
    .add_summary(
        "PAUSE", "RETREAT", "TIMERISE", stats=["n", "mean (sd)", "median", "min, max"]
    )
    .add_count("RESULT")
    .page(orientation="portrait")
    .title(
        "Table 14.3.4.23",
        "Restart of the treatment: times",
        "Subjects who started again",
    )
    .save(
        "liver-restart-times.pdf",
        "liver-restart-times.docx",
        "liver-restart-times.rtf",
        "liver-restart-times.xlsx",
    )
)
