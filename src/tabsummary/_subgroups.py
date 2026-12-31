"""``.subgroups()``: the effect in every part of the subjects."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from scipy import stats

from ._adjust import Units, columns_of, units_of
from ._adjust import fit as fit_model
from ._board import Board, Column, Have, Row
from ._compare import (
    MEASURES,
    NAN,
    Measure,
    Plan,
    Source,
    _column,
    _effect,
    _label_of,
    _name,
    _pattern,
    _test,
    _wanted,
    name_in_note,
    put_column,
)
from ._errors import InputError
from ._groups import Group, levels_of, many
from ._words import STARS, read_all
from .stat._answer import Answer

ALL = "All subjects"
MANY = 20


@dataclass(frozen=True)
class Part:
    """One line: a part of the subjects."""

    column: str | None
    level: str | None
    label: str
    source: Source


def subgroups(
    ask: Any,
    board: Board,
    plans: Sequence[Plan],
    options: Mapping[str, Any],
    tested: tuple[Plan, Any] | None = None,
) -> None:
    """Replace the rows of the table by one line for each part."""
    if len(plans) != 1:
        raise InputError(
            ".subgroups() belongs behind one .compare(), for example "
            '.compare("Placebo", "odds ratio (ci)").subgroups(["sex"]).'
        )
    plan = plans[0]
    if any(STARS in str(text) for text in plan.texts):
        raise InputError(
            f".subgroups(): leave {STARS} out of .compare() and write "
            ".p_values(stars=True) behind it."
        )
    if plan.way.model is not None:
        raise InputError(".subgroups() works for one visit, and not with ts.mmrm().")
    said = options["columns"]
    names = [said] if isinstance(said, str) else [*said]
    own = dict(said) if isinstance(said, Mapping) else {}
    for name, text in own.items():
        if not isinstance(text, str):
            raise InputError(
                f".subgroups(): the text of {name!r} is a text, not {text!r}. For its "
                "values write levels= in the table."
            )
    if not names or len(set(names)) < len(names):
        raise InputError('.subgroups(): name each column once: ["sex", "age_group"].')
    if group := next((n for n in names if n in ask.people.by), None):
        raise InputError(
            f".subgroups(): {group!r} is the column of the groups that are compared. "
            "Name another column."
        )
    source = _the_line(ask, board, plan)
    groups = _groups(ask, plan)
    whole = units_of(ask, source, groups)
    lines: list[tuple[str | None, list[Part]]] = [
        (None, [Part(None, None, ALL, _only(ask, source, None, None, ""))])
    ]
    notes = []
    for name in names:
        parts, gone = _parts(ask, source, whole, name)
        lines.append((name, parts))
        if gone:
            one = many(gone, "subject")
            text = own.get(name, _label_of(ask, name))
            notes.append(f"{text}: missing in {one}.")

    fresh = ask.board(board.look)
    board.rows, board.numbers, board.notes = [], [], fresh.notes
    board.tables.pop("comparisons", None)
    # A line of `ts.counts` is about its event, not about the column of the events
    event = source.level if not source.label else None
    board.stub = event or _name(ask, source)
    cells = {"share": "n/N (%)", "survival": "events/n"}.get(source.kind, "n")
    board.columns = [
        Column(g.key, f"{g.names[-1]}\n{cells}", g.names[:-1], None, g) for g in groups
    ]
    _fill(ask, board, plan, lines, groups, cells, tested, own)
    if options["interaction"]:
        _interactions(ask, board, plan, lines[1:], source)
    for text in notes:
        board.note(text)
    written = [c for r in board.rows for c in r.cells.values()]
    board.note_no_value(written)


def _the_line(ask: Any, board: Board, plan: Plan) -> Source:
    """The one thing that the table compares."""
    found: dict[Any, Source] = {}
    for row in board.rows:
        source: Source | None = row.source
        if source is None or source.kind not in MEASURES or not _wanted(plan, source):
            continue
        if row.kind == "heading" and source.kind != "survival":
            continue
        _, name, _ = _pattern(plan.texts[0], source.kind, source.names)
        measure = MEASURES[source.kind].get(name)
        if measure is None or (measure.beside and measure.beside not in source.names):
            continue
        found.setdefault((source.column, source.within, source.level), source)
    if len(found) != 1:
        have = ", ".join(
            str(s.level or s.within or _name(ask, s)) for s in [*found.values()][:3]
        ) + (", ..." if len(found) > 3 else "")
        raise InputError(
            f".subgroups() needs a table that compares one line, and this one has "
            f"{len(found)}{f' ({have})' if have else ''}. Make a table of one "
            'number, or of one yes or no: flags={"Died": {"died": 1}}.'
        )
    return next(iter(found.values()))


def _groups(ask: Any, plan: Plan) -> list[Group]:
    keys = {g.key for pair in plan.pairs for g in pair}
    return [g for g in ask.groups if g.key in keys]


def _parts(ask: Any, source: Source, whole: Units, name: str) -> tuple[list[Part], int]:
    """A line for each value of the column, and how many have none."""
    values = whole.column(name, ".subgroups()", category=True)
    present = {v for v in values if v is not None}
    data = ask.data
    if (
        whole.rows is None and name in ask.people.table.names
    ) or name not in data.names:
        data = ask.people.table
    order = [one.label for one in levels_of(data, name, ask.levels)]
    shown = [x for x in order if x in present]
    if len(shown) > MANY:
        raise InputError(
            f".subgroups(): {name} has {len(shown)} different values. Join them with "
            f'levels={{"{name}": {{"<65": "<65", "65 or older": ">=65"}}}}.'
        )
    parts = []
    for level in shown:
        own = _only(ask, source, name, level, f"{name}={level}")
        parts.append(Part(name, level, level, own))
    empty = np.array([v is None for v in values], bool)
    return parts, len(np.unique(whole.subject[empty]))


def _only(
    ask: Any, source: Source, name: str | None, level: str | None, text: str
) -> Source:
    """The same source with a part of the subjects."""

    def units(groups: Sequence[Group]) -> Units:
        found = units_of(ask, source, groups)
        if name is None:
            return found
        values = found.column(name, ".subgroups()", category=True)
        return found.only(np.array([v == level for v in values], bool))

    def of(g: Group) -> Any:
        mine = units([g])
        if source.kind == "share":
            return int(mine.y.sum()), len(mine.y)
        if source.kind == "survival":
            return source.time[mine.rows], mine.y
        return mine.y

    within = ", ".join(t for t in (source.within, text) if t)
    return replace(source, of=of, units=units, within=within)


def _without(plan: Plan, column: str | None) -> Plan:
    """Inside the women, sex explains nothing."""
    if column is None:
        return plan
    way = plan.way
    strata = tuple(s for s in way.strata if s != column)
    rest = dict.fromkeys(_rest(a, column) for a in way.adjust)
    adjust = tuple(filter(None, rest))
    return replace(plan, way=replace(way, strata=strata, adjust=adjust))


def _rest(term: str, column: str) -> str:
    """What stays of ``"SEX*AGE"`` inside the women: ``"AGE"``."""
    sign = "*" if "*" in term else ":"
    return sign.join(c for c in columns_of(term) if c != column)


def _fill(
    ask: Any, board: Board, plan: Plan, lines: Sequence[tuple[str | None, list[Part]]],
    groups: Sequence[Group], cells: str, tested: tuple[Plan, Any] | None,
    texts: Mapping[str, str],
) -> None:  # fmt: skip
    rows: list[dict[str, Any]] = []
    pattern = read_all(cells, "percent")[0]
    where: dict[tuple[int, int, str], Column] = {}
    for name, parts in lines:
        if name is not None:
            heading = texts.get(name, _label_of(ask, name))
            board.rows.append(Row(heading, {}, 0, "heading", name))
        for part in parts:
            notes = [*board.notes]
            row = Row(part.label, {}, int(name is not None), "value", name or ALL)
            board.rows.append(row)
            row.source = part.source
            inside = {g.key: _have(part.source, g, plan) for g in groups}
            for g in groups:
                row.cells[g.key] = board.write(
                    pattern, inside[g.key], part.source.behind, table="subgroups",
                    column=part.source.column, level=part.level,
                    within=part.source.within, group=g.key,
                )  # fmt: skip
            inner = _without(plan, name)
            for i, (g, ref) in enumerate(plan.pairs):
                for k, text in enumerate(plan.texts):
                    before = len(board.tables.get("comparisons", {"rows": []})["rows"])
                    cell, measure = _cell(ask, board, row, g, ref, text, inner, name)
                    if (i, k, "effect") not in where:
                        names = {measure.name: measure}
                        column = _column(board, g, ref, names, text, plan)
                        where[i, k, "effect"] = column
                        put_column(board, column)
                    row.cells[where[i, k, "effect"].key] = cell
                    made = board.tables["comparisons"]["rows"][before:]
                    line = made[0] if made else {}
                    rows.append(
                        _line(part, name, g, ref, inside, measure.name) | _numbers(line)
                    )
                if tested is not None:
                    _p(ask, board, row, part, name, g, ref, i, tested, where)
            if name is not None:
                board.notes = notes  # the line of all subjects has said it
    board.tables["subgroups"] = {
        "what": "The effect in each part, for a forest plot", "rows": rows,
    }  # fmt: skip


def _have(source: Source, g: Group, plan: Plan) -> Have:
    from ._summary import share_of

    found = source.of(g)
    if source.kind == "share":
        n, out_of = found
        return share_of(n, out_of, plan.way.confidence)
    if source.kind == "survival":
        return Have({"events": int(found[1].sum()), "n": len(found[1])})
    return Have({"n": len(found)})


def _cell(
    ask: Any, board: Board, row: Row, g: Group, ref: Group, text: str | None,
    plan: Plan, name: str | None,
) -> tuple[str, Measure]:  # fmt: skip
    """The effect. What has no answer in a small part does not stop the table."""
    try:
        found = _effect(ask, board, row, g, ref, text, plan)
    except InputError:
        if name is None:
            raise  # wrong for everybody: say it
        found = None
    if found is None:
        kind = row.source.kind
        _, word, _ = _pattern(text, kind, row.source.names)
        return board.look.no_value, MEASURES[kind][word]
    return found


def _line(
    part: Part, name: str | None, g: Group, ref: Group, inside: Mapping[str, Have],
    measure: str,
) -> dict[str, Any]:  # fmt: skip
    def count(key: str, word: str) -> int | None:
        have = inside[key]
        if word == "events":
            return have.values.get("events", have.count)
        return have.out_of if have.out_of is not None else have.values["n"]

    return {
        "label": part.label, "column": name, "level": part.level, "group": g.key,
        "reference": ref.key, "measure": measure,
        "n_group": count(g.key, "n"), "events_group": count(g.key, "events"),
        "n_reference": count(ref.key, "n"),
        "events_reference": count(ref.key, "events"),
    }  # fmt: skip


def _numbers(line: Mapping[str, Any]) -> dict[str, Any]:
    names = ("estimate", "conf_low", "conf_high", "p_value", "conf_method")
    return {n: line.get(n) for n in names} | {"p_interaction": None}


def _p(
    ask: Any, board: Board, row: Row, part: Part, name: str | None, g: Group,
    ref: Group, i: int, tested: tuple[Plan, Any], where: dict[Any, Column],
) -> None:  # fmt: skip
    plan, tests = tested
    try:
        found = _test(ask, part.source, [g, ref], ref, tests, _without(plan, name))
    except InputError:
        if name is None:
            raise
        found = Answer("test", p_value=NAN)
    assert found is not None  # every kind of line that .compare() knows has a test
    if (i, 0, "p") not in where:
        above = where[i, 0, "effect"].spanners
        where[i, 0, "p"] = Column(f"p, {g.key} and {ref.key}", "p", above, role="p")
        last = max(
            i for i, c in enumerate(board.columns) if c.group is g and c.ref is ref
        )
        board.columns.insert(last + 1, where[i, 0, "p"])
    have = Have({"p": found.p_value}, methods={"p": found.method or ""})
    row.cells[where[i, 0, "p"].key] = board.write(
        board.p_cell, have, part.source.behind, table="p_values",
        column=part.source.column, level=part.level, within=part.source.within,
        group=g.key, versus=ref.key,
    )  # fmt: skip
    if name is None:
        board.note(f"p-value: {board.ours(name_in_note(found.method or ''))}.")


# ---- does the effect depend on the part?


def _interactions(
    ask: Any, board: Board, plan: Plan,
    lines: Sequence[tuple[str | None, list[Part]]], source: Source,
) -> None:  # fmt: skip
    first = _effect_measure(plan, source)
    several = len(plan.pairs) > 1
    how = ""
    for g, ref in plan.pairs:
        key = f"p for interaction, {g.key} and {ref.key}"
        label = "p for\ninteraction"
        if several:
            label = f"{g.names[-1]}\n{label}"
        put_column(board, Column(key, label, g.names[:-1], None, g, "p", ref))
        for name, parts in lines:
            assert name is not None
            found = _interaction(ask, source, g, ref, plan, name, parts, first)
            how = found.method or how
            heading = next(
                r for r in board.rows if r.block == name and r.kind == "heading"
            )
            have = Have({"p": found.p_value}, methods={"p": found.method or ""})
            heading.cells[key] = board.write(
                board.p_cell, have, source.behind, table="interaction",
                column=name, group=g.key, versus=ref.key,
            )  # fmt: skip
            for line in board.tables["subgroups"]["rows"]:
                mine = (line["column"], line["group"], line["reference"])
                if mine == (name, g.key, ref.key) and line["measure"] == first:
                    line["p_interaction"] = found.p_value
    both = ", based on the two compared groups" if len(ask.groups) > 2 else ""
    board.note(f"p for interaction: {how}{both}.")


def _effect_measure(plan: Plan, source: Source) -> str:
    _, name, _ = _pattern(plan.texts[0], source.kind, source.names)
    if source.kind == "share" and plan.modelled and plan.texts[0] is None:
        return "odds ratio"
    return name


def _interaction(
    ask: Any, source: Source, g: Group, ref: Group, plan: Plan, name: str,
    parts: Sequence[Part], measure: str,
) -> Answer:  # fmt: skip
    if source.kind == "share" and measure in ("difference", "risk ratio"):
        if plan.way.strata:
            raise InputError(
                f".subgroups(interaction=True): with strata= write 'odds ratio (ci)' "
                f"instead of {measure!r}."
            )
        return _spread(g, ref, parts, measure)
    if measure not in ("difference", "mean ratio", "odds ratio", "hazard ratio"):
        raise InputError(f".subgroups(interaction=True) does not know {measure!r}.")
    own = _without(plan, name).way
    by = ask.people.by[0]
    terms = [
        a if name in (c := columns_of(a)) and len(c) > 1 and by not in c
        else _rest(a, name)
        for a in plan.way.adjust
    ]  # fmt: skip
    adjust = tuple(filter(None, dict.fromkeys([*terms, f"{by}*{name}"])))
    way = replace(own, adjust=adjust, classes=(name,))
    known = _only(ask, source, None, None, f"with {name}")
    try:
        found = fit_model(ask, known, [g, ref], ref, way, measure == "mean ratio")
    except InputError as error:
        return Answer("test", p_value=NAN, method=str(error).rstrip("."))
    pair = {by, name}
    test = next(t for t in found.tests if set(columns_of(t.column)) == pair)
    kind = {"numbers": "linear", "share": "logistic", "survival": "Cox"}[source.kind]
    return Answer(
        "test", statistic=test.statistic, df=test.df, df2=test.df2,
        p_value=test.p_value, method=f"{test.method}, {kind} model",
    )  # fmt: skip


def _spread(g: Group, ref: Group, parts: Sequence[Part], measure: str) -> Answer:
    """Are the effects of the parts further apart than chance? Cochran's Q."""
    effects, weights = [], []
    for part in parts:
        (a, n), (c, m) = part.source.of(g), part.source.of(ref)
        if not n or not m:
            continue
        if measure == "difference":
            effect = a / n - c / m
            variance = a * (n - a) / n**3 + c * (m - c) / m**3
        elif a and c:
            effect = float(np.log(a / n) - np.log(c / m))
            variance = 1 / a - 1 / n + 1 / c - 1 / m
        else:
            continue
        if variance > 0:
            effects.append(effect)
            weights.append(1 / variance)
    name = "chi-square test of homogeneity, inverse-variance weights"
    if len(effects) < 2:
        return Answer("test", p_value=NAN, method=name)
    e, w = np.array(effects), np.array(weights)
    q = float((w * (e - (w * e).sum() / w.sum()) ** 2).sum())
    p = float(stats.chi2.sf(q, len(e) - 1))
    return Answer("test", statistic=q, df=len(e) - 1, p_value=p, method=name)
