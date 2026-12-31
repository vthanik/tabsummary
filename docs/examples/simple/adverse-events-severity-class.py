"""The first of the three treatments, placebo, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

# Only the patients of one treatment, and their events under treatment
placebo = adsl[(adsl["TRT01A"] == "Placebo") & (adsl["SAFFL"] == "Y")]
treated = adae[(adae["TRTEMFL"] == "Y") & adae["USUBJID"].isin(placebo["USUBJID"])]
patients = ts.subject_data(placebo, id="USUBJID", labels={"AESEV": "severity"})

severity = {
    "AESEV": {
        "Mild": "MILD",
        "Moderate": "MODERATE",
        "Severe": "SEVERE",
        "Moderate/Severe": ["MODERATE", "SEVERE"],
        "Total": ["MILD", "MODERATE", "SEVERE"],
    }
}

# The first row: patients with any event
first_row = patients.counts(
    treated,
    ["AESEV"],
    top_rows={"Any event": "any"},
    highest="AESEV",
    across="levels",  # one column for each severity
    levels=severity,
)

# The classes: a heading, the row "Any event", and the terms
classes = patients.counts(
    treated,
    {"AEDECOD": "Preferred term", "AESEV": "severity"},
    within={"AEBODSYS": "System organ class"},
    top_rows={"Any event": "any"},
    highest="AESEV",
    across="levels",
    levels=severity,
    at_least="5%",  # only terms that at least 5% of the patients had
)

table = ts.combine([first_row, classes]).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.5",
    "Adverse events by class, term and maximum severity",
    "Safety population",
    f"Treatment: Placebo (N = {patients.n})",
)
report.save("adverse-events-placebo.pdf")
