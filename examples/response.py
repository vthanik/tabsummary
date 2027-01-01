"""Best overall response

The best response of each patient, followed by the two usual rates: the response rate includes complete and
partial responses, and the disease control rate also includes stable disease. 100% is all patients of the
treatment. The p-value beside `Best response` compares all five categories together.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
(
    efficacy.table(
        levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]}, labels={"BOR": "Best response"}
    )
    .add_count("BOR")
    .add_count(
        rows={
            "Response (CR, PR)": {"BOR": ["CR", "PR"]},
            "Disease control (CR, PR, SD)": {"BOR": ["CR", "PR", "SD"]},
        }
    )
    .add_comparison("difference (ci)", "p-value", to="Chemotherapy")
    .title("Table 14.2.1", "Best overall response", "Full analysis set")
    .save("response.pdf", "response.docx", "response.rtf", "response.xlsx")
)
