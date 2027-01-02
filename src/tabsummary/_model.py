"""A regression model of ``.add_model()``: fitted by ``ts.stat``, and its rows.

Here the words of the step become the variables that a model needs, and its answer
becomes the lines of the table. `_add_model.py` checks the words and writes the cells.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np

from . import _print
from ._ask import Ask
from ._board import Have
from ._data import Data, Found, Mask, same_value
from ._errors import InputError, warn
from ._groups import Level, People, levels_of, many, unnamed
from ._names import in_text
from .stat._answer import AS_NUMBER

Term = tuple[str, ...]


# ---- the kinds


@dataclass(frozen=True)
class About:
    """What a kind needs, and how its numbers are called."""

    needs: tuple[str, ...]
    measure: str
    mean: str = "Adjusted mean"
    has_means: bool = True


KINDS: dict[str, About] = {
    "logistic": About(("event",), "odds ratio", mean="Adjusted %"),
    "cox": About(("time", "event"), "hazard ratio", has_means=False),
    "linear": About(("value",), "difference"),
    "mmrm": About(("value", "time", "id"), "difference"),
    "ordinal": About(("value",), "odds ratio", has_means=False),
    "poisson": About(("value",), "rate ratio", "Adjusted rate"),
    "negative binomial": About(("value",), "rate ratio", "Adjusted rate"),
}
LOGARITHMS = About(("value",), "mean ratio", mean="Adjusted geometric mean")
"""A linear model with ``log=True``."""
OUTCOME = ("value", "event", "time")
"""Words that fit some kinds only."""


def about_of(kind: str, ratios: bool) -> About:
    """``ratios``: does a linear model show ratios, because it is one of logarithms?"""
    return LOGARITHMS if kind == "linear" and ratios else KINDS[kind]


def _with_subjects(
    data: Data, subject: Any, people: People, names: list[str], levels: Any
) -> tuple[Data, dict[str, Any]]:
    """The variables that only the subjects have, and the order of their values."""
    table, order = people.table, dict(levels)
    new = [n for n in names if n in table.names and n not in data.names]
    if not new:
        return data, order
    first = np.zeros(people.count, int)
    first[people.subject[::-1]] = np.arange(table.count)[::-1]
    at = first[subject]
    columns = []
    for name in new:
        values = table.values(name)
        here = [values[i] for i in at]
        columns.append(
            nw.new_series(name, here, backend=nw.get_native_namespace(data.frame))
        )
        by_value = table.is_number(name) or table.is_date(name)
        if name not in order and (table.is_category(name) or not by_value):
            shown = [one for one in levels_of(table, name) if one.mask[at].any()]
            kinds = table.codes(name)[1]
            order[name] = {
                one.label: Found(
                    v for v, hit in zip(kinds, one.hits, strict=False) if hit
                )
                for one in shown
            }
    frame = data.frame.with_columns(*columns)
    return Data(frame.to_native(), {**table.labels, **data.labels}), order


def _parts(term: str) -> Term:
    return tuple(p.strip() for p in re.split(r"[*:]", term))


# ---- read the question


@dataclass
class Read:
    """The words of the call, checked, and the variables as the model needs them."""

    kind: str
    options: dict[str, Any]
    about: About
    predictors: list[str]
    labels: dict[str, str]
    """How variables, and whole interactions, print."""
    columns: dict[str, Any]
    """What the model gets: a text for each level, or the numbers."""
    levels: dict[str, list[str]]
    reference: dict[str, str]
    outcome: list[Any] = field(default_factory=list)
    """What the function gets first: the value, or the event, or time and event."""
    words: dict[str, Any] = field(default_factory=dict)
    """``strata``, ``exposure``, ``order``."""
    visit: str | None = None
    id: str | None = None
    row: str = "subject"
    """What a row of the data is, for the notes."""
    empty_cells: dict[str, int] = field(default_factory=dict)
    """How many rows have no value, by the name that prints."""
    notes: list[str] = field(default_factory=list)
    masks: dict[tuple[str, str], Mask] = field(default_factory=dict)
    outcome_label: str = ""
    per: Mapping[str, float] = field(default_factory=dict)
    """The increase that the estimate of a number belongs to, if it is not 1."""

    def label(self, name: str) -> str:
        return self.labels.get(name) or name

    @property
    def row_labels(self) -> dict[str, str]:
        """The names of the rows: ``"Age (years), per 10"``."""
        return {**self.labels, **{
            name: _with_increase(self.label(name), amount)
            for name, amount in self.per.items()
        }}  # fmt: skip


def in_digits(amount: float) -> str:
    """``"10"`` for 10 and 10.0, ``"0.5"`` for a half."""
    return str(int(amount)) if float(amount).is_integer() else repr(float(amount))


def _with_increase(label: str, amount: float) -> str:
    """A label that says it already, ``"Age, per 10 years"``, stays as it is."""
    text = f"per {in_digits(amount)}"
    said = re.search(rf"\b{re.escape(text)}(?![\d.,]*\d)", label)
    return label if said else f"{label}, {text}"


def _check_words(kind: str, said: Mapping[str, Any], id: str | None) -> None:
    about, step = KINDS[kind], f'add_model("{kind}")'
    for word in OUTCOME:
        if said.get(word) is not None and word not in about.needs:
            needs = " and ".join(f"{w}=" for w in (*about.needs, "predictors"))
            raise InputError(f"{word}= does not fit {step}. This kind needs {needs}.")
    for word in about.needs:
        if (id if word == "id" else said.get(word)) is None:
            hint = _HELP.get((kind, word)) or _HELP[word]
            raise InputError(f"{step} needs {word}=: {hint}")
    if not said.get("predictors"):
        raise InputError(
            "predictors=: name the variables that may explain the outcome, for example "
            'predictors=["age", "sex"].'
        )


_HELP: dict[Any, str] = {
    "event": 'the variable and the value that mean it happened, {"died": 1}.',
    "value": "the variable with the outcome.",
    "time": "the variable with the time to the event or to the end.",
    "id": "the variable that names the subject.",
    ("mmrm", "time"): "the variable with the visit.",
}


def read(ask: Ask) -> Read:
    """What the question means. Read once."""
    out: Read = ask.once("read", lambda: _read(ask))
    return out


def _read(ask: Ask) -> Read:
    said, data = ask.options, ask.data
    kind, id, options = said["kind"], said["id_column"], dict(said["options"])
    out = Read(
        kind, options, about_of(kind, bool(options.get("log"))), said["predictors"],
        {n: data.label(n) for n in data.names}, {}, {}, {}, per=said["per"],
    )  # fmt: skip
    for one in out.predictors:
        if one in data.names and not {*_parts(one)} <= {one, *data.names}:
            sign = "*" if "*" in one else ":"
            raise InputError(
                f"predictors=: {one!r} has a {sign!r} in its name, and that joins two "
                "predictors here. Give the variable another name first; labels= can "
                "still print the old one."
            )
    if id is not None and data.frame[id].n_unique() < data.count:
        out.row = "record"
    if kind == "mmrm":
        out.visit = said["time"]
    names = [p for one in out.predictors for p in _parts(one)]
    for name in dict.fromkeys([*names, *([out.visit] if out.visit else [])]):
        _column(ask, out, name)
    if id is not None:
        out.id = id
        out.columns.setdefault(id, data.values(id))
    _outcome(ask, out, kind)
    return out


def _column(ask: Ask, out: Read, name: str) -> None:
    """One predictor: the numbers, or a text for each class."""
    data, said = ask.data, ask.options
    reference = said["reference"]
    if name not in (*said["classes"], out.visit):
        numbers = data.floats(name, "predictors=") / said["per"].get(name, 1)
        out.columns[name] = [None if math.isnan(v) else float(v) for v in numbers]
        out.empty_cells[out.label(name)] = int(np.isnan(numbers).sum())
        return
    levels = levels_of(data, name, ask.levels)
    text = np.full(data.count, None, object)
    for one in levels:
        if (one.mask & np.array([t is not None for t in text])).any():
            raise InputError(
                f"levels=: a value of {name} belongs to two names. In a model every "
                "row has one."
            )
        text[one.mask] = one.label
        out.masks[name, one.label] = one.mask
    _tell_unnamed(out, data, name, levels, out.label(name))
    out.columns[name] = text.tolist()
    out.empty_cells[out.label(name)] = int((data.codes(name)[0] < 0).sum())
    out.levels[name] = [one.label for one in levels]
    if name in reference:
        out.reference[name] = _reference(out, data, name, levels, reference[name])
    elif data.is_yes_no(name) and name not in ask.levels:
        out.reference[name] = "No"


def _tell_unnamed(
    out: Read, data: Data, name: str, levels: list[Level], label: str
) -> None:
    """The rows with a value that ``levels=`` does not name."""
    if lost := int(unnamed(data, name, levels).sum()):
        out.notes.append(
            f"Excluded: {many(lost, out.row)} with another value of {in_text(label)}."
        )


def _reference(
    out: Read, data: Data, name: str, every: list[Level], want: Any
) -> str:  # fmt: skip
    """The step knows that the variable has this value: here nobody may have it."""
    levels = [one for one in every if one.mask.any()]
    for one in levels:
        if same_value(one.label, want):
            return one.label
    values = data.codes(name)[1]
    for one in levels:
        if any(
            hit and same_value(v, want)
            for v, hit in zip(values, one.hits, strict=False)
        ):
            return one.label
    names = ", ".join(repr(one.label) for one in levels)
    raise InputError(
        f"reference=: no {out.row} has {want!r} in {name}, so it cannot be the "
        f"reference.{f' Write one of these: {names}.' * bool(names)}"
    )


def _outcome(ask: Ask, out: Read, kind: str) -> None:
    said, data = ask.options, ask.data
    if kind == "cox":
        time = data.times(said["time"])
        out.outcome.append(time)
        out.empty_cells[out.label(said["time"])] = int(np.isnan(time).sum())
        if strata := said["strata"]:
            for one in strata:
                out.columns.setdefault(one, data.values(one))
                out.empty_cells[out.label(one)] = int((data.codes(one)[0] < 0).sum())
            out.words["strata"] = strata
            shown = " and ".join(map(out.label, strata))
            out.notes.append(f"Stratified by {shown}.")
    if "event" in out.about.needs:
        happened, known = said["happened"]
        name = " and ".join(map(out.label, said["event"]))
        out.empty_cells[name] = int((~known).sum())
        out.outcome.append(
            [int(h) if k else None for h, k in zip(happened, known, strict=True)]
        )
    if "value" in out.about.needs:
        name = said["value"]
        out.outcome_label = out.label(name)
        out.empty_cells[out.label(name)] = int((data.codes(name)[0] < 0).sum())
        if kind == "ordinal":
            _ordered(ask, out, name)
        else:
            out.outcome.append(data.floats(name, "value="))
    if said["exposure"] is not None:
        name = said["exposure"]
        out.words["exposure"] = data.floats(name, "exposure=")
        out.empty_cells[out.label(name)] = int((data.codes(name)[0] < 0).sum())


def _ordered(ask: Ask, out: Read, name: str) -> None:
    data = ask.data
    has_order = (
        name in ask.levels
        or data.is_number(name)
        or data.declared(name) is not None
        or data.partner(name, strict=True) is not None
    )
    if not has_order:
        found = [one.label for one in levels_of(data, name)]
        raise InputError(
            f"value=: say the order of {name} from low to high, for example "
            f"levels={{{name!r}: {found!r}}}."
        )
    text = np.full(data.count, None, object)
    order = []
    levels = levels_of(data, name, ask.levels)
    _tell_unnamed(out, data, name, levels, out.outcome_label)
    for one in levels:
        if one.mask.any():
            text[one.mask] = one.label
            order.append(one.label)
    out.outcome.append(text.tolist())
    out.words["order"] = order
    out.notes.append(
        f"An odds ratio above 1 indicates higher odds of a higher category of "
        f"{out.outcome_label} (order: {', '.join(order)})."
    )


# ---- the fits


def fit(said: Read, confidence: float, means: str | None) -> Any:
    """The model."""
    from . import stat

    names = {p for one in said.predictors for p in _parts(one)} | {said.visit}
    words: dict[str, Any] = {
        "levels": {
            k: [one for one in v if one in {*said.columns[k]}]
            for k, v in said.levels.items()
            if k in names
        },
        "reference": said.reference,
        "means": means, "confidence": confidence, "id": said.id,
        **said.options, **said.words,
    }  # fmt: skip
    if said.visit is not None:
        words["time"] = said.visit
    function = {
        "logistic": stat.logistic, "cox": stat.cox, "linear": stat.linear,
        "ordinal": stat.ordinal, "poisson": stat.poisson, "mmrm": stat.mmrm,
        "negative binomial": stat.negative_binomial,
    }[said.kind]  # fmt: skip
    return function(*said.outcome, said.columns, said.predictors, **words)


def _in_our_words(text: str) -> str:
    """Hints of ``ts.stat`` name its own words. Here they stand in ``options=``."""
    return re.sub(
        r"(?<!\w)(method|covariance)='([^']+)'", r'options={"\1": "\2"}', text
    )


_HINT = re.compile(r"[^.]*(?:\w+=|ts\.\w|Leave one out|Take out|Keep one row)[^\n]*")
"""A sentence for the one who writes the program, not for the reader."""


# ---- what the table shows


@dataclass(frozen=True)
class Known:
    """A model as the table needs it."""

    kind: str
    measure: str
    confidence: float
    terms: tuple[Term, ...]
    levels: Mapping[str, tuple[str, ...]]
    reference: Mapping[str, str]
    effects: tuple[Any, ...]
    """The ratios, or the estimates, that print."""
    n: int
    events: int | None
    counts: Mapping[tuple[str, str], tuple[int, int | None]]
    means: tuple[Any, ...]
    notes: tuple[str, ...]
    places: _print.Places
    mean_places: _print.Places
    fit: Any
    count_at: Callable[[Sequence[Any]], tuple[int, int | None]]
    """Rows and events where every one of these pairs of variable and level holds."""
    visits: tuple[str, str] | None = None
    """For an MMRM: the variable with the visit, and the category that is compared."""
    visit_counts: Mapping[tuple[str, str], int] = field(default_factory=dict)
    listed: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    """All classes that ``levels=`` names, also those without subjects."""

    @property
    def about(self) -> About:
        return about_of(self.kind, self.measure == LOGARITHMS.measure)


def known(ask: Ask) -> Known:
    out: Known = ask.once("known", lambda: _known(ask))
    return out


def _known(ask: Ask) -> Known:
    said = read(ask)
    means = ask.options["means"]
    whole = fit(said, ask.confidence, means)
    used = whole._design.used
    notes = [*said.notes]
    if whole.fit.subjects < whole.fit.rows_used:
        notes.append(
            f"{whole.fit.rows_used} records from {many(whole.fit.subjects, 'subject')}."
        )
    for one in dict.fromkeys(whole.notes):
        _tell(one, notes)
    own = _print.Places(0, 1, 0)
    if said.kind in ("linear", "mmrm"):
        own = _print.places(said.outcome[0][used])
    mean_places = own
    if said.about.mean == "Adjusted rate" and whole.means:
        mean_places = _print.places([r.estimate for r in whole.means])
    names = dict.fromkeys(c for t in whole._design.terms for c in t)
    level_order = {k: tuple(map(str, v)) for k, v in whole._design.levels.items()}
    visits = _visits(said.visit, whole, means) if said.visit else None

    def count_at(pairs: Sequence[Any]) -> tuple[int, int | None]:
        rows = _rows_at(said, used, pairs)
        if whole.fit.events is None:
            return int(rows.sum()), None
        events = sum(v for v, r in zip(said.outcome[-1], rows, strict=True) if r)
        return int(rows.sum()), int(events)

    notes.append(f"{whole.method}.")
    out = Known(
        said.kind, said.about.measure, whole.confidence, whole._design.terms,
        {k: v for k, v in level_order.items() if k in names},
        {k: level_order[k][i] for k, i in whole._design.reference.items()},
        whole.ratios or whole.estimates, whole.fit.rows_used, whole.fit.events,
        {(r.column, str(r.level)): (r.rows, r.events) for r in whole.levels},
        whole.means or (), tuple(notes), own, mean_places, whole, count_at,
        visits,
    )  # fmt: skip
    listed = {k: tuple(v) for k, v in said.levels.items() if k in ask.levels}
    out = replace(out, listed=listed)
    if visits:
        out = replace(out, visit_counts=_visit_counts(said, used, visits))
    whole._design.let_go()  # many models may stand in one table
    said.columns.clear()
    return out


def _rows_at(said: Read, used: Mask, pairs: Sequence[Any]) -> Mask:
    """A number has no rows of its own: "if Age is 0" is a place on a line."""
    out = used.copy()
    for column, level in pairs:
        if column in said.levels:
            out &= said.masks[str(column), str(level)]
    return out


def _tell(text: str, notes: list[str]) -> None:
    """A fact is a note under the table. A hint for the program is a warning."""
    text = _in_our_words(text)
    if AS_NUMBER in text:  # the table shows it: a number has one line
        return
    sentences = re.split(r"(?<=\.) (?=[A-Zkt]|options=)", text)
    facts = [s for s in sentences if not _HINT.match(s)]
    if len(facts) < len(sentences):
        warn(text)
    if facts:
        notes.append(" ".join(facts))


def _visits(time: str, whole: Any, means: str | None) -> tuple[str, str] | None:
    """The category that is compared at each visit."""
    crossed = [
        c
        for t in whole._design.terms
        if time in t
        for c in t
        if c != time and c in whole._design.levels
    ]
    if means:
        # A mean of anything but one category at each visit has no place there.
        wanted = [c for c in _parts(means) if c != time]
        crossed = wanted if len(wanted) == 1 and wanted[0] in crossed else []
    return (time, crossed[0]) if crossed else None


def _visit_counts(
    said: Read, used: Mask, visits: tuple[str, str]
) -> dict[tuple[str, str], int]:
    out: dict[tuple[str, str], int] = {}
    pairs = zip(*(said.columns[one] for one in visits), strict=True)
    for pair, ok in zip(pairs, used, strict=True):
        if ok:
            out[pair] = out.get(pair, 0) + 1
    return out


# ---- the table


@dataclass
class Line:
    """A row of the table before its cells are written."""

    label: str
    indent: int = 0
    kind: str = "value"
    block: str = ""
    column: str | None = None
    level: str | None = None
    versus: str | None = None
    within: str = ""
    n: int | None = None
    events: int | None = None
    effect: Any = None
    """A row of the fit."""
    is_reference: bool = False
    mean: Any = None
    at: tuple[Any, ...] = ()
    """The places of the other variables of an interaction."""


def _name(labels: Mapping[str, str], term: Term) -> str:
    return " * ".join(labels.get(c) or c for c in term)


def _place_of(at: Any, labels: Mapping[str, str]) -> str:
    """``", if Sex is F"``."""
    if not at:
        return ""
    return ", if " + " and ".join(f"{labels.get(c) or c} is {v}" for c, v in at)


def _lines(
    one: Known, labels: Mapping[str, str], plain: Mapping[str, str]
) -> list[Line]:
    """``plain``: the labels without "per 10", for the 0 of "if Age is 0"."""
    nobody = (0, None if one.events is None else 0)
    out: list[Line] = []
    shown_means = False
    for term in one.terms:
        rows = [r for r in one.effects if tuple(r.columns) == term]
        text, block = _name(labels, term), "*".join(term)
        at = rows[0].at if rows else ()
        suffix = _place_of(at, plain)
        within = ", ".join(f"{c} = {v}" for c, v in at)
        if not any(c in one.levels for c in term):
            all_ = one.count_at(at) if at else (one.n, one.events)
            out.append(
                Line(
                    text + suffix, 0, "value", block, block, within=within,
                    n=all_[0], events=all_[1], at=at, effect=next(iter(rows), None),
                )
            )  # fmt: skip
            continue
        out.append(Line(text + suffix, 0, "heading", block, block))
        if len(term) == 1:
            name = term[0]
            means = {
                r.levels[0]: r for r in one.means if tuple(r.columns) == term
            } if not at else {}  # fmt: skip
            shown_means = shown_means or bool(means)
            for level in one.listed.get(name, one.levels[name]):
                n, events = (
                    one.count_at([(name, level), *at])
                    if at
                    else one.counts.get((name, level), nobody)
                )
                effect = _with_levels(rows, (level,))
                home = level == one.reference.get(name)
                out.append(
                    Line(
                        level, 1, "level", block, name, level,
                        one.reference.get(name) if effect else None, within, n, events,
                        effect, home, means.get(level), at=at,
                    )
                )  # fmt: skip
            continue
        for row in rows:
            pieces = [
                str(v)
                if c in one.levels
                else _name(labels, (c,)) + (f", {v}" if v else "")
                for c, v in zip(term, row.levels, strict=True)
            ]
            out.append(
                Line(
                    " * ".join(pieces), 1, "level", block, block, str(row.level),
                    None if row.reference is None else str(row.reference), within,
                    effect=_with_levels(rows, row.levels),
                )
            )  # fmt: skip
    if one.means and not shown_means:
        term = tuple(one.means[0].columns)
        name = "*".join(term)
        text = _name(labels, term)
        if term in one.terms:  # the effects stand below this name already
            mean = one.about.mean
            text += f", {mean[0].lower()}{mean[1:]}"
        out.append(Line(text, 0, "heading", f"means|{name}", name))
        for row in one.means:
            text = " * ".join(map(str, row.levels))
            out.append(Line(text, 1, "level", f"means|{name}", name, text, mean=row))
    return out


def _with_levels(rows: Sequence[Any], levels: Sequence[Any]) -> Any:
    want = [*map(str, levels)]
    return next((r for r in rows if [*map(str, r.levels)] == want), None)


def _visit_lines(one: Known, labels: Mapping[str, str]) -> list[Line]:
    assert one.visits is not None
    time, name = one.visits
    home = one.reference[name]
    differences = one.fit.compare_means(name, reference=home)
    out = []
    for visit in one.levels[time]:
        at = ((time, visit),)
        out.append(Line(visit, 0, "outer", visit))
        for level in one.levels[name]:
            effect = [r for r in differences if r.at == at and r.levels == (level,)]
            here = {time: visit, name: level}  # "arm" at a visit, or "arm*visit"
            mean = [
                r for r in one.means
                if dict(zip(r.columns, r.levels, strict=True)) | dict(r.at) == here
            ]  # fmt: skip
            out.append(
                Line(
                    level, 1, "level", visit, name, level, home if effect else None,
                    f"{labels.get(time) or time} = {visit}",
                    one.visit_counts.get((visit, level), 0),
                    effect=effect[0] if effect else None,
                    is_reference=level == home, mean=mean[0] if mean else None,
                )
            )  # fmt: skip
    return out


# ---- the cells


COUNTS = {"n", "N", "events", "percent"}


def _group(base: str) -> str:
    return "count" if base in COUNTS else "mean" if base == "mean" else "effect"


def _has_number(one: Known, columns: Sequence[str]) -> bool:
    """A slope, or a difference of slopes?"""
    return any(c not in one.levels for c in columns)


def _effect_places(one: Known, row: Any) -> _print.Places:
    """A slope needs its own decimals: 0.013 is not 0.0."""
    if one.measure != "difference" or not _has_number(one, row.columns):
        return one.places
    size = max(abs(row.estimate), row.std_error or 0)
    if not size or not math.isfinite(size):
        return one.places
    need = 1 - math.floor(math.log10(size))
    return _print.Places(one.places.data, max(one.places.centre, need), one.places.same)


def _counts(line: Line) -> Have:
    assert line.n is not None
    values: dict[str, Any] = {"n": line.n, "N": line.n, "events": line.events}
    if line.events is not None:
        values["percent"] = 100 * line.events / line.n if line.n else None
    return Have(values, line.events, line.n)


def _mean(one: Known, line: Line) -> Have | None:
    if (r := line.mean or _nobody(one, line)) is None:
        return None
    scale = 100 if one.kind == "logistic" else 1
    pair = (scale * r.conf_low, scale * r.conf_high)
    how = {"mean": r.conf_method or ""}
    values = {"mean": scale * r.estimate, "mean ci": pair, "se": r.std_error}
    return Have(
        values, places=one.mean_places,
        methods=how, confidence=one.confidence,
    )  # fmt: skip


def _nobody(one: Known, line: Line) -> Any:
    """A class without subjects prints "NE", as an empty column does."""
    if line.n != 0 or line.is_reference or one.visits:
        return None
    return SimpleNamespace(
        estimate=math.nan, std_error=math.nan, conf_low=math.nan, conf_high=math.nan,
        statistic=math.nan, df=None, p_value=math.nan, conf_method=None,
        columns=(line.column,),
    )  # fmt: skip


def _effect(one: Known, row: Any) -> Have:
    pair = (row.conf_low, row.conf_high)
    values = {
        one.measure: row.estimate, f"{one.measure} ci": pair,
        "estimate": row.estimate, "estimate ci": pair, "p": row.p_value,
        "statistic": row.statistic, "se": row.std_error,
    }  # fmt: skip
    how = row.conf_method or ""
    return Have(
        values, places=_effect_places(one, row),
        methods={
            one.measure: how, "estimate": how, "p": "Wald" if row.df is None else "t"
        },
        effect="centre" if one.measure == "difference" else "ratio",
        measure=one.measure, confidence=one.confidence,
    )  # fmt: skip


def _more_notes(
    one: Known, labels: Mapping[str, str], numbers_told: bool, per: Collection[str]
) -> Iterator[tuple[str, bool]]:
    """Each note, and if it holds for this model only.

    ``numbers_told``: does a note say already what a number in the model means?
    """
    if one.visits:
        others = [
            _name(labels, t)
            for t in one.terms
            if not set(t) & set(one.visits) or not set(t) <= set(one.visits)
        ]
        home, time = one.reference[one.visits[1]], one.visits[0]
        when = labels.get(time) or time
        yield f"Differences are relative to {home} at the same {when}.", False
        if others:
            yield f"Other terms in the model: {', '.join(others)}.", True
        return
    numbers = [t for t in one.terms if not any(c in one.levels for c in t)]
    mixed = 0 < len(numbers) < len(one.terms)
    by_one = [t for t in numbers if not {*t} & {*per}]
    if one.measure == "difference" and mixed and by_one and not numbers_told:
        who = ", ".join(_name(labels, t) for t in by_one) if per else (
            "Numeric predictors")  # fmt: skip
        yield f"{who}: change in the outcome per unit increase.", False
    joined = [t for t in one.terms if len(t) > 1]
    if not joined:
        return
    p = {t.column: t.p_value for t in one.fit.tests}
    for term in joined:
        value = p.get("*".join(term), math.nan)
        if math.isnan(value):
            continue
        text = _print.p_value(value, ".3f")
        text = f"p {text}" if text[0] in "<>" else f"p = {text}"
        what = "difference" if one.measure == "difference" else one.measure
        name = _name(labels, term)
        yield f"{name}: interaction, the change in the {what} (overall {text}).", True
