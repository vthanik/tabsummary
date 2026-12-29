"""Figure: Potential liver injury (Hy's law)

Each point is one patient: the highest ALT on the horizontal axis and the highest bilirubin on the
vertical axis, as multiples of the upper limit of normal. Patients in the upper right area need a clinical
review.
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
