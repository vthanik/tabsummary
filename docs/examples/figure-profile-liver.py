"""Figure: Liver tests, treatment and adverse events of one patient

All liver tests stand in one panel, as multiples of the upper limit of normal (ULN). Below them is the time on
treatment, and then the adverse events. The layout follows Figure 5 of the PHUSE paper WP-091 on liver safety.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv").assign(FIRST=1)
adae = pd.read_csv("data/adae.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
tests = {"ALT": "ALT", "AST": "AST", "ALKPH": "ALP", "BILI": "Bilirubin"}
adlbhy["TEST"] = adlbhy["PARAMCD"].map(tests)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.profile(
    subject="01-708-1286",
    panels={
        "Liver tests (x ULN)": {
            "data": adlbhy,
            "value": "R2ANRHI",
            "day": "ADY",
            "color": "TEST",
            "high": 1,
        },
        "Treatment": {
            "data": adsl,
            "start": "FIRST",
            "end": "TRTDURD",
            "text": "TRT01A",
        },
        "Adverse events": {
            "data": adae,
            "start": "ASTDY",
            "end": "AENDY",
            "text": "AEDECOD",
        },
    },
    labels={"TEST": "Test"},
)
tr.Report(figure).title(
    "Figure 14.3.4.15", "Liver tests and adverse events of one patient"
).save(
    "figure-profile-liver.pdf",
    "figure-profile-liver.docx",
    "figure-profile-liver.rtf",
    "figure-profile-liver.xlsx",
)
