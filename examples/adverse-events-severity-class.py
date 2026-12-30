"""Adverse events by class, term and maximum severity

One page for each treatment. The columns are the maximum severity of the patient, a column for moderate or
severe, and the total. Each patient is counted once in each row, so mild, moderate and severe add up to the
total.

The first row counts the patients with any event. Below it, each class is a heading, and its first row,
`Any event`, counts the patients with at least one event of the class. `split_by` makes one set of patients
for each treatment, and the treatment stands above the table with its number of patients.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    where={"SAFFL": "Y"},
    labels={"AEDECOD": "Preferred term", "AESEV": "severity"},
)

columns = {
    "highest": "AESEV",
    "across": "levels",
    "levels": {
        "AESEV": {
            "Mild": "MILD",
            "Moderate": "MODERATE",
            "Severe": "SEVERE",
            "Moderate/Severe": ["MODERATE", "SEVERE"],
            "Total": ["MILD", "MODERATE", "SEVERE"],
        }
    },
}
treated = adae[adae["TRTEMFL"] == "Y"]  # events that started under treatment
any_event = {"Any event": "any"}

reports = []
size = adsl.loc[adsl["SAFFL"] == "Y", "TRT01A"].value_counts()
for treatment, patients in safety.split_by("TRT01A").items():
    first_row = patients.counts(treated, ["AESEV"], top_rows=any_event, **columns)
    classes = patients.counts(
        treated,
        ["AEDECOD", "AESEV"],
        within={"AEBODSYS": "System organ class"},
        top_rows=any_event,
        at_least="5%",
        **columns,
    )
    table = ts.combine([first_row, classes]).blank_lines()
    report = tr.Report(table).title(
        "Table 14.3.1.5",
        "Adverse events by class, term and maximum severity",
        "Safety population",
        f"Treatment: {treatment} (N = {size[treatment]})",
    )
    reports.append(report)

tr.save(
    reports,
    "adverse-events-severity-class.pdf",
    "adverse-events-severity-class.docx",
    "adverse-events-severity-class.rtf",
)
