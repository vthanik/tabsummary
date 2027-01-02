import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
# One row for each subject, dose, reaction and day
diary = pl.read_csv("data/vax_diary.csv")
kinds = {
    "Any reaction": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"],
    "Reaction at the injection site": ["Pain", "Redness", "Swelling"],
    "Systemic reaction": ["Fatigue", "Headache", "Fever"],
}
tables = []
for number, dose in enumerate(["Dose 1", "Dose 2"], 24):
    of_dose = diary.filter(pl.col("DOSE") == dose)
    with_diary = ts.subject_data(
        adsl.join(of_dose, on="USUBJID", how="semi"),
        id="USUBJID",
        by="TRT01A",
        levels={"TRT01A": ["Vaccine", "Placebo"]},
    )
    table = with_diary.table(
        of_dose,
        columns="TRT01A",
        stats_in_columns=True,
        where={"GRADE": ">0"},
        per_subject={"GRADE": "highest"},
        levels={"REACTION": kinds, "GRADE": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3}},
        labels={"REACTION": "Reaction", "GRADE": "Highest grade"},
    ).add_count("GRADE", inside="REACTION", stats=["n (%)", "exact ci"])
    tables.append(
        table.title(
            f"Table 14.3.1.{number}",
            f"Any reaction within 7 days after {dose.lower()}",
            "Vaccinated subjects with a diary",
        )
    )
tr.Report(tables).save(
    "reactions-any.pdf", "reactions-any.docx", "reactions-any.rtf", "reactions-any.xlsx"
)
