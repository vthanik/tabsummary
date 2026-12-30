"""The first of the four tables, the dose delays, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adex = pd.read_csv("data/cancer_adex.csv")  # one row for each subject and cycle
delays = adex[adex["CHANGE"] == "Delayed"]

# For each subject: how many delays, and the longest one
each = delays.groupby("USUBJID", as_index=False).agg(
    TIMES=("CYCLE", "size"), LONGEST=("DELAY", "max")
)
people = adsl.merge(each, how="left")
people["TIMES"] = people["TIMES"].fillna(0)  # no delay
safety = ts.subject_data(people, id="USUBJID", by="TRT01P", total=True)

first = safety.counts(delays, flags={"": {}}).stats(
    categories=["Subjects with a dose delay: n (%)", "Number of dose delays: events"]
)
times = safety.counts(
    people, {"TIMES": "Times"}, levels={"TIMES": {"0": 0, "1": 1, "2 or more": ">=2"}}
)
longest = safety.summary({"LONGEST": ""}, missing=False).stats(
    ["n", "median", "min, max"]
)
reasons = safety.counts(
    delays,
    {"REASON": "Reason"},
    levels={
        "REASON": ["Adverse event", "Not compliant", "Scheduling conflict", "Other"]
    },
    percent_of="any event",
)

table = ts.combine(
    {
        "": first,
        "Dose delays for each subject": times,
        "Longest delay (days)": longest,
        "Reason (% of subjects with a dose delay)": reasons,
    }
)
# The heading of the last block already says what 100% is, so the note is removed.
note = "Percentages are based on subjects with at least one record in the data."
table = table.texts({note: ""}).blank_lines()

report = tr.Report(table).title("Table 14.1.8.3", "Dose delays", "Safety population")
report.save("dose-delays.pdf")
