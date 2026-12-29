"""Gets the data of the public CDISC pilot study, and makes one table per example.

    uv run python validation/pilot/fetch.py            # downloads about 30 MB
    uv run python validation/pilot/fetch.py FOLDER     # you have the .xpt files

The tables go to ``validation/pilot/cache``, which is not part of this repository.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
ADDRESS = (
    "https://raw.githubusercontent.com/cdisc-org/sdtm-adam-pilot-project/master/"
    "updated-pilot-submission-package/900172/m5/datasets/cdiscpilot01/analysis/adam/"
    "datasets/"
)
FILES = ("adsl", "adae", "adqsadas", "adqscibc", "adqsnpix")
SHORT = {
    "Placebo": "placebo",
    "Xanomeline Low Dose": "low",
    "Xanomeline High Dose": "high",
}


def download() -> Path:
    folder = CACHE / "xpt"
    folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        path = folder / f"{name}.xpt"
        if path.exists():
            continue
        print(f"Getting {name}.xpt")
        part = path.with_suffix(".part")
        subprocess.run(
            ["curl", "-sSfL", "-o", part, f"{ADDRESS}{path.name}"], check=True
        )
        part.rename(path)
        time.sleep(1)
    return folder


def read(folder: Path, name: str) -> Any:
    import pandas as pd

    d = pd.read_sas(folder / f"{name}.xpt", encoding="latin1")
    for c in d.select_dtypes("number"):
        d.loc[d[c].abs() < 1e-60, c] = 0  # How pandas reads the 0 of a SAS file.
    arm = next(c for c in ("TRT01P", "TRTP", "TRTA") if c in d)
    return d.assign(arm=d[arm].map(SHORT), dose=d[arm].map({
        "Placebo": 0, "Xanomeline Low Dose": 54, "Xanomeline High Dose": 81
    }))  # fmt: skip


def tables(folder: Path) -> dict[str, Any]:
    out = {}
    s = read(folder, "adsl")
    out["pilot_disposition"] = s[["arm", "EFFFL", "COMP24FL", "DCREASCD"]]
    race = s.RACE.map({"WHITE": "Caucasian", "BLACK OR AFRICAN AMERICAN": "African"})
    race = race.fillna("Other").where(s.ETHNIC != "HISPANIC OR LATINO", "Hispanic")
    measured = ["AGE", "MMSETOT", "DURDIS", "EDUCLVL", "WEIGHTBL", "HEIGHTBL", "BMIBL"]
    grouped = ["AGEGR1", "SEX", "race", "DURDSGR1", "BMIBLGR1"]
    out["pilot_demographics"] = s.assign(race=race)[["arm", *measured, *grouped]]
    keep = ["USUBJID", "arm", "dose", "SITEGR1", "SEX", "COMP24FL"]
    a = read(folder, "adqsadas")
    a = a[(a.PARAMCD == "ACTOT") & (a.EFFFL == "Y") & (a.ANL01FL == "Y")]
    a = a[a.AVISITN > 0].assign(carried=(a.DTYPE == "LOCF").astype(int))
    names = ["AVISITN", "carried", "BASE", "AVAL", "CHG"]
    out["pilot_adas"] = a[[*keep, *names]]
    out["pilot_adas_mmrm"] = out["pilot_adas"].query("carried == 0")
    c = read(folder, "adqscibc")
    c = c[(c.EFFFL == "Y") & (c.ANL01FL == "Y")]
    out["pilot_cibic"] = c[[*keep, "AVISITN", "AVAL"]]
    out["pilot_cibic_cmh"] = out["pilot_cibic"]
    n = read(folder, "adqsnpix")
    n = n[(n.PARAMCD == "NPTOT") & (n.EFFFL == "Y") & (n.ANL01FL == "Y")]
    n = n[(n.AVISITN == 0) | n.AVISITN.between(4, 24)]
    out["pilot_npix"] = n[[*keep, "AVISITN", "AVAL"]]
    e = read(folder, "adae")
    e = e[e.TRTEMFL == "Y"][["USUBJID", "arm", "AEBODSYS", "AEDECOD", "AESER"]]
    out["pilot_adverse_events"] = e.drop_duplicates()
    return out


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else download()
    CACHE.mkdir(exist_ok=True)
    for name, t in tables(folder).items():
        t.to_csv(CACHE / f"{name}.csv", index=False)
        print(f"{name}: {len(t)} rows")


if __name__ == "__main__":
    main()
