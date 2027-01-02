import pandas as pd

import tabsummary as ts

# The data: one row for each patient in adsl, one row for each event in adae
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

# What stands where
table = safety.table(
    adae,
    where={"TRTEMFL": "Y"},  # events that started under treatment
    pages="TRT01A",  # one page for each treatment
    columns="AESEV",  # one column for each severity
    per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]},  # the last one counts
    levels={
        "AESEV": {
            "Mild": "MILD",
            "Moderate": "MODERATE",
            "Severe": "SEVERE",
            "Moderate/Severe": ["MODERATE", "SEVERE"],
            "Total": ["MILD", "MODERATE", "SEVERE"],
        }
    },
    labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
)

# The rows: first the patients with any event, then the terms in their class,
# only those that at least 5% of the patients had
table = table.add_count(rows="Any event")
table = table.add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort=ts.FREQUENCY)

table = table.title(
    "Table 14.3.1.5",
    "Adverse events by class, term and maximum severity",
    "Safety population",
)
table.save(
    "adverse-events-severity-class.pdf",
    "adverse-events-severity-class.docx",
    "adverse-events-severity-class.rtf",
    "adverse-events-severity-class.xlsx",
)
