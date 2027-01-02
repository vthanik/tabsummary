"""Several models in one step of ``.add_model()``.

Each outcome has a model of its own, below each other. Models of the same outcome with
other predictors stand beside each other: crude and adjusted, or those that the user
names.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from ._add_model import Model, _names, _Rows, _split, nested, read_model
from ._adjust import listed
from ._arrange import Body, Line, Pairs, RowStep
from ._board import NAMES
from ._cells import Records
from ._errors import InputError
from ._explain import in_words
from ._groups import many
from ._model import _parts
from .stat._design import parse_terms

CRUDE, ADJUSTED = "Crude", "Adjusted"
ESTIMATES = {"crude": CRUDE, "adjusted": ADJUSTED}
"""The words of ``estimates=``, and the label of each."""
YES, NO = ("y", "yes", "true", "1", "1.0"), ("n", "no", "false", "0", "0.0")
"""What a variable of yes and no holds: text, numbers, or True and False."""


@dataclass(frozen=True, eq=False, kw_only=True)
class Models(RowStep):
    """Models of one outcome beside each other, each below its own label."""

    models: tuple[Model, ...]
    """Each knows its ``group``. The crude ones are one for each predictor."""
    shown: tuple[tuple[str, ...], ...]
    """The predictors that print, as the user wrote them."""
    label: str | None = None
    blocks = 1
    gives_columns = True

    @property
    def stats(self) -> Any:  # type: ignore[override]
        return self.models[0].stats

    @property
    def groups(self) -> tuple[str | None, ...]:  # type: ignore[override]
        return tuple(dict.fromkeys(one.group for one in self.models))

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        made = [_Rows(body, one, scope, self) for one in self.models]
        for one in made:
            one.check()
        self._notes(body, made)
        rows: dict[Hashable, tuple[int, Line]] = {}
        order: list[list[Hashable]] = []
        for group in self.groups:
            order.append([])
            for one in made:
                for found, line in one.rows() if one.step.group == group else ():
                    key = (found.block, found.indent, found.label, found.level,
                           found.at)  # fmt: skip
                    order[-1].append(key)
                    _, whole = rows.setdefault(key, (found.indent, line))
                    if whole is not line:
                        whole.cells |= line.cells
                        whole.numbers |= line.numbers
                        whole.why |= line.why
        in_order = sorted(_merged(order), key=self._place)
        return nested(
            [rows[key] for key in in_order], self.label, made[0].by_visit,
            body.table.sets_apart,
        )  # fmt: skip

    def _place(self, key: Any) -> int:
        """The adjusted means of an interaction stand last."""
        order = ["*".join(term) for term in self.shown]
        return order.index(key[0]) if key[0] in order else len(order)

    def _notes(self, body: Body, made: Sequence[_Rows]) -> None:
        _note_subjects(body, made)
        said: dict[tuple[str, bool], dict[str | None, None]] = {}
        for one in made:
            for note in one.notes():
                said.setdefault(note, {})[one.step.group] = None
        for (text, of_model), groups in said.items():
            some = of_model and len(groups) < len(self.groups)
            body.board.note(f"{', '.join(map(str, groups))}: {text}" if some else text)


def _merged(lists: Iterable[Sequence[Hashable]]) -> list[Hashable]:
    """All rows once. A new one stands before the row that follows it in its model."""
    out: list[Hashable] = []
    for keys in lists:
        for i, key in enumerate(keys):
            if key not in out:
                after = (out.index(k) for k in keys[i + 1 :] if k in out)
                out.insert(next(after, len(out)), key)
    return out


def _note_subjects(body: Body, made: Sequence[_Rows]) -> None:
    """One note for all models: results of other subjects do not compare."""
    used = [one.subjects() for one in made]
    if all(np.array_equal(used[0], own) for own in used):
        made[0].note_subjects(group=False)
        return
    counts: dict[str | None, list[int]] = {}
    for one, own in zip(made, used, strict=True):
        counts.setdefault(one.step.group, []).append(len(own))
    each = ", ".join(
        f"{group} {min(n)}" + f" to {max(n)}" * (min(n) < max(n))
        for group, n in counts.items()
    )
    name = made[0].name(group=False)
    lost = {text: None for one in made for text in one.missing()}
    rest = f"{each}, of {many(made[0].whole(), 'subject')}." + (
        f" Missing values: {', '.join(lost)}." if lost else ""
    )
    text = f"The models{NAMES} do not have the same subjects: {rest}"
    body.board.note_subjects(name, text, text)


# ---- what was asked


def read_models(
    records: Records, kind: Any, estimates: Any = None, **said: Any
) -> list[Model | Models]:
    """One step for each outcome."""
    return [
        _of_one_outcome(records, kind, estimates, {**said, **own})
        for own in _outcomes(records, kind, said)
    ]


def _outcomes(
    records: Records, kind: Any, said: Mapping[str, Any]
) -> list[dict[str, Any]]:
    """The words of each outcome, and its name above its rows."""
    word = "event" if said["value"] is None else "value"
    values = said[word]
    if isinstance(values, str) or not isinstance(values, Sequence):
        return [{word: _event(records, kind, values)} if word == "event" else {}]
    if not values:
        return [{word: None}]
    if word == "value":
        values = _names(values, "value=")
    elif wrong := [v for v in values if not isinstance(v, str | Mapping)]:
        raise InputError(
            f"event=: in a list write names of variables, not {wrong[0]!r}. For a "
            "variable that is not yes and no write its value: "
            'event=["cured", {"status": "dead"}].'
        )
    if twice := [v for i, v in enumerate(values) if v in values[:i]]:
        raise InputError(f"{word}=: {twice[0]} is listed twice.")
    if said["label"] is not None:
        raise InputError(
            f"add_model(): label=False with several outcomes in {word}= would leave "
            "them without their names. Leave it out."
        )
    if word == "value":
        return [{"value": v, "label": records.label(v)} for v in values]
    events = [_event(records, kind, one) for one in values]
    return [
        {
            "event": event,
            "label": records.label(one) if isinstance(one, str)
            else ", ".join(in_words(one, records)),
        }
        for one, event in zip(values, events, strict=True)
    ]  # fmt: skip


def _event(records: Records, kind: Any, said: Any) -> Any:
    """``"RESP24"``, a variable of yes and no: ``{"RESP24": ["Y"]}``."""
    if not isinstance(said, str) or str(kind).strip().lower() != "logistic":
        return said
    codes, values = records.codes(said, "event=")
    here = [values[i] for i in np.unique(codes[records.kept & (codes >= 0)])]
    here.sort(key=str)
    yes = [v for v in here if str(v).lower() in YES]
    other = [v for v in here if v not in yes and str(v).lower() not in NO]
    if other:
        raise InputError(
            f"event=: {said} holds {listed([*map(repr, here[:5])])}, and that is not "
            "yes and no. Write the value that means it happened, for example "
            f"event={{{said!r}: {[*other, *yes][-1]!r}}}."
        )
    if not yes:
        raise InputError(f"event=: {said} has no yes, so nobody has the event.")
    return {said: yes}


def _of_one_outcome(
    records: Records, kind: Any, estimates: Any, said: dict[str, Any]
) -> Model | Models:
    groups: dict[str, list[Any]] = {}
    """The label of each group, and the predictors of its models."""
    if isinstance(said["predictors"], Mapping):
        groups = {name: [own] for name, own in _named(said["predictors"], estimates)}
        every = dict.fromkeys(p for (own,) in groups.values() for p in own)
        said = {**said, "predictors": [*every]}
    whole = read_model(records, kind, **said)
    for word in _estimates(estimates) if estimates is not None else ():
        groups[ESTIMATES[word]] = [said["predictors"]] if word == "adjusted" else (
            _each_alone(whole))  # fmt: skip
    if not groups:
        return whole
    models = [
        replace(
            read_model(records, kind, **_words_for(records, whole, said, name, own)),
            slopes=whole.slopes, stats=whole.stats,
        )
        for name, each in groups.items() for own in each
    ]  # fmt: skip
    return Models(models=tuple(models), label=whole.label, shown=whole.shown)


def _named(said: Mapping[Any, Any], estimates: Any) -> Iterator[tuple[str, list[str]]]:
    """``{"Model 1": ["ARM"], "Model 2": ["ARM", "AGE"]}``."""
    if estimates is not None:
        raise InputError(
            "estimates=: predictors= names the models already, and the estimates of a "
            "model with one predictor are crude. Leave estimates= out."
        )
    for name, own in said.items():
        if not isinstance(name, str) or not name.strip():
            raise InputError(
                "predictors=: write the name of each model as a text, "
                f'predictors={{"Model 1": [...], "Model 2": [...]}}, not {name!r}.'
            )
        if not (names := _names(own, "predictors=")):
            raise InputError(f"predictors=: the model {name!r} has no predictor.")
        yield name, names


def _estimates(said: Any) -> list[str]:
    words = [said] if isinstance(said, str) else said
    if not isinstance(words, Sequence) or not words or any(
        not isinstance(x, str) or x not in ESTIMATES for x in words
    ):  # fmt: skip
        raise InputError(
            'estimates=: write "crude" for each predictor in a model of its own, '
            '"adjusted" for one model with all of them, or both, '
            f'estimates=["crude", "adjusted"], not {said!r}.'
        )
    if len({*words}) < len(words):
        raise InputError(f"estimates=: {words[0]!r} stands there twice.")
    return [*words]


def _each_alone(whole: Model) -> list[list[str]]:
    """The predictors of the crude models."""
    if whole.kind == "mmrm":
        raise InputError(
            'estimates=: a model "mmrm" always needs the visit beside the treatment, '
            "so no predictor can stand alone. Leave estimates= out."
        )
    if both := next((t for t in whole.shown if len(t) > 1), None):
        raise InputError(
            f"estimates=: the interaction {'*'.join(both)} needs its predictors in the "
            'same model, so it has no crude estimate. Leave it or "crude" out.'
        )
    return [[name] for (name,) in whole.shown]


def _words_for(
    records: Records, whole: Model, said: Mapping[str, Any], group: str, own: Any
) -> dict[str, Any]:
    """The words of the step that are about the predictors of this model."""
    own = _names(own, "predictors=")
    here = {c for one in own for c in _split(records, one)}
    out = {**said, "predictors": own, "group": group}
    for word in ("reference", "per"):
        out[word] = {k: v for k, v in (said[word] or {}).items() if k in here} or None
    if said["classes"] is not None:
        out["classes"] = [c for c in _names(said["classes"], "classes=") if c in here]
    if said["show"] is not None:
        terms = [{*term} for term in parse_terms(own, here)]
        out["show"] = [
            one for one in _names(said["show"], "show=") if {*_parts(one)} in terms
        ]
        if not out["show"]:
            raise InputError(
                f"show=: the model {group!r} has none of these predictors, so its "
                "columns would be empty. Leave this model out."
            )
    return out


__all__ = ["Model", "Models", "read_models"]
