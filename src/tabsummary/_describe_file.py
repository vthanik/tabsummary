"""``ts.describe(...).save()``: the overview as one table of a file.

It shows what the screen shows, without the bars. An id and free text print only how
many different values there are, and a sentence that stands once does not print.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

import narwhals.stable.v2 as nw

from ._data import native_frame
from ._describe import (
    CODES,
    FEW,
    PERCENT,
    Column,
    Part,
    _one_line,
    _share,
    _short_view,
    _statistics,
)
from ._errors import InputError

if TYPE_CHECKING:
    from ._describe import Description

_GAP, _KEY = r"[ _.-]*", "(id|no|nr|num|number|key|code)"
_PERSON = re.compile(
    f"(?i)id|[pu]id|mrn|ssn|(u?subj(ect)?|patient|person|participant)({_GAP}{_KEY})?"
    f"|(pat|record|case|rand(om(i[sz]ation)?)?|screen(ing)?|enrol(l?ment)?){_GAP}{_KEY}"
    f"|pt{_GAP}(id|no|nr)|study[ _.-]+id"
    f"|id{_GAP}(subj(ect)?|pat(ient)?|person|participant)"
    f"|((first|last|sur|full|patient|subject|person){_GAP})?name|initials"
    f"|e{_GAP}mail|phone|address"
)
"""The name of a column that says who it is."""
_SENTENCE = 4
"""From so many words on, a text that stands once is no class but a sentence."""
_ID = re.compile(r"(?i)(?<!ac|lu|ip|ro|io)id$")
"""Not uric acid, fluid, lipid, steroid and opioid."""
_BESIDE = ("column", "label", "type")
NO_VALUE = "-"


def told(found: Description) -> dict[str, Any]:
    """What `tabreport` needs for the table."""
    for name in found._by:
        _check_group(found._column(name))
    first = found._content[0] if found._content else ""
    rows, notes = [], [first if isinstance(first, str) and first else PERCENT]
    values = [f"value_{i}" for i, _ in enumerate(found._groups, 1)]
    for name in found._names:
        column = found._column(name)
        label = column.data.label(name)
        beside = (name, "" if label == name else label, column.type)
        if _looks_like_an_id(column, found._named):
            long = len(f"{column.values[-1]:.0f}")
            notes.append(
                f"{_one_line(name)}: numbers of {long} digits can be an id, so no "
                f"value prints. Name the variable to see them: "
                f'ts.describe(data, "{name}").'
            )
        for statistic, texts in _lines(column, found._parts(column), found._named):
            row = (*beside, statistic, *texts)
            rows.append(dict(zip((*_BESIDE, "statistic", *values), row, strict=True)))
        if column.kind in ("number", "text", "category") and not _hides(
            column, found._named
        ):
            facts = column.findings(bool(found._by))
            notes += [f"Look at {_one_line(name)}: {fact}." for fact in facts]
    notes = [x.replace("{", "{{").replace("}", "}}") for x in notes]
    own = [x for x in _BESIDE if any(row[x] for row in rows)]
    schema = dict.fromkeys([*own, "statistic", *values], nw.String())
    heads = {
        "column": "Variable", "label": "Label", "type": "Type",
        "statistic": "Statistic or value",
    }  # fmt: skip
    names = [name or "Result" for name, _ in found._groups]
    return {
        "data": native_frame(found._data, rows, schema),
        "sections": own,
        "labels": {k: heads[k] for k in (*own, "statistic")}
        | dict(zip(values, names, strict=True)),
        "steps": [
            ("section_labels", (), {"own_column": True}),
            ("add_footnote", notes, {}),
        ],
    }


def _check_group(column: Column) -> None:
    """The values of ``by=`` are the labels of the columns."""
    if column.kind == "date" or _hides(column):
        what = "a date" if column.kind == "date" else "a value of an id or of free text"
        raise InputError(
            f"by={column.name!r}: each group would print {what} in the file. Write a "
            "variable with few groups."
        )


def _hides(column: Column, named: bool = False) -> bool:
    """Is it an id or free text? ``named``: the user asked for this column."""
    if column.ident or _PERSON.fullmatch(column.name):
        return True
    if column.kind in ("text", "category") or _called_id(column):
        return _many(column)
    return _looks_like_an_id(column, named)


def _many(column: Column) -> bool:
    count = len(column.values)
    return count > FEW or (count > 1 and bool(column.total.max() == 1))


def _whole(column: Column) -> bool:
    return column.kind == "number" and all(v % 1 == 0 for v in column.values)


def _called_id(column: Column) -> bool:
    return _whole(column) and bool(_ID.search(column.name))


def _looks_like_an_id(column: Column, named: bool) -> bool:
    """Whole numbers, all equally long, from five digits, and not round.

    They can be an income too, so they print if the user names the variable.
    """
    if named or _PERSON.fullmatch(column.name) or column.ident or not _whole(column):
        return False
    long = [f"{v:.0f}" for v in column.values if v not in CODES]
    same = len({len(x) for x in long}) == 1 and len(long[0]) >= 5
    return same and any(x[-1] != "0" for x in long) and _many(column)


def _lines(
    column: Column, parts: Sequence[Part], named: bool
) -> list[tuple[str, list[str]]]:
    """Each statistic, with its text for each group."""
    lines = [
        ("n", [f"{part.n:,}" for part in parts]),
        ("missing", [_count(part.missing, part.rows) for part in parts]),
    ]
    if not any(part.n for part in parts):
        return lines
    if _hides(column, named):
        return [*lines, _different(parts)]
    for word in ("incomplete", "not_valid", "infinite"):
        if any(part.numbers[word] for part in parts):
            texts = [f"{part.numbers[word] or 0:,}" for part in parts]
            lines.append((word.replace("_", " "), texts))
    counted = column.few or column.kind in ("text", "category", "true/false")
    if not counted or column.few:
        each = [_said(part, named) for part in parts]
        names = dict.fromkeys(name for one in each for name in one)
        lines += [(k, [one.get(k, NO_VALUE) for one in each]) for k in names]
    if counted:
        own, _ = Part(column, None).sorted
        often = [dict(zip(p.here, p.often.tolist(), strict=True)) for p in parts]
        once = [i for i in own if _is_sentence(column, i)]
        for i in own:
            if i not in once:
                texts = [_count(n.get(i, 0), part.n) if part.n else NO_VALUE
                         for n, part in zip(often, parts, strict=True)]  # fmt: skip
                lines.append((_one_line(column.texts[i]), texts))
        if once:
            counts = [sum(n.get(i, 0) for i in once) for n in often]
            texts = [_count(n, part.n) if part.n else NO_VALUE
                     for n, part in zip(counts, parts, strict=True)]  # fmt: skip
            lines.append(("other text, each once", texts))
    elif column.measured:
        lines.append(_different(parts))
    return lines


def _is_sentence(column: Column, i: int) -> bool:
    once = column.kind == "text" and column.total[i] == 1
    return once and len(column.texts[i].split()) >= _SENTENCE


def _different(parts: Sequence[Part]) -> tuple[str, list[str]]:
    return "distinct values", [f"{len(part.here):,}" for part in parts]


def _count(count: int, out_of: int) -> str:
    return f"{count:,} ({_share(count, out_of)}%)" if count else "0"


def _said(part: Part, named: bool) -> dict[str, str]:
    """The statistics of a number, a date or kinds of values, by their names."""
    if not part.n:
        return {}
    if named and part.column.measured and len(part.x):
        return dict(_statistics(part))
    lines = _short_view(part)
    if part.column.few:
        lines = lines[:2]  # the counts stand below
    return {name: re.sub(r"\( +", "(", text).strip() for name, text, _ in lines}
