"""Fever after vaccination, by temperature

The highest temperature of each subject within 7 days after each dose. The first row counts all subjects with
fever, and the other rows divide them by temperature. The rows in `rows` may overlap, because each row is a
question of its own. 100% is the subjects with a diary for this dose. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
# One row for each subject, dose, reaction and day
diary = pd.read_csv("data/vax_diary.csv")
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
(
    vaccinated.table(
        diary,
        columns="TRT01A",
        stats_in_columns=True,
        row_groups="DOSE",
        where={"REACTION": "Fever"},
        denominator="with_record",
        per_subject={"TEMP": "highest"},
        levels={
            "DOSE": {
                "Dose 1": "Dose 1",
                "Dose 2": "Dose 2",
                "Any dose": ["Dose 1", "Dose 2"],
            }
        },
        labels={"DOSE": "Dose"},
        layout="tabular",
    )
    .add_count(
        rows={
            "38.0 °C or higher": {"TEMP": ">=38"},
            "38.0 to 38.4 °C": {"TEMP": ">=38, <38.5"},
            "38.5 to 38.9 °C": {"TEMP": ">=38.5, <39"},
            "39.0 to 40.0 °C": {"TEMP": ">=39, <=40"},
            "Higher than 40.0 °C": {"TEMP": ">40"},
        },
        stats=["n/N (%)", "exact ci"],
    )
    .row_labels(header="Highest temperature")
    .title(
        "Table 14.3.1.23",
        "Fever within 7 days after vaccination",
        "Vaccinated subjects",
    )
    .save(
        "reactions-fever.pdf",
        "reactions-fever.docx",
        "reactions-fever.rtf",
        "reactions-fever.xlsx",
    )
)
