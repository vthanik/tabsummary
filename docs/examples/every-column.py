"""A first look at new data

A quick check before the analysis, for missing values and implausible extremes. `add_summary` takes all
numeric variables in one call.
"""

import pandas as pd

import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
(
    ts.table(
        lung,
        id="patient",
        columns="sex",
        total="Everybody",
        labels={
            "age": "Age (years)",
            "days": "Follow-up (days)",
            "died": "Died",
            "ecog": "ECOG performance status",
            "meal_calories": "Calories at meals",
            "weight_loss": "Weight loss (pounds)",
        },
    )
    .add_summary(
        "age",
        "ecog",
        "weight_loss",
        "meal_calories",
        "days",
        "died",
        stats=["n (missing)", "median (min, max)"],
    )
    .theme("journal")
    .title("Table 3", "Description of all variables")
    .save(
        "every-column.pdf", "every-column.docx", "every-column.rtf", "every-column.xlsx"
    )
)
