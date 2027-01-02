"""Figure: Patients on treatment with and without a laboratory result

The height of a bar is the percentage of patients who were still on treatment at the visit. The light part had
an ALT result, and the dark part had none. Many missing results at a visit make its mean less reliable. Here
a patient is on treatment until the last dose. Use the end of the study if your plan asks for it.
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
# One row for each patient and planned visit, as long as the patient is on treatment
planned = pd.DataFrame(
    {"AVISIT": ["Week 8", "Week 16", "Week 24"], "DAY": [56, 112, 168]}
)
visits = adsl[["USUBJID", "TRTDURD"]].merge(planned, how="cross")
visits = visits[visits["TRTDURD"] >= visits["DAY"]]
tested = adlb.loc[
    (adlb["PARAMCD"] == "ALT") & adlb["AVAL"].notna(), ["USUBJID", "AVISIT"]
]
visits = visits.merge(tested, how="left", indicator="FOUND")
visits["RESULT"] = (visits["FOUND"] == "both").map({True: "Yes", False: "No"})

figure = safety.plot.bars(
    visits,
    "AVISIT",
    stack="RESULT",
    panels="TRT01A",
    levels={"AVISIT": list(planned["AVISIT"]), "RESULT": ["Yes", "No"]},
    labels={"AVISIT": "Visit", "RESULT": "ALT result"},
).y_axis(label="Patients on treatment (%)", limits=(0, 100))

(
    tr.Report(figure)
    .title("Figure 14.3.4.3", "ALT results at each visit", "Safety population")
    .save(
        "figure-lab-available.pdf",
        "figure-lab-available.docx",
        "figure-lab-available.rtf",
        "figure-lab-available.xlsx",
    )
)
