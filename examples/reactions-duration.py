"""Duration of vaccine reactions

The number of days with a reaction, for each reaction and dose. Only subjects with this reaction count, so
the column `n` tells how many they are. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
# One row for each subject, dose, reaction and day
diary = pd.read_csv("data/vax_diary.csv")
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
present = diary[diary["GRADE"] > 0]
days = (
    present.groupby(["USUBJID", "REACTION", "DOSE"]).size().rename("DAYS").reset_index()
)
(
    vaccinated.table(
        days,
        columns=["TRT01A", "statistics"],
        sections=["REACTION", "DOSE"],
        levels={
            "REACTION": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
        },
        labels={"DAYS": "", "REACTION": "Reaction", "DOSE": "Dose"},
    )
    .add_summary("DAYS", stats=["n", "mean (sd)", "median", "min, max"])
    .section_headings("column")
    .blank_lines(after="REACTION")
    .title(
        "Table 14.3.1.26",
        "Days with a reaction in the 7 days after vaccination",
        "Vaccinated subjects",
    )
    .save(
        "reactions-duration.pdf",
        "reactions-duration.docx",
        "reactions-duration.rtf",
        "reactions-duration.xlsx",
    )
)
