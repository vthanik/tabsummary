"""Table 1 in a journal layout

`.theme("journal")` applies a common journal layout to any table: portrait page, Times New Roman, three
horizontal lines and no vertical lines. Steps after it adapt the layout to a specific journal. 100% is all
mothers of the column.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
(
    ts.table(
        births,
        id="mother",
        columns="smokes",
        total="All mothers",
        levels={
            "smokes": {"Smoked": "yes", "Did not smoke": "no"},
            "race": ["White", "Black", "Other"],
            "low_weight": {"Yes": "yes", "No": "no"},
        },
        labels={
            "age": "Age (years)",
            "mother_weight": "Weight before pregnancy (lb)",
            "race": "Race",
            "low_weight": "Birth weight below 2,500 g",
        },
    )
    .add_summary("age", stats="mean (sd)")
    .add_summary("mother_weight", stats="median [q1, q3]")
    .add_count("race", "low_weight")
    .add_comparison("p-value")
    .precision(mean=".1f", sd=".1f", median=".0f", q1=".0f", q3=".0f")
    .theme("journal")
    .title("Table 1", "Baseline characteristics by smoking during pregnancy")
    .save(
        "table-one-journal.pdf",
        "table-one-journal.docx",
        "table-one-journal.rtf",
        "table-one-journal.xlsx",
    )
)
