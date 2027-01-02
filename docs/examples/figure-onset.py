"""Figure: Time to the first event of interest

The percentage of patients who have had pruritus by each day. The time ends at the first event, or at the end
of treatment for patients without one. The vertical bars are 95% confidence intervals. This Kaplan-Meier
estimate assumes that patients who stopped early would have had the event as often as the others.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
pruritus = adae[(adae["TRTEMFL"] == "Y") & (adae["AEDECOD"] == "Pruritus")]
first = pruritus.groupby("USUBJID")["ASTDY"].min()
adsl["ONSET"] = adsl["USUBJID"].map(first)
adsl["EVENT"] = adsl["ONSET"].notna().map({True: "Y", False: "N"})
adsl["DAYS"] = adsl["ONSET"].fillna(adsl["TRTDURD"])
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

figure = (
    safety.plot.survival(
        time="DAYS", event={"EVENT": "Y"}, curve="events", time_unit="days"
    )
    .error_bars()
    .axis_table("at risk", "events")
    .x_axis(label="Days since the first dose", ticks="every 28", limits=(0, 224))
    .y_axis(label="With pruritus (%)", limits=(0, 80))
)

tr.Report(figure).title(
    "Figure 14.3.1.9", "Time to the first pruritus", "Safety population"
).save("figure-onset.pdf", "figure-onset.docx", "figure-onset.rtf", "figure-onset.xlsx")
