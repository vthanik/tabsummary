"""Dose-limiting toxicities

Subjects with a severe event in the first 21 days that is related to the drug. 100% is the subjects who can
be evaluated: they were treated for the whole period, or had such an event. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
# related, grade 3 or higher, in the first 21 days
toxic = adae[(adae["AETOXGR"] >= 3) & (adae["AEREL"] == "Y") & (adae["ASTDY"] <= 21)]
treated = adsl["TRTDURM"] * 30.4 >= 21
adsl["EVALUABLE"] = treated | adsl["USUBJID"].isin(toxic["USUBJID"])
evaluable = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EVALUABLE": True})
(
    evaluable.table(toxic, labels={"AEDECOD": "Toxicity"})
    .add_count(label="Subjects with a dose-limiting toxicity")
    .add_count("AEDECOD", sort="frequency")
    .title("Table 14.3.1.14", "Dose-limiting toxicities", "Evaluable subjects")
    .save(
        "dose-limiting-toxicity.pdf",
        "dose-limiting-toxicity.docx",
        "dose-limiting-toxicity.rtf",
        "dose-limiting-toxicity.xlsx",
    )
)
