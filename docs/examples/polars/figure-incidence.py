import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
other = [
    reason
    for reason in adsl["DCSREAS"].drop_nulls().unique()
    if reason != "Adverse event"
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
