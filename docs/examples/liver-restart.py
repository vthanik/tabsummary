"""Treatment started again after a liver event

What were the liver values before the treatment started again, and what happened then? All rows below the
first describe only the patients who started again. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
arms = ["Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arms}
)

again = adliver[adliver["RESTART"] == "Yes"]
table = (
    ts.combine(
        {
            "All": safety.counts(again, flags={"Subjects who started again": {}}),
            "After a liver event": safety.summary(
                again,
                {
                    "RESTDOSE": "Dose",
                    "PEAK": "Highest ALT before the restart",
                    "PEAKBILI": "Highest bilirubin before the restart",
                    "RESULT": "After the restart",
                },
                levels={
                    "RESTDOSE": ["Same dose", "Reduced dose"],
                    "PEAK": {
                        "3 to less than 5 times ULN": ">=3, <5",
                        "5 to less than 8 times ULN": ">=5, <8",
                        "8 times ULN or more": ">=8",
                    },
                    "PEAKBILI": {
                        "Less than 2 times ULN": "<2",
                        "2 times ULN or more": ">=2",
                    },
                    "RESULT": [
                        "Restarted without a new rise",
                        "New rise, stopped again",
                    ],
                },
                known=True,
                missing=False,
            ),
        }
    )
    .texts({"All": "Restart"})
    .blank_lines()
)

report = (
    tr.Report(table)
    .title(
        "Table 14.3.4.22",
        "Treatment started again after a liver event",
        "Safety population",
    )
    .footnote("ALT = alanine aminotransferase. ULN = upper limit of normal.")
)
report.save("liver-restart.pdf", "liver-restart.docx", "liver-restart.rtf")
