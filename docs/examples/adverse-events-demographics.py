"""Adverse events by sex, age, race and ethnicity

One row for each group of subjects: how many had an adverse event, and how many are in the group. `subgroups`
repeats the row for each value of the four variables, and 100% is the subjects of the group. For one event, add
it to `where`, such as `"AEDECOD": "Pruritus"`. For serious events, add `"AESER": "Y"`.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        subgroups=["SEX", "AGEGR1", "RACE", "ETHNIC"],
        levels={
            "SEX": {"Male": "M", "Female": "F"},
            "AGEGR1": {"18 to 64": "18-64", "65 or older": ">64"},
        },
        labels={
            "SEX": "Sex",
            "AGEGR1": "Age (years)",
            "RACE": "Race",
            "ETHNIC": "Ethnicity",
        },
    )
    .add_count(rows="Any adverse event", stats="n/N (%)")
    .column_labels(row_labels="Characteristic")
    .title(
        "Table 14.3.1.45",
        "Patients with an adverse event, by demographic subgroup",
        "Safety population",
    )
    .save(
        "adverse-events-demographics.pdf",
        "adverse-events-demographics.docx",
        "adverse-events-demographics.rtf",
        "adverse-events-demographics.xlsx",
    )
)
