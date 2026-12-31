"""Intercurrent events

Events after the start of treatment that change what the endpoint means: the subjects with each event, the
order of the events, and the time in each state. `sum_of` adds up a column, here the patient-years. The data
are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adice = pd.read_csv(
    "data/adice.csv"
)  # one row for each subject and state, with its days
randomized = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"RANDFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)

kinds = ["Treatment stopped", "Rescue medication", "Death"]
states = ["No intercurrent event", *kinds]
events = adice[adice["SEQN"] > 0]
order = events.pivot(index="USUBJID", columns="SEQN", values="STATE").reset_index()
order.columns = ["USUBJID", "FIRST", "SECOND"]
adice["YEARS"] = (adice["AENDY"] - adice["ASTDY"] + 1) / 365.25

table = ts.combine(
    {
        "Subjects with an intercurrent event": randomized.counts(
            events,
            {"STATE": "Event"},
            levels={"STATE": kinds},
            top_rows={"Any event": "any"},
        ),
        "First event, and the event after it": randomized.counts(
            order,
            {"FIRST": "First", "SECOND": "Second"},
            levels={"FIRST": kinds},
            missing=False,
        ),
        "Patient-years in each state (% of all)": randomized.summary(
            adice,
            flags={"All states": {}} | {state: {"STATE": state} for state in states},
            sum_of="YEARS",
        )
        .stats(categories="sum (percent of sum)")
        .precision(sum=".1f"),
    }
)
# "Missing" here means that no second event came. The rows are named without "sum".
table = table.texts(
    {f"{row}, sum (% of sum)": row for row in ["All states", *states]}
    | {"Sum = total of YEARS.": "", "Second: missing in 120 subjects.": ""}
).blank_lines()

report = tr.Report(table).title(
    "Table 14.2.7.1", "Intercurrent events up to week 24", "All randomized patients"
)
report.save(
    "intercurrent-events.pdf", "intercurrent-events.docx", "intercurrent-events.rtf"
)
