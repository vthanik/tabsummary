"""Figure: Time to stopping because of an adverse event

A patient who stopped for another reason cannot stop because of an adverse event any more. This curve
allows for that. A survival curve would show too many.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
other = [
    reason for reason in adsl["DCSREAS"].dropna().unique() if reason != "Adverse event"
]

figure = safety.plot.cumulative_incidence(
    time="TRTDURD",
    event={"Stopped because of an adverse event": {"DCSREAS": "Adverse event"}},
    competing={"Stopped for another reason": {"DCSREAS": other}},
    time_unit="days",
    x_axis={"ticks": "every 28", "max": 196, "label": "Days"},
)

report = tr.figure(figure).title(
    "Figure 14.3.1.2", "Time to stopping the treatment", "Safety population"
)
report.save("figure-incidence.pdf", "figure-incidence.docx", "figure-incidence.rtf")
