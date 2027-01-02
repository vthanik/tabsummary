"""Table 1 by group, with missing values and tests

The patients of the [table of an article](table-one-article.md), by death in hospital. `.add_all()` counts the variables
of `categorical` and summarizes those of `continuous`. Age has the median, so it stands in a step of its own.

The numbers are those on the page of the Python package tableone, https://pypi.org/project/tableone/, except one. The
first quartile of the age of the survivors is 52 there and 52.5 here, which is the definition of SAS.
"""

import pandas as pd

import tabsummary as ts

patients = pd.read_csv("data/intensive_care.csv")
(
    ts.table(
        patients,
        one_row_per_subject=True,
        columns="death",
        total="All patients",
        levels={"death": {"Survived": 0, "Died": 1}},
        labels={
            "Age": "Age (years)",
            "SysABP": "SysABP (mmHg)",
            "Height": "Height (cm)",
            "Weight": "Weight (kg)",
            "ICU": "ICU type",
        },
    )
    .add_summary("Age", stats="median [q1, q3]")
    .add_all(
        categorical=["ICU"],
        continuous=["SysABP", "Height", "Weight"],
        stats="mean (sd)",
    )
    .add_missing()
    .add_comparison("standardized difference", "p-value", reference="Survived")
    .precision(mean=".2f", sd=".2f", percent=".2f")
    .theme("journal")
    .page(orientation="landscape")
    .title("Table 1", "Patients in intensive care, by death in hospital")
    .save(
        "table-one-by-group.pdf",
        "table-one-by-group.docx",
        "table-one-by-group.rtf",
        "table-one-by-group.xlsx",
    )
)
