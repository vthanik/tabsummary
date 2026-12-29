"""Figure: Possible liver injury (Hy's law)

One point for each patient: the highest liver value across, the highest bilirubin up. Both are
multiples of the upper limit of normal. A patient in the upper right part needs a closer look.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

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
    test="PARAMCD",
    liver="ALT",
    bilirubin="BILI",
    upper="ANRHI",
    time="ADY",
    where={"PARAMCD": ["ALT", "BILI"], "AVISITN": ">1"},
)

report = tr.figure(figure).title(
    "Figure 14.3.4.2", "Highest ALT and bilirubin", "Safety population"
)
report.save("figure-liver.pdf", "figure-liver.docx", "figure-liver.rtf")
