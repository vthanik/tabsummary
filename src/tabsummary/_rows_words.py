"""The words ``rows=`` and ``label=`` of the steps that add rows.

``rows=`` is the text of a counted row, or a dictionary of several with their
conditions. ``label=`` is the line without numbers above the rows of a step. The text
that a variable has everywhere stands in ``labels=`` of the table.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ._arrange import KNOWN, RECORD, WHOLE
from ._cells import Records
from ._errors import InputError, nearest, need_dictionary
from ._package_words import Word

Rows = dict[str, Mapping[str, Any]]
"""The text of each row and its condition."""
CONDITIONS = '{"Any event": {}, "Related": {"related": "Y"}}'


def written(value: Any) -> str:
    """A text in double quotes, as in all our examples, also inside a dictionary."""
    if isinstance(value, Mapping):
        inside = (f"{written(k)}: {written(v)}" for k, v in value.items())
        return f"{{{', '.join(inside)}}}"
    if isinstance(value, list):
        return f"[{', '.join(map(written, value))}]"
    return f'"{value}"' if isinstance(value, str) and '"' not in value else repr(value)


# ---- rows=


def read_rows(rows: Any, step: str) -> Rows:
    """One text is a row without a condition. Empty without ``rows=``."""
    if rows is None:
        return {}
    if isinstance(rows, str):
        rows = {rows: {}}
    if isinstance(rows, set | frozenset) and rows:
        raise InputError(
            f"{step}(): rows= got a set, and a set has no order. Write a list of "
            f"yes/no variables, rows={written(sorted(map(str, rows)))}."
        )
    if isinstance(rows, list | tuple) and rows:  # add_count() has read its own
        raise InputError(
            f"{step}(): rows= takes no list, because nobody knows whom each row "
            "counts. Write a dictionary with the text of each row and its condition, "
            f"{CONDITIONS}."
        )
    if (
        not isinstance(rows, Mapping)
        or not rows
        or not all(isinstance(one, Mapping) for one in rows.values())
    ):
        raise InputError(
            f"{step}(): rows= needs the text of one row, or a dictionary with the text "
            f"of each row and its condition, {CONDITIONS}. An empty condition counts "
            "all."
        )
    if not all(isinstance(text, str) and text.strip() for text in rows):
        raise InputError(
            f"{step}(): rows= needs the text of the row, and here it is empty. To "
            "leave out the line above the values of a variable write label=False."
        )
    return dict(rows)


def risk_of_step(records: Records, at_risk: Any) -> Mapping[str, Any] | None:
    """``at_risk={"sex": "M"}``: a condition for all rows, and no rows with their own.

    The condition of one row is a dictionary inside: ``{"Prostatitis": {"sex": "M"}}``.
    """
    need_dictionary(at_risk, "at_risk=", '{"sex": "M"}')
    by_row = [k for k, v in (at_risk or {}).items() if isinstance(v, Mapping)]
    if not at_risk or len(by_row) == len(at_risk):
        return None
    if by_row:
        other = next(k for k in at_risk if k not in by_row)
        raise InputError(
            f"at_risk=: {written({other: at_risk[other]})} is a condition for all "
            f"rows, and {by_row[0]!r} has one of its own, so nobody knows if both are "
            "meant. Write the condition of each row, or give the row a step of its own."
        )
    for name, want in at_risk.items():
        try:
            records.need(name, "at_risk=")
        except InputError as error:
            raise InputError(
                f"{error} For one row write its text and the condition: at_risk="
                f'{{{written(name)}: {{"sex": {written(want)}}}}}.'
            ) from None
        if not records.of_subject(name):
            raise InputError(not_of_subject(name))
    records.table.where(at_risk, "at_risk=")  # stops at a value that nobody has
    return dict(at_risk)


def not_of_subject(name: str) -> str:
    return (
        f"at_risk=: {name} is no variable of the subject data, so nobody knows who is "
        "at risk without an event."
    )


def each_row(
    rows: Rows, words: Mapping[str, Any], step: str
) -> list[tuple[str, dict[str, Any]]]:
    """The text of each row, and the words of the step with its own condition."""
    example = '{"Prostate cancer": {"sex": "M"}}'
    need_dictionary(words.get("at_risk"), "at_risk=", example)
    general, at_risk = words.get("where") or {}, words.get("at_risk") or {}
    for text in at_risk:
        if text not in rows:
            raise InputError(
                f"at_risk=: no row has the text {text!r}. "
                + nearest(text, [*rows], "The rows are")
            )
    out: list[tuple[str, dict[str, Any]]] = []
    for text, own in rows.items():
        if twice := [name for name in own if name in general]:
            raise InputError(
                f"{step}(): where= and the row {text!r} both choose {twice[0]}. Write "
                "it in one of them."
            )
        more = {"at_risk": {text: at_risk[text]}} if text in at_risk else {}
        plain = {k: v for k, v in words.items() if k != "at_risk"}
        out.append((text, {**plain, **more, "own": own}))
    return out


def row_above(
    records: Records, rows: Rows, names: Sequence[str], step: str
) -> str | None:
    """The text of the one row above the values of a variable. ``names``: all."""
    if not rows:
        return None
    text, more = next(iter(rows)), ", ..." * (step == "add_rate")
    said = f'"{names[-1]}"' + (f", inside={written([*names[:-1]])}" * (len(names) > 1))
    if len(rows) > 1 or rows[text]:
        raise InputError(
            f"{step}(): rows with conditions are a step of their own, and the values "
            f"of {names[-1]} are another one. Write .{step}(rows={written(rows)}"
            f"{more}).{step}({said}{more})."
        )
    for name in names:
        known = (name, records.label(name).strip())
        if text.strip().casefold() in map(str.casefold, known):
            right = f"{{{written(name)}: {written(text.strip())}}}"
            raise InputError(
                f"{step}(): rows= adds a row that counts everybody, and {text!r} is "
                f"the name of {name}. Write label={written(text.strip())}, or for "
                f"all tables of these data labels={right} in the table."
            )
        levels = [one.label.casefold() for one in records.levels_of(name)]
        if text.strip().casefold() in levels:
            raise InputError(
                f"{step}(): {text!r} is a value of {name}. rows= adds a counted row, "
                "it does not choose values. For some values write where="
                f"{{{written(name)}: {written(text)}}}."
            )
    return text


def check_no_variable(records: Records, rows: Any, step: str) -> None:
    """``rows="diabetes"`` would count everybody, under the name of a variable."""
    if isinstance(rows, str) and records.has(rows):
        right = (
            "To count one of its values write the text and the value: "
            f'rows={{"Text of the row": {{{written(rows)}: "Y"}}}}.'
        )
        if step == "add_count":
            right = f"To count its yes write a list: rows={written([rows])}."
        raise InputError(
            f"{step}(): rows={written(rows)} is the text of a row that counts "
            f"everybody, and {rows} is a variable. {right} For a row for each value "
            f"write .{step}({written(rows)}{', ...' * (step == 'add_rate')})."
        )


# ---- label=


def check_label(label: Any, step: str) -> None:
    if label is None or label is False:
        return
    if not isinstance(label, str) or not label.strip():
        raise InputError(
            f'{step}(): label= is the text above the rows, label="Severity", or '
            f"label=False for no line, and not {label!r}."
        )


def check_no_label(
    label: Any, row: str | None, names: Sequence[str], step: str
) -> None:
    """``label=False`` where no line is. ``names``: all variables."""
    if label is not False or len(names) > 1:
        return
    if not names:
        raise InputError(
            f"{step}(): label=False leaves out the line above the values of a "
            "variable, and a row without a variable has none. Leave label= out."
        )
    if row is not None:
        raise InputError(
            f"{step}(): the row {row!r} stands above the values in place of the line, "
            "so label=False says nothing. Leave one of them out."
        )


def check_one_label(
    label: Any, rows: Rows, names: Sequence[str], words: Mapping[str, Any], step: str
) -> None:
    """Words that belong to one variable, and this call has several."""
    more = ", ..." * (step == "add_rate")
    said = ", ".join(map(written, names))
    if isinstance(label, str):
        each = ", ".join(f"{written(name)}: ..." for name in names)
        raise InputError(
            f"{step}(): one label for {len(names)} variables. Write a step for each "
            f"variable, or the texts in table(): labels={{{each}}}."
        )
    if rows:
        raise InputError(
            f"{step}(): rows= adds a row that counts everybody, and this call has "
            f"{len(names)} variables. Write the row as a step of its own: "
            f".{step}(rows={written(_short(rows))}{more}).{step}({said}{more})."
        )
    if words.get("at_risk"):
        raise InputError(
            f"{step}(): at_risk= names rows of one variable. Write one step for each."
        )


def _short(rows: Rows) -> Any:
    """``rows="Any event"`` for one row without a condition."""
    text = next(iter(rows))
    return text if len(rows) == 1 and not rows[text] else rows


def check_has_rows(label: Any, rows: Rows, step: str) -> None:
    """A label has no numbers, so it needs something below it."""
    if isinstance(label, str) and not rows:
        more = ", ..." * (step == "add_rate")
        raise InputError(
            f"{step}(): a label has no numbers. For a row that counts everybody write "
            f".{step}(rows={written(label)}{more}), and for the text above the values "
            f'of a variable name the variable: .{step}("sex", label={written(label)}'
            f"{more})."
        )


# ---- 100 %


def said_as(of: Word | str) -> str:
    """What 100 % is, as the user writes it: ``denominator_by="sex"``."""
    if isinstance(of, Word):
        return f"denominator={of}"
    return f"denominator_by={written(of)}"


def check_one_whole(
    records: Records, label: str | None, names: Sequence[str], of: Word | str,
    at_risk: Mapping[str, Any], step: str,
) -> None:  # fmt: skip
    """One row for everybody needs one 100 %, and not another one for each value."""
    if label is None or not names:
        return
    own = f".{step}(rows={written(label)}"
    if of in names or of == KNOWN:
        more = f", denominator={WHOLE})" if step == "add_count" else ", ...)"
        said = said_as(of)
        raise InputError(
            f"{step}(): {said} depends on the value of "
            f"{of if of in names else names[-1]}, and the row {label!r} counts "
            f"everybody. Write this row as a step of its own: {own}{more}."
        )
    for name in names[:-1]:
        for one in records.levels_of(name):
            if one.label in at_risk:
                raise InputError(
                    f"{step}(): at_risk= names {one.label!r}, a value of {name}, and "
                    f"the row {label!r} counts everybody. Write this row as a step of "
                    f"its own: {own})."
                )


def check_not_itself(
    records: Records, rows: Rows, where: Any, of: Word | str, step: str
) -> None:
    """Who is counted in the only row would also be who is 100 %."""
    text = next(iter(rows), "")
    of_records = of == RECORD or (isinstance(of, str) and not records.of_subject(of))
    if not of_records or not where or len(rows) != 1 or rows[text]:
        return
    right, said = written({text: dict(where)}), said_as(of)
    raise InputError(
        f"{step}(): with {said} the subjects that meet where= are "
        f"100 %, so {text!r} would always be 100 %. For its share of all with a "
        f"record write the condition of the row: rows={right}."
    )
