"""Protocol deviations

A protocol deviation is any departure from the study protocol. Below "Any deviation" stand the patients
and the number of their deviations. A patient counts once in each row and can be in several rows. 100%
is N. The deviations are simulated, because the public study has none.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
addv = pd.read_csv("data/addv.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(addv, labels={"DVCAT": "Category", "DVTERM": "Deviation"})
    .add_count(
        label="Any deviation",
        stats={"Patients, n (%)": "n (%)", "Number of deviations": "events"},
    )
    .add_count("DVTERM", inside="DVCAT", label="", sort="frequency")
    .title("Table 14.1.3", "Protocol deviations", "Safety population")
    .save("deviations.pdf", "deviations.docx", "deviations.rtf", "deviations.xlsx")
)
