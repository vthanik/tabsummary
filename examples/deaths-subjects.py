"""Deaths: number and list of the subjects

For each cause and treatment, the number of deaths and the numbers of the subjects. pandas makes the rows,
so the table needs only `tr.Report`. The data are simulated.
"""

import pandas as pd
import tabreport as tr

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")

deaths = adsl[adsl["DTHMONTH"].notna()].copy()
fatal = adae.loc[adae["AEOUT"] == "Fatal", "USUBJID"]
deaths["CAUSE"] = (
    deaths["USUBJID"]
    .isin(fatal)
    .map({True: "Adverse event", False: "Disease under study"})
)
table = deaths.groupby(["CAUSE", "TRT01P"], as_index=False).agg(
    n=("USUBJID", "size"), SUBJECTS=("USUBJID", ", ".join)
)

report = (
    tr.Report(
        table,
        columns={
            "CAUSE": "Cause of death",
            "TRT01P": "Treatment",
            "n": "Deaths",
            "SUBJECTS": "Subjects",
        },
    )
    .groups("CAUSE", display="column", blank_line="CAUSE")
    .style(columns="SUBJECTS", width=5)
    .title("Table 14.3.2.3", "Deaths and their causes", "Safety population")
)
report.save("deaths-subjects.pdf", "deaths-subjects.docx", "deaths-subjects.rtf")
