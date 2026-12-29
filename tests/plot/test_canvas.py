"""What a report does to a figure: it prints the page in another size."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import numpy as np
import pandas as pd
import pytest
from matplotlib.image import imread
from matplotlib.patches import Rectangle
from reading import drawn, texts

import tabular_summary as ts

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
        "flow": plot.flow(PEOPLE, by="arm", id="id", stopped="why"),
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


@pytest.mark.parametrize("name", ["flow", "venn", "upset", "timeline", "sunburst"])
def test_a_smaller_page_shows_the_same_picture(name: str) -> None:
    page = figures()[name].figure
    size = page.get_size_inches().copy()
    whole = picture(page, 80)
    # A diagram has fixed places. The lines of the others can get closer below 0.8.
    part = 0.5 if name in ("flow", "venn", "sunburst") else 0.85
    page.set_size_inches(size * part, forward=False)
    small = picture(page, 80 / part)
    assert small.shape == whole.shape and np.array_equal(small, whole)
    assert list(page.get_size_inches()) == list(size * part)
    if name in ("flow", "venn", "sunburst"):
        page.set_size_inches(size * 2, forward=False)
        assert np.array_equal(picture(page, 40), whole)


def test_bold_text_stays_in_its_box() -> None:
    names = [f"{w} dose of xanomeline" for w in ("Low", "High", "Very high", "Lowest")]
    for groups in (names[:2], names[:3], names):
        data = PEOPLE.assign(arm=[groups[i % len(groups)] for i in range(40)])
        page = ts.plot.flow(data, by="arm", id="id", stopped="why").figure
        renderer = drawn(page)
        boxes = [
            p.get_window_extent(renderer)
            for p in page.axes[0].patches
            if isinstance(p, Rectangle) and p.get_facecolor()[:3] == (1, 1, 1)
        ]
        bold = [t for t in texts(page) if t.get_weight() == "bold"]
        assert len(bold) > 2 * len(groups)
        for text in bold:
            one = text.get_window_extent(renderer)
            (own,) = [b for b in boxes if b.contains(one.x0, (one.y0 + one.y1) / 2)]
            assert one.x1 < own.x1, text.get_text()
