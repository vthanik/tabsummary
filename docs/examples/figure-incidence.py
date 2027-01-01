"""Figure: Time to discontinuation due to an adverse event

A patient who has discontinued for another reason can no longer discontinue because of an adverse event.
The cumulative incidence function accounts for this competing event. A Kaplan-Meier estimate would be too
high.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
other = [
    reason for reason in adsl["DCSREAS"].dropna().unique() if reason != "Adverse event"
]

figure = safety.plot.cumulative_incidence(
    time="TRTDURD",
    event={"Discontinued due to an adverse event": {"DCSREAS": "Adverse event"}},
    competing={"Discontinued for another reason": {"DCSREAS": other}},
    empty="no",  # no reason: completed the study
    time_unit="days",
).x_axis(label="Days", ticks="every 28", limits=(0, 196))
(
    tr.Report(figure)
    .title("Figure 14.3.1.2", "Time to treatment discontinuation", "Safety population")
    .save(
        "figure-incidence.pdf",
        "figure-incidence.docx",
        "figure-incidence.rtf",
        "figure-incidence.xlsx",
    )
)
