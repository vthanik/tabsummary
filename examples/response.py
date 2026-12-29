"""Best overall response

The best response of each patient, followed by the two usual rates: the response rate includes complete and
partial responses, and the disease control rate also includes stable disease.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

table = (
    efficacy.summary(
        {"BOR": "Best response"},
        levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
        flags={
            "Response (CR, PR)": {"BOR": ["CR", "PR"]},
            "Disease control (CR, PR, SD)": {"BOR": ["CR", "PR", "SD"]},
        },
    )
    .compare("Chemotherapy")  # New drug against Chemotherapy
    .p_values()
)

report = tr.Report(table).title(
    "Table 14.2.1", "Best overall response", "Full analysis set"
)
report.save("response.pdf", "response.docx", "response.rtf")
