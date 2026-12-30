"""Dose-limiting toxicities

Subjects with a severe related event in the first 21 days. Only subjects who were treated for the whole
period, or who had such an event, can be evaluated. They are the denominator. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")

toxic = adae[
    (adae["AETOXGR"] >= 3) & (adae["AEREL"] == "Y") & (adae["ASTDY"] <= 21)
].copy()
treated = adsl["TRTDURM"] * 30.4 >= 21
adsl["EVALFL"] = (treated | adsl["USUBJID"].isin(toxic["USUBJID"])).map(
    {True: "Y", False: "N"}
)
evaluable = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EVALFL": "Y"})

table = evaluable.counts(
    toxic,
    {"AEDECOD": "Toxicity"},
    top_rows={"Subjects with a dose-limiting toxicity": "any"},
)

report = tr.Report(table).title(
    "Table 14.3.1.14", "Dose-limiting toxicities", "Evaluable subjects"
)
report.save(
    "dose-limiting-toxicity.pdf",
    "dose-limiting-toxicity.docx",
    "dose-limiting-toxicity.rtf",
)
