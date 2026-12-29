"""Those with and without the outcome

How often did it happen in each line? With `percent_of="row"` 100% is everybody in the line, so
40.5% of the mothers who smoked had a small baby.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

births = pd.read_csv("data/births.csv")

table = (
    ts.summary(
        births,
        {"smokes": "Smokes", "race": "Race", "age": "Age (years)"},
        by="low_weight",
        levels={
            "low_weight": {"Below 2,500 g": "yes", "2,500 g or more": "no"},
            "smokes": {"Yes": "yes", "No": "no"},
        },
        percent_of="row",
        total="All mothers",
    )
    .stats("mean (sd)")
    .p_values()
)

report = tr.Report(table).title("Table 5", "Mothers of babies with a low birth weight")
report.save("by-outcome.pdf", "by-outcome.docx", "by-outcome.rtf")
