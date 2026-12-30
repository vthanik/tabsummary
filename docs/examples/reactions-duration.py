"""Duration of vaccine reactions

The number of days with a reaction, for each reaction and dose. Only subjects with this reaction count, so
the column `n` tells how many they are. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
diary = pd.read_csv(
    "data/vax_diary.csv"
)  # one row for each subject, dose, reaction and day
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)

present = diary[diary["GRADE"] > 0]
days = (
    present.groupby(["USUBJID", "REACTION", "DOSE"]).size().rename("DAYS").reset_index()
)
table = (
    vaccinated.summary(
        days,
        {"DAYS": ""},
        within=["REACTION", "DOSE"],
        levels={
            "REACTION": ["Pain", "Redness", "Swelling", "Fatigue", "Headache", "Fever"]
        },
        across="stats",
        missing=False,
    )
    .stats(["n", "mean (sd)", "median", "min, max"])
    .headings("column", names=["Reaction", "Dose"])
    # 25 of them had no reaction and one has no diary. "n" shows who had one.
    .texts({"26 subjects have no row in the data.": ""})
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.26",
    "Days with a reaction in the 7 days after vaccination",
    "Vaccinated subjects",
)
report.save(
    "reactions-duration.pdf", "reactions-duration.docx", "reactions-duration.rtf"
)
