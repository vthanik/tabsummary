"""The data of the CDISC pilot study, for tests that compare with its printed report.

The data stay where they are and never come into this repository. A test that needs
them is skipped where the folder ``pilot-data`` is missing.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

import pytest

FOLDER = Path(__file__).parents[2] / "pilot-data"
"""Its xpt files, or a link to them. git ignores this folder."""
ARMS = ("Placebo", "Xanomeline Low Dose", "Xanomeline High Dose")


@cache
def _read(name: str, engine: str) -> Any:
    import pyreadstat

    return pyreadstat.read_xport(FOLDER / f"{name}.xpt", output_format=engine)[0]


def pilot(name: str, engine: str = "pandas") -> Any:
    """One table of the study, for example ``pilot("adsl")``."""
    pytest.importorskip("pyreadstat")
    if not (FOLDER / f"{name}.xpt").exists():
        pytest.skip("The data of the CDISC pilot study are not on this computer.")
    return _read(name, engine)
