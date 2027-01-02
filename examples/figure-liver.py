"""Figure: Potential liver injury (Hy's law)

Each point is one patient: the highest ALT on the horizontal axis and the highest bilirubin on the
vertical axis, as multiples of the upper limit of normal. Patients in the upper right area need a clinical
review. `"AVISITN": ">1"` leaves out the values from before the treatment.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

figure = safety.plot.hys_law(
    adlb,
    "AVAL",
    parameter="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    uln="ANRHI",
    time="ADY",
    where={"AVISITN": ">1"},
)

tr.Report(figure).title(
    "Figure 14.3.4.2", "Highest ALT and bilirubin", "Safety population"
).save("figure-liver.pdf", "figure-liver.docx", "figure-liver.rtf", "figure-liver.xlsx")
