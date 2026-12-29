"""Gets the data of one example that may not be copied here: the heart attack study.

Run it with ``uv run python validation/sas/fetch.py``. It asks one public address of
the University of California for one file, and writes ``validation/sas/cache``.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ADDRESS = "https://stats.idre.ucla.edu/wp-content/uploads/2016/02/whas500.sas7bdat"


def main() -> int:
    import pandas as pd

    target = Path(__file__).parent / "cache" / "whas500_survival.csv"
    if target.exists():
        print(f"Already here: {target}")
        return 0
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "whas500.sas7bdat"
        # curl knows the certificates of this computer; Python may not.
        subprocess.run(
            ["curl", "-fsSL", "--max-time", "60", "-o", str(path), ADDRESS], check=True
        )
        data = pd.read_sas(path)
    data.columns = data.columns.str.lower()
    if len(data) != 500:
        print(f"The file has {len(data)} rows, not 500. Nothing was written.")
        return 1
    target.parent.mkdir(exist_ok=True)
    data[["id", "lenfol", "fstat", "afb"]].astype(int).to_csv(target, index=False)
    print(f"Written: {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
