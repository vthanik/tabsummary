"""Figure: Patient profile

Laboratory values and adverse events of one patient on the same time axis. The shaded area is the normal
range.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.profile(
    subject="01-714-1195",
    panels={
        "ALT (U/L)": {
            "data": adlb,
            "where": {"PARAMCD": "ALT"},
            "value": "AVAL",
            "day": "ADY",
            "high": "ANRHI",
        },
        "Bilirubin (umol/L)": {
            "data": adlb,
            "where": {"PARAMCD": "BILI"},
            "value": "AVAL",
            "day": "ADY",
            "high": "ANRHI",
        },
        "Adverse events": {
            "data": adae.drop_duplicates(["USUBJID", "AEDECOD", "ASTDY"]),
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
        },
    },
)

report = tr.figure(figure).title("Figure 14.3.1.7", "Patient profile")
report.save("figure-profile.pdf", "figure-profile.docx", "figure-profile.rtf")
