"""A report prints a page smaller than it is: rows must not run into each other."""

from __future__ import annotations

from functools import partial
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, texts

import tabsummary as ts


def wide_pages() -> dict[str, Any]:
    """Figures with more rows than a page can hold, or as high as they get."""
    rng = np.random.default_rng(8)
    people = pd.DataFrame({"id": range(90), "weeks": rng.integers(5, 90, 90)})
    people["arm"] = [f"Dose {i % 4}" for i in range(90)]
    for week in range(4):
        people[f"Week {week}"] = rng.choice(["Low", "Normal", "High"], 90)
    events = pd.DataFrame(
        [{"id": i, "term": f"Side effect {k}"} for i in range(90) for k in range(45)
         if rng.random() < 0.3]
    )  # fmt: skip
    trial = ts.subject_data(people, id="id", by="arm")
    weeks = [f"Week {i}" for i in range(4)]
    return {
        "heatmap": lambda: trial.plot.heatmap(events, "term"),
        "sankey": lambda: trial.plot.sankey(people, weeks),
    }


@pytest.mark.parametrize("name", ["heatmap", "sankey"])
def test_every_page_can_be_read_in_a_report_with_titles_and_footnotes(
    name: str, tmp_path: Any
) -> None:
    import tabreport as tr

    plot = wide_pages()[name]()
    seen: dict[int, tuple[float, Any]] = {}

    def look(i: int, page: Any) -> None:
        seen[i] = (page.dpi / 100, page.get_size_inches().copy())

    for i, page in enumerate(plot.pages):
        page.hooks = [*page.hooks, partial(look, i, page)]
    report = tr.figure(plot, dpi=100).title("Figure 14.3.1", "A title", "Safety")
    for i in range(5):
        report = report.footnote(f"Note {i}: how the numbers were made.")
    report.page(orientation="landscape", font_size=9).save(tmp_path / "one.rtf")
    assert len(seen) == len(plot.pages)
    for i, page in enumerate(plot.pages):
        zoom, size = seen[i]
        least = min(t.get_fontsize() for t in texts(page))
        assert least * zoom >= 6.49
        page.set_size_inches(size, forward=False)
    check_readable(plot)
