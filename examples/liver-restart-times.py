"""Times around a restart of the treatment

All patients who started again, in one column. A patient without a new rise has no time to a rise, so each
row of statistics has its own n. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
again = adliver[adliver["RESTART"] == "Yes"]

table = (
    ts.summary(
        again,
        {
            "PAUSE": "Days without treatment",
            "RETREAT": "Days on treatment after the restart",
            "TIMERISE": "Days from the restart to a new rise",
            "RESULT": "After the restart",
        },
        id="USUBJID",
        levels={"RESULT": ["Restarted without a new rise", "New rise, stopped again"]},
        known=True,
        missing=False,
    )
    .stats(["n", "mean (sd)", "median", "min, max"])
    .blank_lines()
)

report = (
    tr.Report(table)
    .title(
        "Table 14.3.4.23",
        "Restart of the treatment: times",
        "Subjects who started again",
    )
    .page(orientation="portrait")
)
report.save(
    "liver-restart-times.pdf", "liver-restart-times.docx", "liver-restart-times.rtf"
)
