"""``n=safety`` below the headings of a finished table: ``SubjectData.__counts__``."""

from __future__ import annotations

import pytest
from table_data import SUBJECTS, InputError, safety

import tabsummary as ts


def test_the_subjects_of_a_heading_and_of_a_page() -> None:
    # Placebo: S01 F, S02 F, S03 M, S04 M. Drug: S05, S06, S07 F, S08, S09 M.
    study = safety()
    assert study.__counts__({"by": "Placebo"}) == 4
    assert study.__counts__({"by": "Drug", "sex": "F"}) == 3
    assert study.__counts__({"by": "Drug", "sex": "F", "region": "Europe"}) == 2
    assert study.__counts__({"sex": "M"}) == 4
    # S04 has no race: "" is missing
    assert study.__counts__({"by": "Placebo", "race": None}) == 1
    assert study.__counts__({"by": "Placebo", "race": float("nan")}) == 1


def test_a_label_of_levels_and_the_value_of_the_data_both_work() -> None:
    study = ts.subject_data(
        SUBJECTS, id="id", by="arm", where={"safe": "Y"},
        levels={"sex": {"Women": "F", "Men": "M"},
                "arm": {"P": "Placebo", "D": "Drug"}},
    )  # fmt: skip
    for woman in ("Women", "F"):
        for arm in ("P", "Placebo"):
            assert study.__counts__({"by": arm, "sex": woman}) == 2


def test_what_nobody_knows_stops() -> None:
    study = safety()
    for columns, said in (
        ({"by": "Placbo"}, "Did you mean 'Placebo'"),
        ({"by": "Placebo", "sex": "female"}, "nobody has 'female' in sex"),
        ({"by": "Placebo", "country_2": "Spain"}, "no variable 'country_2'"),
    ):
        with pytest.raises(InputError, match=said):
            study.__counts__(columns)
    alone = ts.subject_data(SUBJECTS, id="id")
    with pytest.raises(InputError, match="no by="):
        alone.__counts__({"by": "Placebo"})
