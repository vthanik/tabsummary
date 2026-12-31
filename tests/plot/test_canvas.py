"""What a report does to a figure: it prints the page in another size."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import numpy as np
import pandas as pd
import pytest
from matplotlib.image import imread

import tabsummary as ts

PEOPLE = pd.DataFrame(
    {
        "id": range(40),
        "arm": ["Xanomeline Low Dose", "Xanomeline High Dose"] * 20,
        "why": ["Adverse event", None, "Death", None] * 10,
        "a": [True, False, True, True] * 10,
        "b": [True, True, False, False] * 10,
        "day": range(1, 41),
    }
)


def figures() -> dict[str, Any]:
    plot = ts.plot
    bars = {"start": "day", "text": "arm"}
    return {
        "venn": plot.venn(PEOPLE, ["a", "b"], by="arm"),
        "upset": plot.upset(PEOPLE, ["a", "b"], by="arm"),
        "timeline": plot.timeline(PEOPLE, 3, id="id", bars=bars),
        "sunburst": plot.sunburst(PEOPLE, ["arm", "why"]),
    }


def picture(page: Any, dpi: float) -> Any:
    out = BytesIO()
    page.savefig(out, format="png", dpi=dpi)
    out.seek(0)
    return imread(out)


@pytest.mark.parametrize("name", ["venn", "upset", "timeline", "sunburst"])
def test_a_smaller_page_shows_the_same_picture(name: str) -> None:
    page = figures()[name].figure
    size = page.get_size_inches().copy()
    whole = picture(page, 80)
    # A diagram has fixed places. The lines of the others can get closer below 0.8.
    part = 0.5 if name in ("venn", "sunburst") else 0.85
    page.set_size_inches(size * part, forward=False)
    small = picture(page, 80 / part)
    assert small.shape == whole.shape and np.array_equal(small, whole)
    assert list(page.get_size_inches()) == list(size * part)
    if name in ("venn", "sunburst"):
        page.set_size_inches(size * 2, forward=False)
        assert np.array_equal(picture(page, 40), whole)
