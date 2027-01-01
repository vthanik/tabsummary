"""The rows of ``.add_model()``: the estimates of a regression model."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from ._add_survival import read_event
from ._adjust import listed
from ._arrange import Body, Leaf, Line, Pairs, RowStep, level_of
from ._ask import Ask, ask
from ._board import Have
from ._cells import Records
from ._data import Mask, same_value
from ._errors import InputError, SummaryError, nearest, warn
from ._explain import Behind
from ._groups import People, many
from ._model import (
    KINDS,
    Known,
    Read,
    _check_words,
    _counts,
    _effect,
    _group,
    _has_number,
    _in_our_words,
    _lines,
    _mean,
    _more_notes,
    _name,
    _parts,
    _rows_at,
    _visit_lines,
    _with_subjects,
    about_of,
    known,
    read,
)
from ._model import Line as Found
from ._words import Pattern, Slot, read_cells

OPTIONS: dict[str, tuple[str, ...]] = {
    "linear": ("weights",),
    "logistic": ("method", "ci", "test", "weights"),
    "ordinal": ("ci", "test"),
    "poisson": ("exposure", "scale", "test", "weights"),
    "negative binomial": ("exposure", "test", "weights"),
    "cox": ("strata", "ties", "ci", "test", "robust"),
    "mmrm": ("covariance", "df", "weights"),
}
OUTCOME = ("strata", "exposure")
"""Options that name a column."""
RATIO_TEST = "likelihood ratio"
OBSERVED = "Adjusted means: categories are weighted by their observed frequencies."
FEW = 10
"""With so many different whole values, a column can hold codes of classes."""


@dataclass(frozen=True, eq=False, kw_only=True)
class Model(RowStep):
    """``.add_model()``."""

    kind: str
    said: dict[str, Any]
    """The words of the step, as `_model.py` reads them."""
    columns: tuple[str, ...]
    """All columns of the data that the model needs."""
    terms: tuple[tuple[str, ...], ...]
    shown: tuple[tuple[str, ...], ...]
    means: tuple[str, ...]
    """The classes with an adjusted mean."""
    slopes: bool
    """Is it a model of logarithms that prints slopes, and no ratios?"""
    stats: tuple[Pattern, ...]
    happened: tuple[Mask, Mask] | None
    label: str | None = None
    several: bool = False
    """May a subject have several records?"""
    notes: tuple[str, ...] = ()
    blocks = 1
    gives_columns = True

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return _Rows(body, self, scope).lines()


# ---- what was asked


def read_models(
    records: Records, kind: Any, separate: bool, **said: Any
) -> list[Model]:
    """One model, or one for each outcome, or one for each predictor."""
    if separate not in (True, False):
        raise InputError(f"separate= is True or False, not {separate!r}.")
    values = said["value"]
    if isinstance(values, str) or not isinstance(values, Sequence):
        one = read_model(records, kind, **said)
        return _each_predictor(records, one, said) if separate else [one]
    if separate:
        raise InputError(
            "add_model(): separate=True and several outcomes in value= would mix two "
            "lists of models. Write one step for each outcome."
        )
    values = _names(values, "value=")
    if twice := [v for i, v in enumerate(values) if v in values[:i]]:
        raise InputError(f"value=: {twice[0]} is listed twice.")
    if said["label"] is not None:
        names = ", ".join(f"{v!r}: {records.label(v)!r}" for v in values)
        raise InputError(
            "add_model(): label= is the heading of one outcome. For several write them "
            f"in the table: ts.table(..., labels={{{names}}})."
        )
    return [
        read_model(records, kind, **{**said, "value": v, "label": records.label(v)})
        for v in values
    ] or [read_model(records, kind, **{**said, "value": None})]


def _each_predictor(
    records: Records, whole: Model, said: Mapping[str, Any]
) -> list[Model]:
    """Each predictor in a model of its own. ``whole`` has all words checked."""
    if whole.kind == "mmrm":
        raise InputError(
            'separate=: a model "mmrm" always needs the visit beside the treatment, so '
            "no predictor can stand alone."
        )
    if said["show"] is not None:
        raise InputError("show=: separate=True prints each predictor. Leave show= out.")
    if said["label"] is not None:
        raise InputError(
            "label=: with separate=True each model has the name of its predictor. For "
            f"a heading above all of them write .add_part({said['label']!r}) before."
        )
    if both := next((t for t in whole.terms if len(t) > 1), None):
        raise InputError(
            f"separate=: the interaction {'*'.join(both)} needs its predictors in the "
            "same model. Leave it out, or write it in a step of its own."
        )
    out = []
    for (name,) in whole.terms:
        own = {**said, "predictors": [name]}
        if said["classes"] is not None:
            own["classes"] = [c for c in whole.said["classes"] if c == name]
        given = said["reference"] or {}
        own["reference"] = {k: v for k, v in given.items() if k == name} or None
        out.append(read_model(records, whole.kind, **own))
    return out


def read_model(records: Records, kind: Any, **said: Any) -> Model:
    """Check all words of the step. The numbers are calculated later."""
    kind = kind.strip().lower() if isinstance(kind, str) else kind
    if not isinstance(kind, str) or kind not in KINDS:
        near = f" {nearest(kind, KINDS)}" if isinstance(kind, str) else ""
        lines = "; ".join(
            f"{name!r} needs {listed(f'{w}=' for w in about.needs if w != 'id')}"
            for name, about in KINDS.items()
        )
        raise InputError(
            f"add_model(): there is no kind of model {kind!r}."
            + near * near.startswith(" Did") + f" The kinds: {lines}."
        )  # fmt: skip
    options = _options(kind, said["options"])
    exposure = options.get("exposure")
    for word, one in (("value", said["value"]), ("time", said["time"]),
                      ("exposure", exposure)):  # fmt: skip
        if not isinstance(one, str | None):
            raise InputError(f"{word}=: write the name of one column, not {one!r}.")
    predictors = _names(said["predictors"], "predictors=")
    outcome = {k: options.pop(k) for k in OUTCOME if k in options}
    words = {k: said[k] for k in ("value", "time", "event")} | outcome
    person = records.people.id
    if kind == "mmrm" and person is None:
        raise InputError(
            'add_model("mmrm"): the visits of a subject belong together, so name the '
            'column with the subject: ts.table(data, id="subject").'
        )
    words["predictors"] = predictors
    _check_words(kind, words, person)
    if not isinstance(options.get("robust", False), bool):
        raise InputError(
            f'options=: "robust" is True or False, not {options["robust"]!r}. Write '
            'options={"robust": True}.'
        )
    if options.get("robust") and person is None:
        raise InputError(
            'options=: "robust" joins the records of a subject. Name the column with '
            'the subject: ts.table(data, id="subject").'
        )
    if said["log"] and kind != "linear":
        raise InputError(
            f'log=: the logarithm of value= belongs to "linear", not to {kind!r}.'
        )
    if kind == "linear":
        options["log"] = bool(said["log"])
    strata = _names(outcome.get("strata"), 'options={"strata": ...}')
    words |= {"strata": strata, "exposure": outcome.get("exposure")}
    own = [*dict.fromkeys(p for one in predictors for p in _split(records, one))]
    visit = words["time"] if kind == "mmrm" else None
    columns = dict.fromkeys(
        [*own, *strata]
        + [words[k] for k in ("value", "time", "exposure") if words.get(k) is not None]
        + ([person] if person else [])
    )
    for name in columns:
        records.codes(name, "add_model()")
    for word in ("value", "exposure") if kind != "ordinal" else ():
        if words.get(word) is not None:
            records.floats(words[word], f"{word}=")
    happened = None
    if words["event"] is not None:
        happened = read_event(records, words["event"])
    for name in [words["value"], words["time"], *(said["event"] or {})]:
        if name in own and name != visit:
            raise InputError(
                f"predictors=: {name} is the outcome of this model, so it cannot also "
                "explain it. Leave it out."
            )
    from .stat._design import parse_terms

    terms = parse_terms(predictors, own)
    classes = _classes(records, own, said["classes"], said["reference"], visit)
    shown = _which(said["show"], terms)
    if kind == "mmrm":
        shown = _of_visits(shown, terms, classes, str(visit), said["show"] is not None)
    slopes = bool(said["log"]) and not {c for t in shown for c in t} & {*classes}
    stats = _cells(kind, said["stats"], slopes, bool(said["log"]))
    asks_mean = any(p.has(["mean"]) for p in stats)
    means: tuple[str, ...] = ()
    if asks_mean or kind == "mmrm":
        means = tuple("*".join(t) for t in shown if {*t} <= {*classes} - {visit})
    if asks_mean and not means:
        raise InputError(
            "stats=: an adjusted mean belongs to a class, and no predictor that prints "
            'is one. Name it in classes= and show=, or leave "mean" out.'
        )
    if any(_group_of(p) == "effect" for p in stats):
        _check_reference(records, shown, classes, said["reference"], visit)
    words |= {"reference": dict(said["reference"] or {}), "classes": classes}
    return Model(
        kind=kind, said=words | {"options": options}, columns=tuple(columns),
        terms=terms, shown=shown, means=means, slopes=slopes, stats=stats,
        happened=happened, label=said["label"],
        several=kind == "mmrm" or person in own or bool(options.get("robust")),
        notes=_numbers_in_words(records, shown, classes),
    )  # fmt: skip


def _names(said: Any, word: str) -> list[str]:
    is_list = said is None or isinstance(said, Sequence)
    names = [said] if isinstance(said, str) else [*(said or ())] if is_list else []
    if not is_list or not all(isinstance(x, str) for x in names):
        raise InputError(f"{word}: write the name of a column or a list, not {said!r}.")
    return names


def _split(records: Records, term: str) -> tuple[str, ...]:
    """The columns of ``"ARM*AVISIT"``."""
    names = (term,) if records.has(term) else _parts(term)
    return tuple(records.need(name, "predictors=") for name in names)


def _options(kind: str, said: Any) -> dict[str, Any]:
    if said is not None and not isinstance(said, Mapping):
        raise InputError(
            f'options=: write a dictionary, options={{"ties": "exact"}}, not {said!r}.'
        )
    for name in said or {}:
        if name not in OPTIONS[kind]:
            raise InputError(
                f"options=: {kind!r} has no {name!r}. "
                + nearest(name, OPTIONS[kind], "Its options are")
            )
    return dict(said or {})


def _classes(
    records: Records, own: Sequence[str], said: Any, reference: Any, visit: str | None
) -> tuple[str, ...]:
    """The classes, as in SAS: what is not named is a number."""
    classes = _names(said, "classes=")
    for name in classes:
        if name not in own:
            raise InputError(
                f"classes=: {name!r} is not one of the predictors. "
                + nearest(name, own, "They are")
            )
    if reference is not None and not isinstance(reference, Mapping):
        raise InputError(
            'reference=: write the column and its value, reference={"ARM": "Placebo"}, '
            f"not {reference!r}."
        )
    for name in reference or {}:
        if name not in own:
            raise InputError(
                f"reference=: {name!r} is not one of the predictors. "
                + nearest(name, own, "They are")
            )
    for name, want in (reference or {}).items():
        labels = [one.label for one in records.levels_of(name)]
        known = [*labels, *records.codes(name)[1]]
        if not any(same_value(one, want) for one in known):
            raise InputError(
                f"reference=: {name} has no {want!r}. "
                + nearest(str(want), labels, "It has")
            )
    more = [
        name for name in own if name in (reference or {}) or _is_text(records, name)
    ]
    if lost := [x for x in more if x not in classes and x != visit]:
        full = [x for x in own if x in {*classes, *more}]
        why = "holds no numbers" if _is_text(records, lost[0]) else "has a reference"
        raise InputError(
            f"classes=: {lost[0]} {why}, so it is a class. Write classes={full!r}."
        )
    if said is None:
        few = [name for name in own if name != visit and _few(records, name)]
        if few:
            raise InputError(
                f"classes=: {few[0]} has only {_few(records, few[0])} different whole "
                f"numbers. Is it a class or a number? For classes write classes={few!r}"
                ". If all predictors are numbers write classes=[]."
            )
    return tuple(dict.fromkeys([*classes, *(x for x in own if x == visit)]))


def _is_text(records: Records, name: str) -> bool:
    data = records.origin(name)
    if data.is_date(name):
        raise InputError(
            f"predictors=: {name} is a date. Make a number of it first, for example "
            "the days since the start."
        )
    return bool(data.codes(name)[1]) and (
        not data.is_number(name) or data.is_yes_no(name)
    )


def _few(records: Records, name: str) -> int:
    """How many different whole numbers, if there are few, or if they name subjects."""
    codes, values = records.codes(name)
    used = np.unique(codes[records.kept & (codes >= 0)])
    if not all(float(values[i]).is_integer() for i in used):
        return 0
    return len(used) if len(used) <= FEW or name == records.people.id else 0


def _which(
    show: Any, terms: tuple[tuple[str, ...], ...]
) -> tuple[tuple[str, ...], ...]:
    if show is None:
        return terms
    wanted = [frozenset(_parts(one)) for one in _names(show, "show=")]
    known = {frozenset(t): t for t in terms}
    if not wanted:
        raise InputError('show=: name a predictor, for example show=["sex"].')
    for one in wanted:
        if one not in known:
            raise InputError(
                f"show=: {'*'.join(one)!r} is not one of the predictors. "
                + nearest("*".join(one), ["*".join(t) for t in terms], "They are")
            )
    return tuple(t for t in terms if frozenset(t) in wanted)


def _of_visits(
    shown: tuple[tuple[str, ...], ...], terms: tuple[tuple[str, ...], ...],
    classes: Sequence[str], visit: str, said: bool,
) -> tuple[tuple[str, ...], ...]:  # fmt: skip
    """The one class that is compared at each visit."""
    crossed = [c for t in terms if visit in t and len(t) == 2 for c in t
               if c != visit and c in classes]  # fmt: skip
    if not crossed:
        return shown
    own = [c for c in crossed if not said or any(c in t for t in shown)]
    if len({*own}) != 1:
        raise InputError(
            "show=: a table by visit compares one class. Name it: "
            f"show=[{crossed[0]!r}]."
        )
    return ((own[0],),)


def _check_reference(
    records: Records, shown: Iterable[tuple[str, ...]], classes: Sequence[str],
    reference: Mapping[str, Any] | None, visit: str | None,
) -> None:  # fmt: skip
    for name in dict.fromkeys(c for term in shown for c in term):
        if name in classes and name != visit and name not in (reference or {}):
            first = next(iter(records.levels_of(name)), None)
            want = {**(reference or {}), name: first.label if first else "..."}
            raise InputError(
                f"reference=: the estimates of {name} need a class to compare with, "
                f"for example reference={want!r}. Or name the predictors that print "
                "in show=."
            )


def _numbers_in_words(
    records: Records, shown: Iterable[tuple[str, ...]], classes: Sequence[str]
) -> tuple[str, ...]:
    """A reader sees "ECOG score: 1.6" and must know that it is no class."""
    names = dict.fromkeys(c for term in shown for c in term if c not in classes)
    return tuple(
        f"{records.label(name)} is a number in the model: the estimate belongs to an "
        "increase of 1."
        for name in names
        if _few(records, name)
    )


def _cells(kind: str, said: Any, slopes: bool, log: bool) -> tuple[Pattern, ...]:
    """The columns, with the name of the estimate: "Hazard ratio (95% CI)"."""
    word = "add_model(): stats="
    about = about_of(kind, log and not slopes)
    who = "event" in about.needs
    events = who or about.measure == "rate ratio"
    if said is None:
        said = ["n", *["events"] * events, "estimate (ci)", "p-value"]
    ratio = about.measure != "difference"
    fits = {"n", "estimate", about.measure, "p", "statistic"}
    fits |= ({"events"} if events else set()) | ({"percent"} if who else set())
    fits |= set() if ratio else {"se"}
    fits |= {"mean"} if about.has_means and not slopes else set()
    out = []
    for p in read_cells(said, word, "estimate"):
        if p.call is not None:
            raise InputError(f"{word} a model has no single values for your function.")
        bases = {s.base for s in p.slots}
        if "se" in bases and ratio:
            raise InputError(
                f"{word} the {about.measure} has no standard error of its own. Write "
                '"estimate (ci)".'
            )
        if wrong := sorted(bases - fits):
            listed = ", ".join(f'"{x}"' for x in sorted(fits - {about.measure, "p"}))
            raise InputError(
                f"{word} {wrong[0]!r} does not fit this model. Write {listed}, "
                '"p-value" and "estimate (ci)".'
            )
        if "percent" in bases and "events" not in bases:
            raise InputError(
                f'{word} the percentage is that of the events: "events (%)".'
            )
        if len({_group(b) for b in bases - ({"se"} if "mean" in bases else set())}) > 1:
            raise InputError(
                f"{word} {p.text!r} mixes counts, means and estimates. Write a list "
                "with one text for each column."
            )
        out.append(_labeled(p, about.measure, about.mean, slopes))
    names = [p.own_label for p in out]
    if twice := [x for i, x in enumerate(names) if x in names[:i]]:
        raise InputError(f"{word} {twice[0]!r} stands there twice.")
    return tuple(out)


def _labeled(p: Pattern, measure: str, mean: str, slopes: bool) -> Pattern:
    parts = [
        replace(x, name=re.sub("^estimate", measure, x.name))
        if isinstance(x, Slot) else x for x in p.parts
    ]  # fmt: skip
    p = replace(p, parts=tuple(parts), below=False, listed=False)
    if p.own_label is not None:
        return p
    text = p.label(level_of(p))
    if p.has(["mean"]):
        text = re.sub("^Mean", mean, text)
    if slopes:
        text = re.sub("^Difference", "Slope", text)
    return replace(p, own_label="p-value" if text == "P" else text)


def _printed(method: str, stats: Sequence[Pattern]) -> str:
    """The method in words, without the tests and limits that the table leaves out."""
    if not any(p.has(["p", "statistic"]) for p in stats):
        method = re.sub(r", ([\w ]+ tests, type 3|type 3 F tests)", "", method)
    if not any(x.name != x.base for p in stats for x in p.slots):
        method = re.sub(r", [\w ]+ confidence limits", "", method)
    return method


def _ratio_test(fit: Any, row: Any) -> tuple[float, float]:
    """Chi-square and p-value of the model against the one without this estimate."""
    design = fit._design
    of_row = (row.columns, row.levels, row.references, row.at)
    if not math.isnan(row.estimate):
        for one in design.coefficients():
            if (one.columns, one.levels, one.references, one.at) == of_row:
                contrast = design.to_basis(one.contrast)
                chi, _, p = fit._solution.ratio_test(contrast[None, :])
                return chi, p
    # Without an estimate the test of the whole term has a value, if it asks the same.
    terms = [t for t in design.terms if {*row.columns} <= {*t}]
    for test in fit.tests:
        if len(terms) == 1 and test.column == "*".join(terms[0]) and test.df == 1:
            return test.statistic, test.p_value
    return math.nan, math.nan


# ---- the rows of one section


class _Rows:
    def __init__(self, body: Body, step: Model, scope: Pairs) -> None:
        self.body, self.step, self.scope = body, step, scope
        self.table, self.records = body.table, body.records
        self.at = body.chosen(scope, None).rows
        """The records of this section."""
        self.equal: dict[str, int] = {}
        """Visits that a mixed model leaves out, and how many values each has."""
        if step.kind == "mmrm":
            self._drop_equal_visits()

    def lines(self) -> list[Line]:
        self._check_once()
        if self.step.kind == "mmrm":
            self._warn_of_copies()
        level = next((level_of(p) for p in self.step.stats if p.level), 0.95)
        one, asked = self._known(level)
        labels = read(asked).labels
        self._notes(one, asked, labels)
        found = _visit_lines(one, labels) if one.visits else _lines(one, labels)
        out: list[Line] = []
        above: list[Line] = []
        for each in found:
            line = self._line(each)
            above = above[: each.indent]
            (above[-1].below if above else out).append(line)
            above.append(line)
        if self.step.label is None:
            return out
        if not self.step.label and out and out[0].kind == "heading":
            return out if len(out) > 1 else out[0].below
        if len(out) == 1 and not one.visits:
            out[0].label = self.step.label
            return out
        return [Line(self.step.label, kind="heading", below=out)]

    def _check_once(self) -> None:
        if self.step.several or self.records.people.id is None:
            return
        if (twice := self.records.several(self.at)) is None:
            return
        who, often = twice
        section = f" ({self.body.section})" if self.body.section else ""
        raise InputError(
            f"add_model(): subject {who!r} has {often} records in one model"
            f"{section}. Choose one with where= or sections=. If the records belong "
            f"together, add {self.records.people.id!r} to predictors= and classes=, as "
            'in a crossover trial, or use "mmrm" for visits.'
        )

    # ---- the visits of a mixed model

    def _visits(self) -> list[tuple[str, Any]]:
        """The visits, each with its records that have a value."""
        said, records = self.step.said, self.records
        at = self.at[~np.isnan(records.floats(said["value"], "value=")[self.at])]
        levels = records.levels_of(said["time"])
        return [(one.label, at[one[at]]) for one in levels]

    def _drop_equal_visits(self) -> None:
        """Without a variance a visit spoils that of the others: no change at baseline.

        Nothing is lost. All differences are 0 there, and it says nothing about the
        other visits.
        """
        said = self.step.said
        y = self.records.floats(said["value"], "value=")
        gone = [(label, at) for label, at in self._visits()
                if len(at) and (y[at] == y[at[0]]).all()]  # fmt: skip
        self.equal = {label: len(at) for label, at in gone}
        if gone and sum(len(at) > 0 for _, at in self._visits()) < len(gone) + 2:
            value, time = (self.records.label(said[k]) for k in ("value", "time"))
            name = self._name()
            raise InputError(
                f'add_model("mmrm"){f" for {name}" if name else ""}: a model for '
                f"several visits needs values of {value} that differ at two visits or "
                f"more, and at {time} {listed(self.equal)} all are equal. For one "
                'visit write .add_model("linear") with where= in the table.'
            )
        for one in self.records.levels_of(said["time"]):
            if one.label in self.equal:
                self.at = self.at[~one[self.at]]

    def _note_equal_visits(self) -> None:
        time, name = self.records.label(self.step.said["time"]), self._name()
        for label, count in self.equal.items():
            why = f"all its {count} values are equal" if count > 1 else (
                "it has only one value")  # fmt: skip
            self.body.board.note(
                f"Model{f' ({name})' if name else ''}: without {time} {label}, because "
                f"{why}."
            )

    def _warn_of_copies(self) -> None:
        """A visit such as "Last value" repeats another one: the values count twice."""
        y = self.records.floats(self.step.said["value"], "value=")
        subject, time = self.records.subject, self.step.said["time"]
        pairs = {
            label: {*zip(subject[at].tolist(), y[at].tolist(), strict=True)}
            for label, at in self._visits()
        }
        copies = []
        for label, own in pairs.items():
            others = set().union(*(v for k, v in pairs.items() if k != label))
            if len(own) >= FEW and own <= others:
                copies.append((len(own), label))
        if copies:
            at, name = max(copies)[1], self._name()
            warn(
                f'add_model("mmrm"){f" for {name}" if name else ""}: every value at '
                f"{at!r} is also the value of the same subject at another visit, so "
                "the model counts it twice. Leave these records out of the table: "
                f"where={{{time!r}: {'!=' + at!r}}}."
            )

    # ---- the model

    def _known(self, level: float) -> tuple[Known, Ask]:
        kept = self.table.kept
        key = ("model", id(self.step), self.scope, level)
        if key not in kept:
            kept[key] = self._fit(level)
        out: tuple[Known, Ask] = kept[key]
        return out

    def _fit(self, level: float) -> tuple[Known, Ask]:
        step, records = self.step, self.records
        mask = np.zeros(records.data.count, bool)
        mask[self.at] = True
        data, names = records.data.keep(mask), [*step.columns]
        levels = {k: v for k, v in records.levels.items() if k in names}
        said = step.said
        numbers = {c for t in step.terms for c in t} - {*said["classes"]}
        data, levels = _with_subjects(
            data, records.subject[self.at], records.people, names, levels
        )
        words: dict[str, Any] = {**said, "kind": step.kind}
        words["means"] = step.means[0] if step.means else None
        if step.happened is not None:
            words["happened"] = tuple(x[self.at] for x in step.happened)
        question = ask(
            "model", data, People(data), confidence=level, id_column=records.people.id,
            levels={k: v for k, v in levels.items() if k not in numbers}, **words,
        )  # fmt: skip
        try:
            one = known(question)
        except SummaryError as error:
            where = self._name()
            raise type(error)(
                f"add_model({step.kind!r}){f' for {where}' if where else ''}: "
                f"{_in_our_words(str(error))}"
            ) from None
        more = [r for name in step.means[1:] for r in one.fit.adjusted_means(name)]
        one = replace(one, means=(*one.means, *more))
        if step.slopes:
            one = replace(one, measure="difference", effects=one.fit.estimates)
        if not one.visits:
            one = replace(one, terms=tuple(t for t in one.terms if t in step.shown))
        return one, question

    # ---- the cells

    def _line(self, found: Found) -> Line:
        first = next(
            (p for p in self.step.stats if _is_estimate(p)), None
        )  # here stands "reference"
        level = found.level

        def cell(p: Pattern, _: Leaf) -> str:
            one, _asked = self._known(level_of(p))
            have = self._have(p, found, one)
            if have is None:
                is_home = found.is_reference and found.effect is None and p is first
                return "reference" if is_home else ""
            group = _group_of(p)
            names = {*filter(None, (found.label, self.step.label, found.column))}
            self.body.board.look = self.body.look_of(self.step, names, self.scope, p)
            return self.body.board.write(
                p, have, kind=group if group in ("count", "mean") else "effect",
                column=found.column, level=level,
                within=", ".join(filter(None, (self.body.section, found.within))),
                group=self._name(sections=False),
                versus=found.versus if group == "effect" else None,
            )  # fmt: skip

        no_cells = found.kind in ("heading", "outer")
        out = Line(found.label, kind=found.kind)
        self.body.with_statistics(
            out, self.step.stats, cell, lambda _: "model",
            None if no_cells else lambda leaf: self._why(found, leaf),
        )  # fmt: skip
        if no_cells:
            out.cells = {}
        elif found.effect is not None:
            # a slope often has more decimals than a difference, and stands apart
            shown = [out.cells.get(c.key, "") for c in self.body.board.columns]
            digits = [len(x) for x in re.findall(r"[.,](\d+)", " ".join(shown))]
            one, _asked = self._known(level_of(self.step.stats[0]))
            if one.measure == "difference" and _has_number(
                one, _parts(found.column or "")
            ):
                out.line = f"model {digits}"
        return out

    def _have(self, p: Pattern, found: Found, one: Known) -> Have | None:
        group = _group_of(p)
        if group == "count":
            return None if found.n is None else _counts(found)
        line = found
        if group == "mean":
            return _mean(one, self._same(line, one))
        row = self._same(line, one).effect
        if row is None:
            return None
        have = _effect(one, row)
        if self.step.said["options"].get("test") != RATIO_TEST:
            return have
        statistic, value = _ratio_test(one.fit, row)
        return replace(
            have, values={**have.values, "statistic": statistic, "p": value},
            methods={**have.methods, "p": "Likelihood ratio"},
        )  # fmt: skip

    def _same(self, found: Found, one: Known) -> Found:
        """The same row in a model with another level of the interval."""
        if one is self._first:
            return found
        _, asked = self._known(one.confidence)
        labels = read(asked).labels
        rows = _visit_lines(one, labels) if one.visits else _lines(one, labels)
        names = (found.block, found.column, found.level, found.at)
        return next(r for r in rows if (r.block, r.column, r.level, r.at) == names)

    @property
    def _first(self) -> Known:
        level = next((level_of(p) for p in self.step.stats if p.level), 0.95)
        return self._known(level)[0]

    # ---- for the reader

    def _name(self, sections: bool = True) -> str:
        """Which model of the table: its part, its section and its label."""
        step, part = self.step, self.body.part
        names = [part.heading or ""]
        names += [label for _, label in self.scope] * sections
        if len(part.steps) > 1 or step.label:
            of = [self.records.label(c) for t in step.shown for c in t]
            names.append(step.label or ", ".join(dict.fromkeys(of)))
        return ", ".join(filter(None, names))

    def _notes(self, one: Known, asked: Ask, labels: Mapping[str, str]) -> None:
        board, step = self.body.board, self.step
        self._note_subjects(one, read(asked))
        self._note_equal_visits()
        for text in (*step.notes, *one.notes):
            is_method = text == f"{one.fit.method}."
            board.note(_printed(text, step.stats) if is_method else text)
        weights = step.said["options"].get("weights")
        if weights == "observed" and any(p.has(["mean"]) for p in step.stats):
            board.note(OBSERVED)
        hidden = [t for t in step.terms if t not in step.shown]
        if hidden and not one.visits:
            others = ", ".join(_name(labels, term) for term in hidden)
            board.note(f"Other terms in the model: {others}.")
        _more_notes(board, one, labels, numbers_told=bool(step.notes))
        if step.slopes:
            board.note(
                "Slope: the change of the logarithm of the value for an increase of 1."
            )

    def _note_subjects(self, one: Known, said: Read) -> None:
        """Who is in N, and not in the model."""
        used = one.fit._design.used
        count = len(np.unique(self.records.subject[self.at[used]]))
        whole = self._whole()
        if count == whole:
            return
        lost = [f"{name} ({n})" for name, n in said.empty_cells.items() if n]
        name = self._name()
        self.body.board.note(
            f"Model{f' ({name})' if name else ''}: {count} of {many(whole, 'subject')}."
            + (f" Missing values: {', '.join(lost)}." if lost else "")
        )

    def _whole(self) -> int:
        """N of this model: the subjects of its section, also if it is a part."""
        records = self.records
        who = self.table.who(self.table.subjects_only(self.scope))
        if records.also and all(map(records.of_subject, records.also)):
            who = who & np.isin(records.people.subject, records.subject[records.kept])
        return records.persons(who)

    def _why(self, found: Found, leaf: Leaf) -> Behind:
        """For ``.explain()``."""
        one, asked = self._known(level_of(self.step.stats[0]))
        pairs = [*found.at]
        if found.level is not None and not one.visits:
            pairs.append((found.column, found.level))
        used = one.fit._design.used
        rows = self.at[_rows_at(read(asked), used, pairs) if pairs else used]
        if self.step.happened is not None and any(
            p.has(["events"]) and leaf.statistic == p.own_label for p in self.step.stats
        ):
            rows = rows[self.step.happened[0][rows]]
        subjects = len(np.unique(self.records.subject[self.at[used]]))
        terms = ", ".join(_name(read(asked).labels, t) for t in self.step.terms)
        lines = [
            f"A {self.step.kind} model of {many(subjects, 'subject')} with {terms}."
        ]
        if where := self.body.where_in_words(self.scope, None):
            lines.append(f"Only {where}.")
        return Behind(tuple(lines), self.records, rows)


def _is_estimate(p: Pattern) -> bool:
    return _group_of(p) == "effect" and not p.only_p


def _group_of(p: Pattern) -> str:
    """Is it a count, a mean or an estimate? A standard error belongs to both."""
    return "mean" if p.has(["mean"]) else _group(p.slots[0].base)


__all__ = ["Model", "read_models"]
