import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
# One row for each patient and planned visit, as long as the patient is on treatment
planned = pl.DataFrame(
    {"AVISIT": ["Week 8", "Week 16", "Week 24"], "DAY": [56, 112, 168]}
)
visits = adsl.select("USUBJID", "TRTDURD").join(planned, how="cross")
visits = visits.filter(pl.col("TRTDURD") >= pl.col("DAY"))
tested = adlb.filter(pl.col("PARAMCD") == "ALT", pl.col("AVAL").is_not_null()).select(
    "USUBJID", "AVISIT", RESULT=pl.lit("Yes")
)
visits = visits.join(tested, on=["USUBJID", "AVISIT"], how="left").with_columns(
    pl.col("RESULT").fill_null("No")
)

figure = safety.plot.bars(
    visits,
    "AVISIT",
    stack="RESULT",
    panels="TRT01A",
    levels={"AVISIT": list(planned["AVISIT"]), "RESULT": ["Yes", "No"]},
    labels={"AVISIT": "Visit", "RESULT": "ALT result"},
).y_axis(label="Patients on treatment (%)", limits=(0, 100))

(
    tr.Report(figure)
    .title("Figure 14.3.4.3", "ALT results at each visit", "Safety population")
    .save(
        "figure-lab-available.pdf",
        "figure-lab-available.docx",
        "figure-lab-available.rtf",
        "figure-lab-available.xlsx",
    )
)
