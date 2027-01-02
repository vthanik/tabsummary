"""A table as `tabreport` reads it: ``Table.__tabreport__()``.

All pages stand in one data frame, one row for each printed row. Hidden columns say
which page, section and value each row stands for, so that ``.blank_lines(after=)``,
``.cells(rows=)`` and ``.page_breaks()`` can name them. The report draws the headings,
the sections and the pages.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import replace
from typing import Any

from tabreport._build import SAID_STATS

from ._abbreviations import SHORT_FORMS
from ._adjust import listed
from ._arrange import EVERYBODY, PART, Page
from ._board import NOTHING, Board, Column, Row, Size, rows_called
from ._cells import MISSING
from ._column_words import check_names, name_of, new_labels, with_names
from ._comma import Say, as_it_is, in_words
from ._errors import InputError
from ._models_beside import ESTIMATES
from ._stat_labels import in_own_column

LABEL, INDENT, KIND, STATISTIC = "label", "indent", "kind", "statistic"
"""The columns of the data frame that are not of the user."""
VARIABLE, LEVEL = "variable", "level"
"""The two columns of ``.level_labels(own_column=True)``."""
Step = tuple[str, tuple[Any, ...], dict[str, Any]]
OUR_WORDS = {"NE", "reference", EVERYBODY, MISSING, *SHORT_FORMS}
"""Words that a table writes itself, if it needs them: ``.texts({"NE": "NA"})``."""


def told(
    pages: Sequence[Page],
    called: Sequence[Sequence[str]],
    sections: Sequence[Sequence[str]],
    labels: Mapping[str, str],
    native: Callable[[dict[str, list[Any]]], Any],
    shown: Sequence[Step],
    n_text: str = "",
    missing: Callable[[str], str] = str,
    mark: str = ".",
    levels_beside: bool = False,
    stat_labels: Mapping[str, Any] = SAID_STATS,
    theme_decimals: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """The dictionary for `tabreport`.

    ``called``: the names of each page. ``shown``: the steps of the user.
    ``n_text``: N as the heading itself, where no heading has a text.
    ``missing``: the text that the missing values of a variable have.
    ``mark``: the decimal mark of the numbers.
    ``levels_beside``: the values stand in a column beside the name of their variable.
    That is a section of the report with its name in a column.
    ``stat_labels``: what ``.stat_labels()`` says.
    """
    say = as_it_is if mark == "." else in_words(page.board for page in pages)
    first = pages[0].board
    rows = [(page, row) for page in pages for row in page.board.rows if not row.section]
    headed = {row.section for page in pages for row in page.board.rows}
    inside = [name for name in _in_order(sections, rows) if name in headed]
    places = {id(row): [i] for i, (_, row) in enumerate(rows)}
    if stat_labels["own_column"]:
        rows, places = in_own_column(rows, lambda row: _indent(row, inside))
    label, variable = LABEL, None
    if levels_beside:
        known = {*pages[0].values, *inside, *(k for _, row in rows for k in row.at)}
        label, variable = LEVEL, _free(VARIABLE, known)
        old, (rows, new) = rows, _beside(rows, inside, variable)
        places = {k: [x for i in at for x in new[id(old[i][1])]]
                  for k, at in places.items()}  # fmt: skip
        inside.append(variable)
    aside = [*pages[0].values, *inside]
    at = [{**page.values, **row.at} for page, row in rows]
    other = [n for n in dict.fromkeys(k for one in at for k in one) if n not in aside]
    names = _names(first.columns, [*aside, *other])
    given = dict(new_labels(shown))
    shown = with_names(shown, first.columns, names)
    used = [*names, *aside, *other]
    lead = {name: _free(name, used) for name in (label, INDENT, KIND)}
    columns: dict[str, list[Any]] = {
        lead[label]: [str(say(row.label)) for _, row in rows],
        lead[INDENT]: [_indent(row, inside) for _, row in rows],
        lead[KIND]: ["size" if row.kind == "block" else row.kind for _, row in rows],
    }
    for name in (*aside, *other):
        columns[name] = [str(one.get(name, "")) for one in at]
    beside = any(row.stat for _, row in rows)
    if beside:
        stat = _free(STATISTIC, [*used, *lead.values()])
        columns[stat] = [say(row.stat) for _, row in rows]
    behind = [_size_behind(page, row) for page, row in rows]
    sized: dict[str, list[int | None]] = {lead[label]: behind}
    for name, column in zip(names, first.columns, strict=True):
        cells = [
            "" if n is not None else row.cells.get(column.key, "")
            for n, (_, row) in zip(behind, rows, strict=True)
        ]
        sized[name] = [x.n if isinstance(x, Size) else None for x in cells]
        columns[name] = ["" if isinstance(x, Size) else x for x in cells]
    shown = _without_folded(shown, sections, inside)
    in_columns = _in_columns(shown, inside)
    # Beside a section in a column, the heading of the visits names only the visits.
    over = pages[0].stub.label(inside) if in_columns else ""
    cell = "" if beside else say(first.cell_text)
    own = _steps(pages, names, lead, in_columns, n_text, over, say, cell)
    own = _with_groups(own, given, first.columns)
    if beside:
        (step, (headings,), words), *rest = own
        own = [(step, ({stat: "", **headings},), words), *rest]
    shown = _with_our_words(shown, say)
    if variable:
        own = [*own, ("section_labels", (), {"own_column": [variable]})]
        own, shown = (
            _for_two_columns(steps, variable, inside[:-1]) for steps in (own, shown)
        )
    boards = (page.board for page in pages)
    find = _Rows(rows, places, inside, [*zip(called, boards, strict=True)])
    number = _free("row", columns)
    check_names(shown, first.columns, names, columns)
    steps = _by_number(shown, find, number)
    if any(number in _wanted(words) for _, _, words in steps):
        columns[number] = [*range(len(rows))]
    out: dict[str, Any] = {
        "data": native(columns),
        "row_labels": lead[label],
        "indent": lead[INDENT],
        "pages": [*pages[0].values],
        "sections": inside,
        "labels": {n: labels.get(n, "") for n in aside if n in (*labels, variable)},
        "numbers": [_numbers(page.board, row, names) for page, row in rows],
        "own_decimals": [_own_decimals(page.board, row, names) for page, row in rows],
        "lines": [row.line for _, row in rows],
        "own_steps": own,
        "row_values": {
            n: missing(n) for n in (*aside, *other) if n not in (PART, variable)
        },
        "find_rows": find,
        "decimal_mark": mark,
        "stat_labels": stat_labels,
        "theme_decimals": [*theme_decimals],
        "steps": _without_unused(steps, columns, own),
    }
    if beside:
        out["stat_column"] = stat
    # The report prints the words of .no_data() there, on a page or in a section.
    if empty := [i for i, (_, row) in enumerate(rows) if row.kind == NOTHING]:
        out["empty_rows"] = empty
    if wide := [i for i, (_, row) in enumerate(rows) if _is_wide(row)]:
        out["wide_rows"] = wide
    gaps = {i: row.gap for i, (_, row) in enumerate(rows) if row.gap is not None}
    if gaps:
        out["empty_lines"] = gaps
    if sizes := _sizes(pages, rows, names, inside):
        out["section_cells"] = sizes
    if any(n is not None for own in sized.values() for n in own):
        out["row_n"] = sized
    return out


def _is_wide(row: Row) -> bool:
    """A line without numbers. It goes over the columns, as the name of a section."""
    named = row.kind in ("heading", "outer", "block")
    return named and not row.stat and not any(row.cells.values())


# ---- the values beside their variable


def _beside(
    rows: Sequence[tuple[Page, Row]], sections: Sequence[str], variable: str
) -> tuple[list[tuple[Page, Row]], dict[int, list[int]]]:
    """Each row knows its variable, and a name stands on the line of its first value.

    Also gives the places of each row as it was, for ``rows="Sex"``.
    """
    out: list[tuple[Page, Row]] = []
    places: dict[int, list[int]] = {}
    name, head, blocks = "", None, 0
    for i, (page, row) in enumerate(rows):
        if _indent(row, sections) == 0:
            # Two blocks of one name stay two blocks: a space at the end parts them.
            name = f"{row.label} " if out and row.label == name else row.label
            head, blocks = row, blocks + 1
            last = i + 1 == len(rows) or rows[i + 1][0] is not page
            if (
                not last
                and _indent(rows[i + 1][1], sections)
                and not _meets(row, rows[i + 1][1])
            ):
                places[id(row)] = []
                continue
            new = replace(row, label="")
        else:
            assert head is not None
            places[id(head)].append(len(out))
            new = row
            if places[id(head)] == [len(out)]:  # the line of the first value
                new = replace(
                    row, cells={**row.cells, **head.cells},
                    numbers={**row.numbers, **head.numbers}, gap=head.gap,
                    stat=row.stat or head.stat,
                )  # fmt: skip
        places.setdefault(id(row), []).append(len(out))
        out.append((page, replace(new, at={**row.at, variable: name})))
    if blocks == len(out):
        raise InputError(
            "level_labels(): own_column=True has nothing to put there, because no "
            "variable has several rows. Leave this step out."
        )
    return out, places


def _meets(head: Row, first: Row) -> bool:
    """Have both numbers in one column, as a class and its first term?"""
    return any(head.cells[key] and first.cells.get(key) for key in head.cells)


def _for_two_columns(
    steps: Sequence[Step], variable: str, sections: Sequence[str]
) -> list[Step]:
    """The first column holds the variables, and is no section for the user."""
    out: list[Step] = []
    for name, args, words in steps:
        if name == "row_labels":
            out.append(("cells", (), {"columns": variable, **words}))
            continue
        if name == "column_labels" and "row_labels" in words:
            if rest := {k: v for k, v in words.items() if k != "row_labels"}:
                out.append((name, args, rest))
            out.append((name, ({variable: words["row_labels"]},), {}))
            continue
        if name == "section_labels" and "own_column" in words:
            own = [*_in_own_column(words["own_column"], sections), variable]
            words = {**words, "own_column": own}
        elif name == "section_labels" and sections:
            n = {k: v for k, v in words.items() if k in ("n", "n_text")}
            if n:  # N is for all sections.
                out.append((name, args, n))
                words = {k: v for k, v in words.items() if k not in n}
                if not words:
                    continue
            if "sections" not in words:
                words = {**words, "sections": [*sections]}
        out.append((name, args, words))
    return out


# ---- columns


def _names(columns: Sequence[Column], taken: Sequence[str]) -> list[str]:
    """``"Drug > Grade 1"``: the name by which a user can call a column."""
    out: list[str] = []
    for one in columns:
        out.append(_free(name_of(one) or EVERYBODY, [*out, *taken]))
    return out


def _free(name: str, taken: Iterable[str]) -> str:
    used = {*taken}
    while name in used:
        name = f"{name}_"
    return name


def _headings(
    names: Sequence[str], columns: Sequence[Column], cell: str, n_text: str, over: str,
    say: Say,
) -> dict[str, Any]:  # fmt: skip
    """``{"Drug": {"Drug > Grade 1": "Grade 1"}}``: headings above headings.

    ``over``: a heading above all columns with values.
    """
    out: dict[str, Any] = {}
    models = all(one.role == "effect" for one in columns)
    for name, one in zip(names, columns, strict=True):
        path = one.path or (*one.spanners, one.label)
        here = out
        if one.size is not None and len(path) > 1 and not path[0]:
            path = (n_text.replace("{n}", str(one.size[0])), *path[1:])
        # A p-value stands beside them. In a table of models all columns are values.
        beside = not models and one.role not in ("group", "whole")
        above = ["" if beside else over, *path[:-1]]
        for text in filter(None, above):
            here = here.setdefault(say(text), {})
        # Below N stands what the cells hold, and N stands at the last heading.
        own = one.size is None or one.size[1] < len(path) - 1
        own = own and one.role == "group"  # not the column of the 100 %
        here[name] = say("\n".join(filter(None, (path[-1], cell if own else ""))))
    return out


# ---- rows


def _in_order(
    sections: Sequence[Sequence[str]], rows: Sequence[tuple[Page, Row]]
) -> list[str]:
    """The columns of the sections of all parts, the outer ones first."""
    out = [PART] if any(PART in row.at for _, row in rows) else []
    for own in sorted(sections, key=len, reverse=True):
        out += [name for name in own if name not in out]
    return out


def _indent(row: Row, sections: Sequence[str]) -> int:
    """The report indents the rows below the headings of its sections itself."""
    return max(0, row.indent - sum(name in row.at for name in sections))


def _sizes(
    pages: Sequence[Page], rows: Sequence[tuple[Page, Row]], names: Sequence[str],
    sections: Sequence[str],
) -> dict[str, dict[str, list[str | int]]]:  # fmt: skip
    """The N of a section, for each row below it: in its columns, or behind its name."""
    found: dict[tuple[int, str, tuple[tuple[str, str], ...]], Row] = {}
    for page in pages:
        for row in page.board.rows:
            if row.section and row.cells:
                found[id(page), row.section, tuple(row.at.items())] = row
    out: dict[str, dict[str, list[str | int]]] = {}
    for section in dict.fromkeys(key[1] for key in found):
        upto = sections.index(section) + 1
        cells: dict[str, list[str | int]] = {name: [] for name in (*names, section)}
        for page, row in rows:
            at = tuple((k, v) for k, v in row.at.items() if k in sections[:upto])
            head = found.get((id(page), section, at))
            behind = _size_behind(page, head) if head else None
            cells[section].append("" if behind is None else behind)
            own = head.cells if head and behind is None else {}
            for name, column in zip(names, page.board.columns, strict=True):
                one = own.get(column.key, "")
                cells[name].append(one.n if isinstance(one, Size) else one)
        out[section] = cells
    return out


def _size_behind(page: Page, row: Row) -> int | None:
    """The N of a row, if it is that of all columns.

    "(N=5)" below "Hour 0" would read as if five subjects had a value there.
    """
    if row.kind != "block" or row.line != "N" or len(row.cells) != 1:
        return None
    several = sum(c.role in ("group", "whole") for c in page.board.columns) > 1
    only = next(iter(row.cells.values()))
    return only.n if several and isinstance(only, Size) else None


def _numbers(board: Board, row: Row, names: Sequence[str]) -> dict[str, dict[str, Any]]:
    """The numbers behind each cell, not rounded: ``when={"percent": ">=20"}``."""
    out: dict[str, dict[str, Any]] = {}
    for name, column in zip(names, board.columns, strict=True):
        if (at := row.numbers.get(column.key)) is not None:
            own = board.numbers[slice(*at)]
            out[name] = {str(one["statistic"]): one["value"] for one in own}
    return out


def _own_decimals(
    board: Board, row: Row, names: Sequence[str]
) -> dict[str, list[str]]:
    """The statistics whose decimals the table says. A theme leaves them."""
    out: dict[str, list[str]] = {}
    for name, column in zip(names, board.columns, strict=True):
        its = board.numbers[slice(*row.numbers.get(column.key, (0, 0)))]
        if said := [str(x["statistic"]) for x in its if x.get("own_decimals")]:
            out[name] = said
    return out


# ---- steps


def _own_n(column: Column) -> bool:
    """Does N stand below a heading? Else the heading is N itself."""
    return column.size is not None and (len(column.path) == 1 or bool(column.path[0]))


def _heading_of(
    column: Column, called: Mapping[str, str], over: str
) -> tuple[str, ...]:
    """The heading with N, with those above it. One without a text goes by its name."""
    upto = column.path[: (column.size or (0, 0))[1] + 1]
    return (*filter(None, [over]), *upto) if any(upto) else (called[column.key],)


def _steps(
    pages: Sequence[Page], names: Sequence[str], lead: Mapping[str, str],
    in_columns: Collection[str], n_text: str, over: str, say: Say, cell: str,
) -> list[Step]:  # fmt: skip
    """``cell``: what stands below N, such as "n (%)"."""
    first = pages[0].board
    headings = _headings(names, first.columns, cell, n_text, over, say)
    called = {c.key: n for n, c in zip(names, first.columns, strict=True)}
    sized = [called[c.key] for c in first.columns if _own_n(c)]
    out: list[Step] = [("column_labels", (headings,), {})]
    n: dict[Any, int] = {
        tuple(page.values.values()): page.size
        for page in pages
        if page.size is not None
    }
    if n:
        out.append(("column_labels", (), {"n": n, "n_text": first.count_text}))
    n = {
        (*page.values.values(), *_heading_of(column, called, over)): column.size[0]
        for page in pages
        for column in page.board.columns
        if _own_n(column) and column.size is not None
    }
    if n:
        at_leaf = any(c.size and c.size[1] == len(c.path) - 1 for c in first.columns)
        text = "\n".join(filter(None, (first.count_text, cell if at_leaf else "")))
        out.append(("column_labels", (), {"columns": sized, "n": n, "n_text": text}))
    if stub := pages[0].stub.without(over).text(in_columns):
        out.append(("column_labels", (), {"row_labels": stub}))
    if any(row.kind == "block" and row.cells and not row.section
           for page in pages for row in page.board.rows):  # fmt: skip
        out.append(("cells", (), {"rows": {lead[KIND]: "size"}, "columns": [*names],
                                  "align": "center"}))  # fmt: skip
    if notes := _notes(pages):
        printed = (say(one) if isinstance(one, str) else one for one in notes)
        out.append(("add_footnote", tuple(printed), {}))
    return out


def _with_groups(
    own: Sequence[Step], given: Mapping[str, str], columns: Sequence[Column]
) -> list[Step]:
    """The notes say "Unadjusted" too, if the user calls "Crude" so."""
    there = {one for column in columns for one in column.spanners}
    new = {x: given[x] for x in ESTIMATES.values() if x in given and x in there}
    if not new:
        return [*own]
    either = re.compile(rf"\b({'|'.join(new)})\b")
    return [
        (name, tuple(either.sub(lambda x: new[x[0]], one) if isinstance(one, str)
                     else one for one in args), words)
        if name == "add_footnote" else (name, args, words)
        for name, args, words in own
    ]  # fmt: skip


def _in_columns(shown: Sequence[Step], sections: Sequence[str]) -> set[str]:
    """The sections whose names the user puts into a column. The last step counts."""
    said = [words["own_column"] for name, _, words in shown
            if name == "section_labels" and "own_column" in words]  # fmt: skip
    return {*_in_own_column(said[-1], sections)} if said else set()


def _in_own_column(said: Any, sections: Sequence[str]) -> Sequence[str]:
    """``True``, ``False``, a name or a list, as a list of sections."""
    if isinstance(said, bool):
        return sections if said else []
    return [said] if isinstance(said, str) else said


def _without_folded(
    shown: Sequence[Step], sections: Sequence[Sequence[str]], inside: Sequence[str]
) -> list[Step]:
    """``.section_labels(own_column=True)`` without names that have a column already.

    A visit with one row stands beside its numbers, so it is no section of the report.
    """
    folded = {name for own in sections for name in own if name not in inside}
    out: list[Step] = []
    for name, args, words in shown:
        if folded and name == "section_labels" and "own_column" in words:
            said = words["own_column"]
            if not isinstance(said, bool):
                left = [x for x in _in_own_column(said, ()) if x not in folded]
                words = {**words, "own_column": left}
            if not inside:
                words = {k: v for k, v in words.items() if k != "own_column"}
            if not words:
                continue
        out.append((name, args, words))
    return out


def _notes(pages: Sequence[Page]) -> list[str | dict[str, str]]:
    """The notes of all pages, each once, and the short forms with their meaning."""
    short: dict[str, str] = {}
    notes: dict[str, list[str]] = {}
    for page in pages:
        for note in page.board.notes:
            notes.setdefault(note, []).append(page.label() or "")
        short |= page.board.short
    out = [_of_pages(note, at, len(pages)) for note, at in notes.items()]
    return [*out, *([short] if short else [])]


def _of_pages(note: str, at: Sequence[str], pages: int) -> str:
    """A note stands on all pages, so it says for which of them it holds."""
    if len(at) == pages:
        return note
    where = listed(at if len(at) < 4 else [*at[:2], f"{len(at) - 2} more pages"])
    return f"{note.removesuffix('.')} ({where})."


# ---- the steps of the user


class _Rows:
    """The rows that a name in ``rows=`` means, as their places in the data frame."""

    def __init__(
        self, rows: Sequence[tuple[Page, Row]], at: Mapping[int, Sequence[int]],
        sections: Sequence[str], pages: Sequence[tuple[Sequence[str], Board]],
    ) -> None:  # fmt: skip
        """``at``: the places of each row of the pages, by its ``id()``."""
        self.pages, self.at = pages, at
        self.printed: dict[str, list[int]] = {}
        for i, (_, row) in enumerate(rows):
            self.printed.setdefault(row.label.strip().lower(), []).append(i)
        for section in sections:
            below: dict[str, list[int]] = {}
            for i, (_, row) in enumerate(rows):
                below.setdefault(row.at.get(section, "").strip().lower(), []).append(i)
            self.printed = {**below, **self.printed}

    def __call__(self, name: str) -> list[int]:
        if found := self.printed.get(name.strip().lower()):
            return found
        rows = rows_called(self.pages, name.strip(), lambda row: id(row) in self.at)
        return [i for _, _, row in rows for i in self.at[id(row)]]


def _wanted(words: Mapping[str, Any]) -> Any:
    return words.get("rows") or ()


def _by_number(shown: Sequence[Step], find: _Rows, number: str) -> list[Step]:
    """``rows=`` with a name that ``.explain()`` knows, but no row prints.

    The report knows a row by its printed text, "Any event, n (%)". The other names of
    it become a condition on a column with the numbers of the rows.
    """
    changes = [w.get("changes", {}) for name, _, w in shown if name == "texts"]
    before = {new: old for one in changes for old, new in one.items()}
    out = []
    for step, args, words in shown:
        wanted = _wanted(words)
        names = [wanted] if isinstance(wanted, str) else wanted
        if not isinstance(names, Mapping) and not all(
            not isinstance(x, str) or x.strip().lower() in find.printed or x in before
            for x in names
        ):
            hits = {x: find(x) or find(before.get(x, x)) for x in names}
            unknown = [x for x, rows in hits.items() if not rows]  # the report says so
            rows = {number: sorted({i for own in hits.values() for i in own})}
            words = {**words, "rows": unknown or rows}
        out.append((step, args, words))
    return out


def _with_our_words(shown: Sequence[Step], say: Say) -> list[Step]:
    """``.texts({"P2.5, P97.5": ...})`` also if this prints as "P2,5; P97,5"."""
    return [
        (name, args, {**words, "changes": {say(k): v for k, v in new.items()}})
        if name == "texts" and (new := words.get("changes"))
        else (name, args, words)
        for name, args, words in shown
    ]


def _texts_in(value: Any) -> Iterable[str]:
    """All texts in the words of a step."""
    if isinstance(value, str):
        yield value.strip()
    elif isinstance(value, Mapping):
        for old, new in value.items():
            yield from (*_texts_in(old), *_texts_in(new))
    elif isinstance(value, list | tuple):
        for one in value:
            yield from _texts_in(one)


def _without_unused(
    shown: Sequence[Step], columns: Mapping[str, Sequence[Any]], own: Sequence[Step]
) -> list[Step]:
    """``.texts()`` without words of ours that this table does not have.

    The same house style is for many tables, and not each of them has an "NE".
    """
    if not any(name == "texts" for name, _, _ in shown):
        return [*shown]
    there = {*_texts_in([*columns.values()])}
    for name, args, words in own:
        if name == "add_footnote":  # without the short forms and their meaning
            args = tuple(one for one in args if isinstance(one, str))
        there |= {*_texts_in([args, words])}
    out: list[Step] = []
    for name, args, words in shown:
        if name != "texts":
            there |= {*_texts_in([args, words])}
            out.append((name, args, words))
            continue
        kept = {
            old: new for old, new in words.get("changes", {}).items()
            if old in there or old.strip() not in OUR_WORDS
        }  # fmt: skip
        there |= {*_texts_in([*kept.values()])}
        rest = {word: one for word, one in words.items() if word != "changes"}
        if kept or rest:
            more = {"changes": kept} if kept else {}
            out.append((name, args, {**rest, **more}))
    return out
