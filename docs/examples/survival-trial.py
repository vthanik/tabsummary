"""Overall survival

Median survival with its confidence interval, survival at 12 and 24 months, and the hazard ratio. The
comparison is stratified by disease stage, so patients are compared within the same stage.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

table = (
    efficacy.survival(
        adtte,
        time={"AVAL": "Survival (months)"},
        event={"CNSR": 0},
        where={"PARAMCD": "OS"},
        at=[12, 24],
    )
    .compare("Chemotherapy", strata=["STAGE"])  # New drug against Chemotherapy
    .p_values()
)

report = tr.Report(table).title("Table 14.2.2", "Overall survival", "Full analysis set")
report.save("survival-trial.pdf", "survival-trial.docx", "survival-trial.rtf")
