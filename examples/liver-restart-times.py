"""Times around a restart of the treatment

All patients who started again, in one column. A patient without a new rise has no time to a rise, so each
block of statistics has its own n. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adliver = pd.read_csv("data/adliver.csv")
again = adliver[adliver["RESTART"] == "Yes"]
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
