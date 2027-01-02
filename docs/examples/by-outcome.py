"""With and without the outcome

How often the outcome occurred, by characteristic. With `denominator="row_total"`, 100% is the total of the
row: 40.5% of the mothers who smoked had a baby with a low birth weight. The p-values compare the
mothers with and without the outcome.
"""

import pandas as pd

import tabsummary as ts

births = pd.read_csv("data/births.csv")
(
    ts.table(
        births,
        id="mother",
        columns="low_weight",
        total="All mothers",
        denominator="row_total",
        levels={
            "low_weight": {"Below 2,500 g": "yes", "2,500 g or more": "no"},
            "smokes": {"Yes": "yes", "No": "no"},
        },
        labels={
            "low_weight": "birth weight",
            "smokes": "Smokes",
            "race": "Race",
            "age": "Age (years)",
        },
        count_stats="n/N (%)",
    )
    .add_count("smokes", "race")
    .add_summary("age", stats="mean (sd)")
    .add_comparison("p-value")
    .theme("journal")
    .title("Table 5", "Characteristics of mothers by birth weight")
    .save("by-outcome.pdf", "by-outcome.docx", "by-outcome.rtf", "by-outcome.xlsx")
)
