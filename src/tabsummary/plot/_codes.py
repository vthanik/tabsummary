"""``missing=`` of a figure: values that stand for "no value".

They become empty before the figure reads anything, so before every ``where=``, also in
the data frames inside its parts.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .._data import Data, is_frame
from .._missing import (
    check_codes,
    check_found,
    check_not_of_subjects,
    columns_used,
    without_codes,
)


def cleaned(name: str, said: Mapping[str, Any]) -> dict[str, Any]:
    """The words of a call, with empty cells for the codes and without ``missing=``."""
    from .._subject_data import SubjectData

    own, out_of = said.get("missing"), said.get("out_of")
    study = of_study = None
    if isinstance(out_of, SubjectData):
        study, of_study = out_of._data, out_of._options["missing"]
    words = {word: value for word, value in said.items() if word != "missing"}
    if own is None and of_study is None:
        return words
    check_codes(own)
    if study is not None:
        check_not_of_subjects(own, study)
    tables: list[Data] = []

    def clean(value: Any) -> Any:
        if is_frame(value):
            tables.append(without_codes(Data(value), of_study, own))
            return tables[-1]
        if isinstance(value, Mapping):
            return {key: clean(one) for key, one in value.items()}
        return value

    words = {word: clean(value) for word, value in words.items()}
    if every := [*tables, *([] if study is None else [study])]:
        check_found(own, every)
    for table in tables:
        table.emptied = {n: table.emptied[n] for n in columns_used(name, table, words)}
    return words
