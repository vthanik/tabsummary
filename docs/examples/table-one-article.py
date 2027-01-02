"""Table 1 of a published article

Table 1 of Pollard TJ and others (2018), JAMIA Open 1(1): 26-31, https://doi.org/10.1093/jamiaopen/ooy012. It
describes 1,000 stays in an intensive care unit, with a column for the levels of a variable and one for the number of
missing values. All numbers are those of the article, which writes IQR for the two quartiles Q1 and Q3
and pounds for the weight. The data have kilograms.

`.level_labels(own_column=True)` puts the levels into their own column, and `.add_missing()` counts the missing values.
"""

import pandas as pd

import tabsummary as ts

patients = pd.read_csv("data/intensive_care.csv")
(
    ts.table(
        patients,
        id=ts.ROW,
        labels={
            "Age": "Age (years)",
            "SysABP": "SysABP (mmHg)",
            "Height": "Height (cm)",
            "Weight": "Weight (kg)",
            "ICU": "ICU type",
            "death": "In-hospital mortality",
        },
    )
    .add_count(rows="n", stats="n")
    .add_summary("Age", stats="{median:.0f} ({q1:.0f}-{q3:.0f})")
    .add_summary("SysABP", "Height", "Weight", stats="mean (sd)")
    .add_count("ICU", "death")
    .add_missing("Is null")
    .precision(mean=".2f", sd=".2f")
    .column_labels(row_labels="Variables")
    .level_labels(own_column=True)
    .column_labels({"level": "Level", "All subjects": "Overall"}, n=False)
    .theme("journal")
    .title("Table 1", "Patients in intensive care")
    .add_footnote(
        {"ICU": "intensive care unit", "SysABP": "systolic arterial blood pressure"}
    )
    .save(
        "table-one-article.pdf",
        "table-one-article.docx",
        "table-one-article.rtf",
        "table-one-article.xlsx",
    )
)
