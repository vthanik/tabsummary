"""``ts.model``: what every predictor does, as a table.

The numbers come from ``ts.stat``. Here the words of the call are read, checked and
turned into the rows of the table. A model that was fitted with another package goes
the same way: see ``_fitted.py``.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import cache, partial
from typing import Any, Literal, NoReturn, Self

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._adjust import Mmrm
from ._ask import Ask, ask, event_of, named
from ._board import Board, Column, Have, Row, RowsBehind
from ._data import Data, Mask, is_frame, same_value
from ._errors import InputError, nearest, one_of, warn
from ._groups import Level, People, levels_of, many, unnamed
from ._names import in_text
from ._result import Result
from ._steps import Look, Step, star_limits
from ._words import Pattern
from .stat._answer import AS_NUMBER

FittedModel = Any
"""A model of ``statsmodels``, ``lifelines`` or ``ts.stat`` that is already fitted.

The type is open, because these packages are optional and are not loaded here.
"""

Term = tuple[str, ...]


# ---- the kinds


@dataclass(frozen=True)
class Kind:
    """A kind of model with its special options: ``ts.cox(ties="exact")``.

    The one of an MMRM is `ts.mmrm`, which ``.compare()`` takes too.
    """

    name: str
    options: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class About:
    """What a kind needs, and how its numbers are called."""

    needs: tuple[str, ...]
    measure: str
    also: tuple[str, ...] = ()
    mean: str = "Adjusted mean"
    has_events: bool = True
    has_means: bool = True

    @property
    def has_fitted(self) -> bool:
        """Is there an expected value for every row?"""
        return self.has_means


KINDS: dict[str, About] = {
    "logistic": About(("event",), "odds ratio", mean="Adjusted %"),
    "cox": About(("time", "event"), "hazard ratio", ("strata",), has_means=False),
    "linear": About(("value",), "difference", has_events=False),
    "mmrm": About(("value", "time", "id"), "difference", has_events=False),
    "ordinal": About(("value",), "odds ratio", has_events=False, has_means=False),
    "poisson": About(("value",), "rate ratio", ("exposure",), "Adjusted rate"),
    "negative binomial": About(
        ("value",), "rate ratio", ("exposure",), "Adjusted rate"
    ),
}
LOGARITHMS = About(
    ("value",), "mean ratio", mean="Adjusted geometric mean", has_events=False
)
"""``ts.linear(log=True)``."""
OUTCOME = ("value", "event", "time", "strata", "exposure", "empty")
"""Words that fit some kinds only. ``empty=`` belongs to ``event=``."""


def logistic(
    *,
    method: Literal["maximum likelihood", "firth"] = "maximum likelihood",
    ci: Literal["wald", "profile"] = "wald",
    test: Literal["wald", "likelihood ratio"] = "wald",
    weights: Literal["equal", "observed"] = "equal",
) -> Kind:
    """Set options of a logistic model: ``kind=ts.logistic(method="firth")``.

    Args:
        method: Estimation method. ``"firth"`` is a penalized likelihood, suitable for
            rare events or a group without any event.
        ci: Method of the confidence intervals. ``"profile"`` uses the profile
            likelihood, which is more accurate in small samples.
        test: Test of each predictor, which ``.p_values()`` shows.
        weights: Weight of the categories of the other predictors in adjusted
            percentages. ``"equal"``: the same weight for each category.
            ``"observed"``: the frequency of the category in the data.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [52, 58, 61, 66, 70, 74], "died": [0, 0, 0, 1, 1, 1]}
        ... )
        >>> firth = ts.logistic(method="firth")
        >>> table = ts.model(people, kind=firth, event={"died": 1}, predictors=["age"])
        >>> table.cell("age", "Odds ratio")
        '1.31 (0.88, 1.97)'
    """
    return Kind(
        "logistic", {"method": method, "ci": ci, "test": test, "weights": weights}
    )


def cox(
    *,
    ties: Literal["efron", "breslow", "exact", "discrete"] = "efron",
    ci: Literal["wald", "profile"] = "wald",
    test: Literal["wald", "likelihood ratio"] = "wald",
    robust: bool = False,
) -> Kind:
    """Set options of a Cox model: ``kind=ts.cox(ties="breslow")``.

    Args:
        ties: Handling of tied event times. ``"exact"`` assumes that the true times
            differ but their order is unknown, ``"discrete"`` that they are equal.
        ci: Method of the confidence intervals. ``"profile"`` uses the profile
            likelihood, which is more accurate in small samples.
        test: Test of each predictor, which ``.p_values()`` shows.
        robust: If ``True``, uses robust standard errors for data with several rows for
            a subject. Requires ``id`` in `ts.model`.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [52, 61, 66, 74], "months": [9, 5, 11, 3], "died": [0, 1, 1, 1]}
        ... )
        >>> table = ts.model(
        ...     people, kind=ts.cox(ties="breslow"), time="months", event={"died": 1},
        ...     predictors=["age"],
        ... )
        >>> table.cell("age", "Hazard ratio")
        '1.19 (0.87, 1.64)'
    """
    return Kind("cox", {"ties": ties, "ci": ci, "test": test, "robust": robust})


def about_of(kind: str, ratios: bool) -> About:
    """``ratios``: does a linear model show ratios, because it is one of logarithms?"""
    return LOGARITHMS if kind == "linear" and ratios else KINDS[kind]


def linear(
    *, weights: Literal["equal", "observed"] = "equal", log: bool = False
) -> Kind:
    """Set options of a linear model: ``kind=ts.linear(weights="observed")``.

    Args:
        weights: Weight of the categories of the other predictors in adjusted
            means. ``"equal"``: the same weight for each category.
            ``"observed"``: the frequency of the category in the data.
        log: If ``True``, fits the logarithms of ``value``, for example of drug
            concentrations. The table then shows adjusted geometric means and their
            ratios. All values must be above 0.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({
        ...     "sex": ["f", "f", "f", "m", "m", "f"],
        ...     "arm": ["A", "A", "A", "A", "B", "B"],
        ...     "weight": [61, 64, 63, 80, 78, 60],
        ... })
        >>> table = ts.model(
        ...     people, kind=ts.linear(weights="observed"), value="weight",
        ...     predictors=["arm", "sex"], means="arm",
        ... )
        >>> table.cell("A", "Adjusted mean")
        '68.5 (66.4, 70.5)'
    """
    return Kind("linear", {"weights": weights, "log": log})


def ordinal(
    *,
    ci: Literal["wald", "profile"] = "wald",
    test: Literal["wald", "likelihood ratio"] = "wald",
) -> Kind:
    """Set options of an ordinal logistic model: ``kind=ts.ordinal(ci="profile")``.

    Args:
        ci: Method of the confidence intervals. ``"profile"`` uses the profile
            likelihood, which is more accurate in small samples.
        test: Test of each predictor, which ``.p_values()`` shows.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [52, 58, 61, 66, 70, 74], "pain": [0, 1, 0, 2, 1, 2]}
        ... )
        >>> profile = ts.ordinal(ci="profile")
        >>> table = ts.model(people, kind=profile, value="pain", predictors=["age"])
        >>> table.cell("age", "Odds ratio")
        '1.32 (1.01, 2.17)'
    """
    return Kind("ordinal", {"ci": ci, "test": test})


def poisson(
    *,
    scale: Literal["pearson", "deviance"] | None = None,
    test: Literal["wald", "likelihood ratio"] = "wald",
    weights: Literal["equal", "observed"] = "equal",
) -> Kind:
    """Set options of a Poisson model: ``kind=ts.poisson(scale="pearson")``.

    Args:
        scale: Statistic that estimates how much more the counts vary than a Poisson
            model allows (overdispersion). The intervals then become wider. Default: no
            correction.
        test: Test of each predictor, which ``.p_values()`` shows.
        weights: Weight of the categories of the other predictors in adjusted
            rates. ``"equal"``: the same weight for each category.
            ``"observed"``: the frequency of the category in the data.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [52, 58, 61, 66, 70, 74], "falls": [0, 3, 0, 1, 9, 2]}
        ... )
        >>> wide = ts.poisson(scale="pearson")
        >>> table = ts.model(people, kind=wide, value="falls", predictors=["age"])
        >>> table.cell("age", "Rate ratio")
        '1.09 (0.93, 1.28)'
    """
    return Kind("poisson", {"scale": scale, "test": test, "weights": weights})


def negative_binomial(
    *,
    test: Literal["wald", "likelihood ratio"] = "wald",
    weights: Literal["equal", "observed"] = "equal",
) -> Kind:
    """Set options of a negative binomial model.

    For example ``kind=ts.negative_binomial(test="likelihood ratio")``.

    Args:
        test: Test of each predictor, which ``.p_values()`` shows.
        weights: Weight of the categories of the other predictors in adjusted
            rates. ``"equal"``: the same weight for each category.
            ``"observed"``: the frequency of the category in the data.

    Returns:
        A value for the ``kind`` parameter of `ts.model`.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [52, 58, 61, 66, 70, 74], "falls": [0, 3, 0, 1, 9, 2]}
        ... )
        >>> kind = ts.negative_binomial(test="likelihood ratio")
        >>> table = ts.model(people, kind=kind, value="falls", predictors=["age"])
        >>> table.p_values().cell("age", "Overall p")
        '0.158'
    """
    return Kind("negative binomial", {"test": test, "weights": weights})


# ---- the call

WORDS: dict[str, Any] = {
    "kind": None, "value": None, "event": None, "time": None, "predictors": None,
    "reference": None, "per": None, "alone": False, "means": None, "strata": None,
    "exposure": None, "empty": None, "show": None, "fitted": False,
}  # fmt: skip


def model(
    data: IntoDataFrame | FittedModel,
    *,
    kind: str | Kind | Mmrm | None = None,
    value: str | None = None,
    event: Mapping[str, Any] | None = None,
    time: str | None = None,
    predictors: Sequence[str] | Mapping[str, str] | None = None,
    reference: Mapping[str, Any] | None = None,
    per: Mapping[str, float] | None = None,
    alone: bool = False,
    means: str | None = None,
    strata: str | Sequence[str] | None = None,
    exposure: str | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float | None = None,
    show: str | Sequence[str] | None = None,
    fitted: bool = False,
) -> ModelResult:
    """Fit a regression model and show the effect of each predictor.

    Fits logistic, Cox, linear, ordinal, Poisson, negative binomial and repeated
    measures (MMRM) models. It can also show a model that you fitted with
    ``statsmodels`` or ``lifelines``.

    Args:
        data: Either the data for the model, or a model that is already fitted.
            - A data frame with one row for each subject. For ``kind="mmrm"`` it has one
              row for each visit of a subject. Rows with a missing outcome or predictor
              are left out, and a note counts them.
            - A fitted model from ``statsmodels``, ``lifelines`` or ``ts.stat``. The
              table shows its results. For the first two you can also pass ``labels``,
              ``per``, ``reference``, ``confidence``, ``kind`` and ``show``; for
              ``ts.stat``, ``labels``, ``means`` and ``show``.
        kind: Type of model: ``"logistic"``, ``"cox"``, ``"linear"``, ``"mmrm"``,
            ``"ordinal"``, ``"poisson"`` or ``"negative binomial"``. For options, use
            the function of the model, such as ``ts.logistic(method="firth")``.
        value: Column with the outcome, for ``"linear"``, ``"mmrm"``, ``"ordinal"``,
            ``"poisson"`` and ``"negative binomial"``.
        event: Condition that defines the event, for ``"logistic"`` and ``"cox"``, for
            example ``event={"died": 1}``. All other rows have no event.
        time: Depends on the type of model:
            - ``"cox"``: column with the time to the event or to the last contact. Any
              unit, but not negative.
            - ``"mmrm"``: column with the visit, ``time="AVISIT"``.
        predictors: Columns that explain the outcome. All of them enter the model
            together, so each effect is adjusted for the others.
            - A list of columns, for example ``["age", "smokes"]``.
            - A dictionary with your own labels, for example ``{"age": "Age (years)"}``.
            - Two predictors and their interaction, for example ``["smokes*race"]``.
              ``"smokes:race"`` is the interaction without the main effects, which is
              seldom useful.
        reference: Reference category of each predictor, for example
            ``reference={"race": "White"}``. Default: the first category in the table,
            and ``False`` for a column of ``True`` and ``False``. A numeric column that
            you name here becomes a category: ``{"ecog": 0}``.
        per: Size of the increase to which the effect of a numeric predictor refers. For
            example, ``per={"age": 10}`` shows the effect of 10 years. Default: 1. The
            p-value does not change.
        alone: If ``True``, shows two sets of columns: "Alone" with one model for each
            predictor (univariable), and "Together" with all predictors in one model
            (multivariable). Both use the same rows. Not available for ``"mmrm"`` or
            with an interaction.
        means: Predictor for which adjusted means (least squares means) are added, for
            example ``means="TRT01P"``.
        strata: Strata of a Cox model: one column, ``strata="ecog"``, or several,
            ``strata=["sex", "stage"]``. Subjects are compared only within the same
            stratum, and the table shows no effect for these columns. Use it for the
            stratification factors of the randomization, or for a predictor with
            non-proportional hazards.
        exposure: Column with the time under observation, for ``"poisson"`` and
            ``"negative binomial"``. The model then compares rates, not counts. Its unit
            is the unit of the rate: years give events per year. It must be greater than
            0 in every row. Leave it out only if all subjects were observed for the same
            time.
        id: Column that identifies the subject, for example ``id="USUBJID"``. Required
            for ``"mmrm"`` and for ``ts.cox(robust=True)``. Not needed after
            ``ts.subject_data``.
        where: Selects rows of the data. Default: all rows. For example
            ``{"SEX": "F"}``.
        levels: Order and names of the categories of a column. For example
            ``{"race": ["White", "Black", "Other"]}``.
        empty: Meaning of an empty cell in the column of ``event``.
        labels: Labels for your columns, in the table and in the notes, for example
            ``labels={"age": "Age (years)"}``. A label in ``predictors`` takes
            precedence. Not needed if the data frame has its labels in
            ``data.attrs["labels"]``.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. Default: 0.95. For a model of
            ``ts.stat``, set it there.
        show: Predictors that the table shows, one or several, for example
            ``show=["TREATMENT"]``. The others stay in the model, and a note names them.
            Default: all predictors.
        fitted: If ``True``, also computes the fitted value of each row, with its
            interval and the residual, in ``.tables["fitted"]``. The table itself does
            not change. Not available for ``"cox"`` and ``"ordinal"``.

    Returns:
        A `Result` with the effect of each predictor and its confidence interval.
        ``.p_values()`` adds a test for each predictor, ``.plot()`` draws a forest plot,
        and ``.tables`` lists all other results, such as ``.tables["odds ratios"]``.
        ``.tables["fit"]`` has R squared and, of a logistic model, the area under the
        ROC curve. ``.tables["estimates"]`` of a linear model has the variance inflation
        ``vif``. A predictor with several columns, such as a category with three levels,
        has one for all of them, the generalized one.

    Raises:
        InputError: A column does not exist, a parameter that the model requires is
            missing, or a parameter does not apply to this type of model.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {
        ...         "better": ["Yes", "No", "Yes", "Yes", "No", "No", "Yes", "No"],
        ...         "arm": ["A", "A", "A", "A", "B", "B", "B", "B"],
        ...     }
        ... )
        >>> answer = ts.model(
        ...     people,
        ...     kind="logistic",
        ...     event={"better": "Yes"},
        ...     predictors=["arm"],
        ...     reference={"arm": "B"},
        ... )
        >>> answer.cell("A", "Odds ratio")
        '9.00 (0.37, 220.93)'
    """
    said: dict[str, Any] = {
        "kind": kind, "value": value, "event": event, "time": time,
        "predictors": predictors, "reference": reference, "per": per, "alone": alone,
        "means": means, "strata": strata, "exposure": exposure, "empty": empty,
        "show": show, "fitted": fitted,
    }  # fmt: skip
    if not is_frame(data):
        from ._fitted import read_fitted

        more = {"id": id, "where": where, "levels": levels}
        question = read_fitted(data, said | more, labels, confidence)
    else:
        table = Data(data, labels)
        table = table.keep(table.where(where))
        question = ask(
            "model", table, People(table), levels=levels,
            confidence=0.95 if confidence is None else confidence, id_column=id, **said,
        )  # fmt: skip
    return ModelResult(make, question, Look())


KEPT = (
    "precision", "zero", "no value", "decimal mark", "texts", "abbreviations", "theme",
)  # fmt: skip
"""The steps of ``subject_data`` that a model knows too."""


def of_subjects(question: Ask, id: str | None, look: Look) -> ModelResult:
    """The model of ``subject_data(...).model(...)``.

    It has only these subjects, and what is known of them is added to the rows of
    another table.
    """
    people = question.people
    inside = question.rows.subject >= 0
    if people.by:
        inside = inside & np.any(question.rows.groups, axis=0)
    data, subject = question.data, question.rows.subject[inside]
    kept, levels = data.keep(inside), question.levels
    if not question.same_table:
        names = _names_said(question.options)
        kept, levels = _with_subjects(kept, subject, people, names, levels)
    new = replace(
        question, data=kept, people=People(kept), memo={}, lost=[*people.notes],
        levels=levels,
        options={**question.options, "id_column": id or people.id},
    )  # fmt: skip
    keep = tuple(s for s in look.steps if s.kind in KEPT)
    return ModelResult(make, new, Look(keep))


def _names_said(options: Mapping[str, Any]) -> list[str]:
    """All columns that a call may mean."""
    out = [p for one in _listed(options["predictors"]) for p in _parts(one)]
    out += [*(options["reference"] or {}), *_listed(options["strata"])]
    out += [o for o in (options["exposure"], options["time"]) if isinstance(o, str)]
    return list(dict.fromkeys(out))


def _with_subjects(
    data: Data, subject: Any, people: People, names: list[str], levels: Any
) -> tuple[Data, dict[str, Any]]:
    """The columns that only the subjects have, and the order of their values."""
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
        if name not in order and not (table.is_number(name) or table.is_date(name)):
            shown = [one for one in levels_of(table, name) if one.mask[at].any()]
            kinds = table.codes(name)[1]
            order[name] = {
                one.label: [v for v, hit in zip(kinds, one.hits, strict=False) if hit]
                for one in shown
            }
    frame = data.frame.with_columns(*columns)
    return Data(frame.to_native(), {**table.labels, **data.labels}), order


def _listed(what: Any) -> list[str]:
    if what is None:
        return []
    return [what] if isinstance(what, str) else [str(one) for one in what]


def _parts(term: str) -> Term:
    return tuple(p.strip() for p in re.split(r"[*:]", term))


# ---- read the question


@dataclass
class Read:
    """The words of the call, checked, and the columns as the model needs them."""

    kind: str
    options: dict[str, Any]
    about: About
    predictors: list[str]
    labels: dict[str, str]
    """How columns, and whole interactions, print."""
    columns: dict[str, Any]
    """What the model gets: a text for each level, or the numbers."""
    levels: dict[str, list[str]]
    reference: dict[str, str]
    per: dict[str, float]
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

    def label(self, name: str) -> str:
        return self.labels.get(name) or name


def _stop_kind(kind: Any) -> NoReturn:
    lines = "; ".join(
        f"{name!r} needs {' and '.join(f'{w}=' for w in about.needs)}"
        for name, about in KINDS.items()
    )
    near = nearest(kind, KINDS) if isinstance(kind, str) else ""
    first = f"{kind!r} is not known. {near} " if kind is not None else ""
    first = first if near.startswith("Did") or kind is None else f"{kind!r}? "
    raise InputError(f"kind=: {first}Say what kind of model: {lines}.")


def _check_words(kind: Kind, said: Mapping[str, Any], id: str | None) -> None:
    about = KINDS[kind.name]
    fits = {*about.needs, *about.also}
    fits |= {"empty"} if "event" in fits else set()
    needs = " and ".join(f"{w}=" for w in (*about.needs, "predictors"))
    also = [f"{w}=" for w in about.also]
    may = f" It can also have {' and '.join(also)}." if also else ""
    for word in OUTCOME:
        if said.get(word) is not None and word not in fits:
            raise InputError(
                f"{word}= does not fit kind={kind.name!r}. "
                f"This kind needs {needs}.{may}"
            )
    if said.get("fitted") and not about.has_fitted:
        raise InputError(
            f"fitted=: kind={kind.name!r} has no expected value for a row, only "
            f"{about.measure}s. Leave it out."
        )
    for word in about.needs:
        if (id if word == "id" else said.get(word)) is None:
            hint = _HELP[kind.name, word] if (kind.name, word) in _HELP else _HELP[word]
            raise InputError(f"kind={kind.name!r} needs {word}=: {hint}")
    if not said.get("predictors"):
        raise InputError(
            "predictors=: name the columns that may explain the outcome, for example "
            'predictors=["age", "sex"].'
        )


_HELP: dict[Any, str] = {
    "event": 'the column and the value that mean it happened, {"died": 1}.',
    "value": "the column with the outcome.",
    "time": "the column with the time to the event or to the end.",
    "id": "the column that names the subject.",
    ("mmrm", "time"): "the column with the visit.",
}


def read(ask: Ask) -> Read:
    """What the question means. Read once."""
    out: Read = ask.once("read", lambda: _read(ask))
    return out


def _read(ask: Ask) -> Read:
    said, data = ask.options, ask.data
    kind = said["kind"]
    if isinstance(kind, str):
        kind = Kind(kind)
    if isinstance(kind, Mmrm):
        kind = Kind("mmrm", {"covariance": kind.covariance, "df": kind.df})
    if not isinstance(kind, Kind) or kind.name not in KINDS:
        _stop_kind(kind.name if isinstance(kind, Kind) else kind)
    id = said.get("id_column")
    _check_words(kind, said, id)
    predictors = said["predictors"]
    own = (
        {str(k): str(v) for k, v in predictors.items()}
        if isinstance(predictors, Mapping)
        else {}
    )
    out = Read(
        kind.name, dict(kind.options),
        about_of(kind.name, bool(kind.options.get("log"))), _listed(predictors),
        {n: data.label(n) for n in data.names} | own, {}, {}, {},
        dict(said["per"] or {}),
    )  # fmt: skip
    for one in out.predictors:
        if one in data.names and not {*_parts(one)} <= {one, *data.names}:
            sign = "*" if "*" in one else ":"
            raise InputError(
                f"predictors=: {one!r} has a {sign!r} in its name, and that joins two "
                "predictors here. Give the column another name first; labels= can "
                "still print the old one."
            )
    if id is not None and data.frame[data.need(id, "id=")].n_unique() < data.count:
        out.row = "record"
    names = [p for one in out.predictors for p in _parts(one)]
    for name in names:
        data.need(name, "predictors=")
    if kind.name == "mmrm":
        out.visit = data.need(said["time"], "time=")
    extra = [one for one in (out.visit, out.options.get("group")) if one]
    for name in extra:
        data.need(name, "group=")
    for word, chosen in (("reference", said["reference"]), ("per", said["per"])):
        for name in chosen or {}:
            if name not in names:
                raise InputError(
                    f"{word}=: {name!r} is not one of the predictors. "
                    + nearest(name, dict.fromkeys(names), "They are")
                )
    if said["means"] is not None:
        for name in _parts(str(said["means"])):
            if name not in names:
                raise InputError(
                    f"means=: {name!r} is not one of the predictors. "
                    + nearest(name, dict.fromkeys(names), "They are")
                )
    for name in dict.fromkeys([*names, *extra]):
        _column(ask, out, name, name in extra)
    if id is not None:
        out.id = data.need(id, "id=")
        out.columns.setdefault(id, data.values(id))
    _outcome(ask, out, kind.name)
    return out


def _column(ask: Ask, out: Read, name: str, category: bool) -> None:
    """One predictor: the numbers, or a text for each level."""
    data, said = ask.data, ask.options
    reference = said["reference"] or {}
    means = _parts(str(said["means"])) if said["means"] else ()
    category = category or name in reference or name in ask.levels or name in means
    if not category and data.is_number(name) and not data.is_yes_no(name):
        numbers = data.floats(name, "predictors=")
        out.columns[name] = [None if math.isnan(v) else float(v) for v in numbers]
        out.empty_cells[out.label(name)] = int(np.isnan(numbers).sum())
        return
    if not category and data.is_date(name):
        raise InputError(
            f"predictors=: {name} is a date. Make a number of it first, for example "
            "the days since the start."
        )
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
        out.reference[name] = _reference(data, name, levels, reference[name])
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


def _reference(data: Data, name: str, levels: list[Level], want: Any) -> str:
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
    names = [one.label for one in levels]
    close = nearest(want, names)
    close = f"{close} " if close.startswith("Did") else ""
    raise InputError(
        f"reference=: {name} has no {want!r}. {close}It has {', '.join(names)}."
    )


def _outcome(ask: Ask, out: Read, kind: str) -> None:
    said, data = ask.options, ask.data
    if kind == "cox":
        name, label = _one_name(said["time"], data, "time=")
        time = data.times(name)
        out.outcome.append(time)
        out.empty_cells[label] = int(np.isnan(time).sum())
        if strata := _listed(said["strata"]):
            for one in strata:
                out.columns.setdefault(data.need(one, "strata="), data.values(one))
                out.empty_cells[out.label(one)] = int((data.codes(one)[0] < 0).sum())
            out.words["strata"] = strata
            shown = " and ".join(map(out.label, strata))
            out.notes.append(f"Stratified by {shown}.")
    if "event" in out.about.needs:
        happened, known = _event(ask, out)
        out.outcome.append(
            [int(h) if k else None for h, k in zip(happened, known, strict=True)]
        )
    if "value" in out.about.needs:
        name, label = _one_name(said["value"], data, "value=")
        out.outcome_label = label
        out.empty_cells[label] = int((data.codes(name)[0] < 0).sum())
        if kind == "ordinal":
            _ordered(ask, out, name)
        else:
            out.outcome.append(data.floats(name, "value="))
    if said["exposure"] is not None:
        name, label = _one_name(said["exposure"], data, "exposure=")
        out.words["exposure"] = data.floats(name, "exposure=")
        out.empty_cells[label] = int((data.codes(name)[0] < 0).sum())


def _one_name(what: Any, data: Data, word: str) -> tuple[str, str]:
    found = named(what, data, word)
    if len(found) != 1:
        raise InputError(f"{word}: name one column.")
    return next(iter(found.items()))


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


def _event(ask: Ask, out: Read) -> tuple[Mask, Mask]:
    """Where it happened, and where the data say if it did."""
    data, event, empty = ask.data, ask.options["event"], ask.options["empty"]
    happened, known, gone = event_of(data, event, empty)
    for name, count in gone.items():
        out.empty_cells[out.label(name)] = count
    if empty:
        out.notes.append("Missing values are counted as no event.")
    return happened, known


# ---- the fits


def fit(
    said: Read,
    confidence: float,
    means: str | None = None,
    *,
    rows: Mask | None = None,
    predictors: list[str] | None = None,
    **more: Any,
) -> Any:
    """The model. ``rows``: only these. ``predictors``: only these."""
    from . import stat

    predictors = said.predictors if predictors is None else predictors
    names = {p for one in predictors for p in _parts(one)}
    names |= {one for one in (said.visit, said.options.get("group")) if one}

    def pick(values: Any) -> Any:
        if rows is None:
            return values
        return [v for v, r in zip(values, rows, strict=True) if r]

    data = {k: pick(v) for k, v in said.columns.items()}
    words: dict[str, Any] = {
        "levels": {
            k: [one for one in v if one in {*data[k]}]
            for k, v in said.levels.items()
            if k in names
        },
        "reference": {k: v for k, v in said.reference.items() if k in names},
        "per": {k: v for k, v in said.per.items() if k in names},
        "means": means, "confidence": confidence, "id": said.id,
        **said.options, **said.words, **more,
    }  # fmt: skip
    if "exposure" in words:
        words["exposure"] = pick(words["exposure"])
    if said.visit is not None:
        words["time"] = said.visit
    function = {
        "logistic": stat.logistic, "cox": stat.cox, "linear": stat.linear,
        "ordinal": stat.ordinal, "poisson": stat.poisson, "mmrm": stat.mmrm,
        "negative binomial": stat.negative_binomial,
    }[said.kind]  # fmt: skip
    try:
        return function(*map(pick, said.outcome), data, predictors, **words)
    except InputError as error:
        raise InputError(_in_our_words(str(error))) from None


def _in_our_words(text: str) -> str:
    """Hints of ``ts.stat`` name its own words. In a table they stand in ``kind=``."""
    text = re.sub(r"(?<!\w)method='firth'", "kind=ts.logistic(method='firth')", text)
    text = re.sub(
        r"(?<!\w)covariance='([^']+)'", r"kind=ts.mmrm(covariance='\1')", text
    )
    return text


_HINT = re.compile(r"[^.]*(?:\w+=|ts\.\w|Leave one out|Take out|Keep one row)[^\n]*")
"""A sentence for the one who writes the program, not for the reader."""


# ---- what the table shows


@dataclass(frozen=True)
class Known:
    """A model as the table needs it, whoever has fitted it."""

    kind: str
    measure: str
    confidence: float
    terms: tuple[Term, ...]
    levels: Mapping[str, tuple[str, ...]]
    reference: Mapping[str, str]
    parts: tuple[tuple[str, tuple[Any, ...]], ...]
    """The rows that print, for "Alone" and "Together"."""
    n: int
    events: int | None
    counts: Mapping[tuple[str, str], tuple[int, int | None]] = field(
        default_factory=dict
    )
    means: tuple[Any, ...] = ()
    notes: tuple[str, ...] = ()
    places: _print.Places = field(default_factory=lambda: _print.Places(0, 1))
    mean_places: _print.Places = field(default_factory=lambda: _print.Places(0, 1))
    fit: Any = None
    visits: tuple[str, str] | None = None
    """For an MMRM: the column with the visit, and the category that is compared."""
    visit_counts: Mapping[tuple[str, str], int] = field(default_factory=dict)
    count_at: Callable[[Sequence[Any]], tuple[int, int | None]] | None = None
    """Rows and events where every one of these pairs of column and level holds."""
    tables: Mapping[str, Any] = field(default_factory=dict)
    not_made: Mapping[str, Any] = field(default_factory=dict)
    tests: Callable[[str], Mapping[str, tuple[Any, ...]]] | None = None
    """The type 3 tests of each part, by the way to test."""

    @property
    def about(self) -> About:
        return about_of(self.kind, self.measure == LOGARITHMS.measure)


def known(ask: Ask) -> Known:
    out: Known = ask.once("known", lambda: _known(ask))
    return out


def _known(ask: Ask) -> Known:
    if "fitted model" in ask.options:
        out: Known = ask.options["fitted model"]
        return out
    said, data = read(ask), ask.data
    means = ask.options["means"]
    whole = fit(said, ask.confidence, means)
    used = whole._design.used
    notes = [*said.notes]
    if not used.all():
        lost = [f"{name} ({n})" for name, n in said.empty_cells.items() if n]
        notes.append(
            f"{int(used.sum())} of {many(data.count, said.row)} are included in the "
            "model."
            + (f" Missing values: {', '.join(lost)}." if lost else "")
        )
    if whole.fit.subjects < whole.fit.rows_used:
        notes.append(
            f"{whole.fit.rows_used} records from {many(whole.fit.subjects, 'subject')}."
        )
    parts = [("", whole.ratios or whole.estimates)]
    alone: list[Any] = []
    if ask.options["alone"]:
        alone = _alone(ask, said, used)
        parts = [
            ("Alone", tuple(r for f in alone for r in f.ratios or f.estimates)),
            ("Together", parts[0][1]),
        ]
        notes.append(
            "Alone = separate model for each predictor. Together = one model with all "
            "predictors. All models use the same rows."
        )
    for one in dict.fromkeys(n for f in (whole, *alone) for n in f.notes):
        _tell(one, notes)
    own = _print.Places(0, 1)
    if said.kind in ("linear", "mmrm"):
        own = _print.places(said.outcome[0][used])
    mean_places = own
    if said.about.mean == "Adjusted rate" and whole.means:
        mean_places = _print.places([r.estimate for r in whole.means])
    names = dict.fromkeys(c for t in whole._design.terms for c in t)
    level_order = {k: tuple(map(str, v)) for k, v in whole._design.levels.items()}
    visits = _visits(said.visit, whole, means) if said.visit else None

    def tests(how: str) -> dict[str, tuple[Any, ...]]:
        if how == "as fitted":
            found = (
                [("Alone", alone), ("Together", [whole])] if alone else [("", [whole])]
            )
        else:
            if "test" not in said.options and said.kind in ("linear", "mmrm"):
                raise InputError(
                    f".p_values(): kind={said.kind!r} has F tests, not {how!r}."
                )
            again = fit(said, ask.confidence, test=how)
            found = [("", [again])]
            if alone:
                found = [
                    ("Alone", _alone(ask, said, used, test=how)),
                    ("Together", [again]),
                ]
        return {title: tuple(t for f in fits for t in f.tests) for title, fits in found}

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
        tuple(parts), whole.fit.rows_used, whole.fit.events,
        {(r.column, str(r.level)): (r.rows, r.events) for r in whole.levels},
        whole.means or (), tuple(notes), own, mean_places, whole, visits,
        count_at=count_at, tests=tests,
    )  # fmt: skip
    if visits:
        out = replace(out, visit_counts=_visit_counts(said, used, visits))
    made, not_made = tables_of(ask, said, out, alone, used)
    return replace(out, tables=made, not_made=not_made)


def _rows_at(said: Read, used: Mask, pairs: Sequence[Any]) -> Mask:
    """A number has no rows of its own: "if Age is 0" is a place on a line."""
    out = used.copy()
    for column, level in pairs:
        if column in said.levels:
            out &= said.masks[str(column), str(level)]
    return out


def _alone(ask: Ask, said: Read, used: Mask, **more: Any) -> list[Any]:
    if said.kind == "mmrm":
        raise InputError(
            "alone= does not fit an MMRM. The visits belong in every model. Make two "
            "models, and put them into ts.combine(..., beside=True)."
        )
    if any(len(_parts(p)) > 1 for p in said.predictors):
        raise InputError(
            "alone= does not fit an interaction, because its parts belong together. "
            "Leave one of them out."
        )
    return [
        fit(said, ask.confidence, rows=used, predictors=[one], **more)
        for one in said.predictors
    ]


def _tell(text: str, notes: list[str]) -> None:
    """A fact is a note under the table. A hint for the program is a warning."""
    text = _in_our_words(text)
    if AS_NUMBER in text:  # the table shows it: a number has one line
        return
    facts = [s for s in re.split(r"(?<=\.) (?=[A-Zkt])", text) if not _HINT.match(s)]
    if len(facts) < len(re.split(r"(?<=\.) (?=[A-Zkt])", text)):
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


# ---- .tables

COLUMNS: dict[str, Any] = {
    "column": nw.String(), "level": nw.String(), "reference": nw.String(),
    "measure": nw.String(), "estimate": nw.Float64(), "std_error": nw.Float64(),
    "statistic": nw.Float64(), "p_value": nw.Float64(), "conf_low": nw.Float64(),
    "conf_high": nw.Float64(), "conf_method": nw.String(), "df": nw.Float64(),
    "at": nw.String(),
}  # fmt: skip
"""The same for every kind of model."""
ESTIMATES = COLUMNS | {"vif": nw.Float64()}
TESTS: dict[str, Any] = {
    "column": nw.String(), "df": nw.Float64(), "df2": nw.Float64(),
    "statistic": nw.Float64(), "p_value": nw.Float64(), "method": nw.String(),
}  # fmt: skip
VARIANCE = TESTS | {"sum_of_squares": nw.Float64(), "mean_square": nw.Float64()}
FIT: dict[str, Any] = {
    "kind": nw.String(), "rows_read": nw.Int64(), "rows_used": nw.Int64(),
    "subjects": nw.Int64(), "events": nw.Int64(), "log_likelihood": nw.Float64(),
    "aic": nw.Float64(), "bic": nw.Float64(), "converged": nw.Boolean(),
    "r_squared": nw.Float64(), "adjusted_r_squared": nw.Float64(),
    "residual_sd": nw.Float64(), "roc_area": nw.Float64(),
}  # fmt: skip
GROUPS: dict[str, Any] = {
    "group": nw.Int64(), "rows": nw.Int64(), "events": nw.Int64(),
    "expected_events": nw.Float64(), "no_events": nw.Int64(),
    "expected_no_events": nw.Float64(),
}  # fmt: skip
_TYPE3 = "ModelANOVA (Type3 in older SAS)"
SAS: dict[str, dict[str, str]] = {
    # From the "ODS Table Names" of SAS/STAT 9.3 and 15.1.
    "logistic": {
        "odds ratios": "OddsRatios", "tests": _TYPE3, "overall test": "GlobalTests",
        "goodness of fit": "LackFitChiSq",
        "goodness of fit groups": "LackFitPartition",
        "outcome": "ResponseProfile", "levels": "ClassLevelInfo",
    },
    "ordinal": {
        "odds ratios": "OddsRatios", "tests": _TYPE3, "overall test": "GlobalTests",
        "outcome": "ResponseProfile", "levels": "ClassLevelInfo",
        "proportional odds": "CumulativeModelTest",
    },
    "cox": {
        "hazard ratios": "HazardRatios", "tests": _TYPE3,
        "overall test": "GlobalTests", "outcome": "CensoredSummary",
        "levels": "ClassLevelInfo",
    },
    "linear": {
        "tests": "ModelANOVA", "overall test": "OverallANOVA",
        "levels": "ClassLevels", "differences": "LSMeanDiffCL",
    },
    "mmrm": {
        "estimates": "SolutionF", "tests": "Tests3", "levels": "ClassLevels",
        "covariance": "R, RCorr", "test of the covariance": "LRT",
    },
    "poisson": {"tests": _TYPE3, "fit": "Modelfit, NObs", "levels": "ClassLevels"},
}  # fmt: skip
SAS["negative binomial"] = SAS["poisson"]
_ALL_SAS = {
    "estimates": "ParameterEstimates", "fit": "FitStatistics, NObs",
    "adjusted means": "LSMeans", "differences": "Diffs", "fitted": "OUTPUT statement",
}  # fmt: skip
_R = {
    "estimates": "tidy()",
    "fit": "glance()",
    "fitted": "augment()",
    "adjusted means": "emmeans()",
    "differences": "pairs()",
}


def records(rows: Sequence[Any], confidence: float) -> list[dict[str, Any]]:
    """The rows of a model with the columns that all tables share."""
    out = []
    for row in rows:
        one = row.as_dict()
        one["at"] = ", ".join(f"{c} = {v}" for c, v in row.at) or None
        if one["conf_method"]:
            one["conf_method"] = f"{confidence * 100:.10g}% {one['conf_method']}"
        out.append({k: _plain(one[k]) for k in COLUMNS})
    return out


def _plain(value: Any) -> Any:
    return None if isinstance(value, float) and math.isnan(value) else value


Rows = Sequence[Mapping[str, Any]] | Callable[[], Sequence[Mapping[str, Any]]]
"""A function: the rows are calculated when somebody asks for them."""


def table_of(
    kind: str, name: str, what: str, rows: Rows, schema: Any
) -> dict[str, Any]:
    """One entry of ``.tables``, with its names in SAS and R."""
    r = "tidy(exponentiate = TRUE)" if name.endswith("ratios") else _R.get(name, "")
    sas = SAS[kind].get(name, _ALL_SAS.get(name, ""))
    given = rows if callable(rows) else [*rows]
    return {"what": what, "rows": given, "schema": schema, "sas": sas, "r": r}


def tables_of_fit(fit: Any, level: float) -> dict[str, dict[str, Any]]:
    """What every model of ``ts.stat`` has, in the order of the list."""
    from .stat.linear import inflation, sums_of_squares
    from .stat.logistic import hosmer_lemeshow, roc_area

    kind, more = fit.kind, fit.more
    is_linear, is_logistic = kind == "linear", kind == "logistic"
    out: dict[str, dict[str, Any]] = {}

    def add(name: str, what: str, rows: Rows, schema: Any) -> None:
        out[name] = table_of(kind, name, what, rows, schema)

    def estimates() -> list[dict[str, Any]]:
        vif = inflation(fit._design) if is_linear else {}
        rows = records(fit.estimates, level)
        for row in rows:
            row["vif"] = None if row["estimate"] is None else vif.get(row["column"])
        return rows

    def tests() -> list[dict[str, Any]]:
        sums = sums_of_squares(fit) if is_linear else {}
        return [_with_sum(t, *sums.get(t.column, (None, 0))) for t in fit.tests]

    def overall() -> list[dict[str, Any]]:
        test = fit.overall_test
        if not is_linear:
            return [of_test(test)]
        rest, total = (more[f"{x}_sum_of_squares"] for x in ("residual", "total"))
        left, all_df = more["residual_df"], fit.fit.rows_used - 1
        return [
            _with_sum(test, total - rest, all_df - left),
            {
                "column": "residual", "df": left, "sum_of_squares": rest,
                "mean_square": rest / left if left else None,
            },
            {"column": "total", "df": all_df, "sum_of_squares": total},
        ]  # fmt: skip

    def whole() -> list[dict[str, Any]]:
        names = ("r_squared", "adjusted_r_squared", "residual_sd")
        own = {k: more.get(k) for k in names} if is_linear or is_logistic else {}
        area = {"roc_area": roc_area(fit)} if is_logistic else {}
        return [{k: _plain(v) for k, v in (fit.fit.as_dict() | own | area).items()}]

    what = "Coefficients, standard errors, p"
    add("estimates", f"{what}, VIF" if is_linear else what, estimates, ESTIMATES)
    add("tests", "One test for each predictor (type 3)", tests, VARIANCE)
    if fit.overall_test is not None:
        what = "All predictors together"
        what += ", residual and total" if is_linear else ""
        add("overall test", what, overall, VARIANCE)
    events = "events, " if fit.fit.events is not None else ""
    what = f"Rows, {events}AIC, BIC, " + (
        "R squared, residual SD" if is_linear
        else "R squared (Cox and Snell), ROC area" if is_logistic
        else "converged"
    )  # fmt: skip
    add("fit", what, whole, FIT)
    if is_logistic:
        once = cache(lambda: hosmer_lemeshow(fit))
        what = "Hosmer-Lemeshow test"
        add("goodness of fit", what, lambda: [of_test(once()[0])], TESTS)
        what = "Groups of the Hosmer-Lemeshow test"
        add("goodness of fit groups", what, lambda: once()[1], GROUPS)
    return out


def _with_sum(test: Any, squares: float | None, df: int) -> dict[str, Any]:
    """A test with its sum of squares, if the model has one."""
    if squares is None or not df:
        return of_test(test)
    own = {"df": df, "sum_of_squares": squares, "mean_square": squares / df}
    return of_test(test) | own


def tables_of(
    ask: Ask, said: Read, one: Known, alone: list[Any], used: Mask
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Everything inside this model, in the order of the list."""
    fit, level = one.fit, one.confidence
    made = tables_of_fit(fit, level)
    out: dict[str, Any] = {"estimates": made.pop("estimates")}
    missing: dict[str, Any] = {}

    def add(name: str, what: str, rows: Any, schema: Any = COLUMNS) -> None:
        out[name] = table_of(one.kind, name, what, rows, schema)

    def not_made(name: str, how: str) -> None:
        about = table_of(one.kind, name, "", [], None)
        missing[name] = (about["sas"], how, about["r"])

    if fit.ratios is not None:
        name = f"{one.measure}s"
        percent = f"{level * 100:.10g}%"
        add(name, f"{name.capitalize()} with {percent} CI", records(fit.ratios, level))
    out |= made
    if rows := _outcomes(said, fit):
        what = "Each answer" if one.kind == "ordinal" else "How many had the event"
        add("outcome", what, rows, {"outcome": nw.String(), "rows": nw.Int64()})
    levels = [
        {
            "column": r.column, "level": str(r.level), "is_reference": r.is_reference,
            "rows": r.rows, "events": r.events,
        }
        for r in fit.levels
    ]  # fmt: skip
    if levels:
        schema = {
            "column": nw.String(), "level": nw.String(), "is_reference": nw.Boolean(),
            "rows": nw.Int64(), "events": nw.Int64(),
        }  # fmt: skip
        add("levels", "Categories and the reference", levels, schema)
    if alone:
        rows = [
            r
            for f in alone
            for r in f.ratios or f.estimates
            if r.columns != ("intercept",)
        ]
        add("alone", "Each predictor alone", records(rows, level))
    elif one.kind != "mmrm" and all(len(_parts(p)) == 1 for p in said.predictors):
        not_made("alone", "alone=True")
    if fit.covariance is not None:
        schema = {
            "group": nw.String(), "time": nw.String(), "time2": nw.String(),
            "covariance": nw.Float64(), "correlation": nw.Float64(),
        }  # fmt: skip
        rows = [c.as_dict() for c in fit.covariance]
        add("covariance", "Between the visits, within a subject", rows, schema)
        test = fit.more["test_of_covariance"]
        add(
            "test of the covariance", "Do the visits of a subject go together?",
            [of_test(test)], TESTS,
        )  # fmt: skip
    if test := fit.more.get("proportional_odds"):
        add(
            "proportional odds", "Is one odds ratio enough for all categories?",
            [of_test(test)], TESTS,
        )  # fmt: skip
    if said.about.has_fitted:
        if ask.options["fitted"]:
            add(
                "fitted", "The expected value of every row", _fitted(said, fit, used),
                _FITTED,
            )  # fmt: skip
        else:
            not_made("fitted", "fitted=True")
    if fit._scale.mean and one.kind != "ordinal":
        if fit.means:
            add("adjusted means", "Adjusted means", records(fit.means, level))
        else:
            not_made("adjusted means", 'means="..."')
    if fit.differences:
        what = "Each pair of the adjusted means"
        add("differences", what, records(fit.differences, level))
    else:
        not_made("differences", 'means="..."')
    return out, missing


def of_test(test: Any) -> dict[str, Any]:
    return {k: _plain(v) for k, v in test.as_dict().items()}


def _outcomes(said: Read, fit: Any) -> list[dict[str, Any]]:
    if "event" in said.about.needs:
        n, events = fit.fit.rows_used, fit.fit.events
        no = "censored" if said.kind == "cox" else "no event"
        return [
            {"outcome": "event", "rows": events}, {"outcome": no, "rows": n - events},
        ]  # fmt: skip
    if said.kind == "ordinal":
        pairs = zip(fit.more["categories"], fit.more["counts"], strict=True)
        return [{"outcome": str(k), "rows": n} for k, n in pairs]
    return []


_FITTED: dict[str, Any] = {
    "row": nw.Int64(), "outcome": nw.Float64(), "expected": nw.Float64(),
    "conf_low": nw.Float64(), "conf_high": nw.Float64(), "residual": nw.Float64(),
}  # fmt: skip


def _fitted(said: Read, fit: Any, used: Mask) -> list[dict[str, Any]]:
    """The rows of the data, counted from 0, as they came after ``where=``."""
    at = np.flatnonzero(used)
    y = said.outcome[-1]
    data = {k: [v[i] for i in at] for k, v in said.columns.items()}
    out = []
    for i, row in zip(at, fit.predict(data), strict=True):
        expected = _plain(row.estimate)
        rest = None if expected is None else float(y[i]) - expected
        out.append(
            {
                "row": int(i), "outcome": float(y[i]), "expected": expected,
                "conf_low": _plain(row.conf_low), "conf_high": _plain(row.conf_high),
                "residual": rest,
            }
        )  # fmt: skip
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
    effects: Mapping[str, Any] = field(default_factory=dict)
    """By part: a row of the fit."""
    is_reference: bool = False
    mean: Any = None
    test: str | None = None
    """The term whose overall test stands here."""
    at: tuple[Any, ...] = ()
    """The places of the other columns of an interaction."""


def make(ask: Ask, look: Look, after: Sequence[Any] = ()) -> Board:
    """Fill the board."""
    board = ask.board(look)
    one, hidden = _shown(known(ask), ask.options["show"])
    board.confidence = one.confidence
    labels = ask.options.get("labels said") or read(ask).labels
    per = ask.options["per"] or {}
    for step in per.values():
        board.say(f"per {step:g}")
    lines = _visit_lines(one, labels) if one.visits else _lines(one, labels, per)
    texts = look.patterns("numbers", None, RowsBehind(ask.data, _nobody(ask)))
    patterns = [_checked(p, one) for p in texts or ()]
    tests: Mapping[str, tuple[Any, ...]] = {}
    if limits := after and after[-1].options["stars"]:
        board.limits, board.p_cell = limits, board.p_cell.with_stars()
        patterns = [p.with_stars() for p in patterns]
    for step in after:
        tests = one.tests(step.options["tests"]) if one.tests else {}
    where = _place(board, one, patterns, tests)
    for line in lines:
        _write(ask, board, one, line, where, tests)
    if one.measure == "difference":
        _own_lines(
            board, one, [p.key for p in where if p.pattern and _is_effect(p.pattern)]
        )
    for text in one.notes:
        board.note(_asked_test(text, after))
    if hidden:
        others = ", ".join(_name(labels, term) for term in hidden)
        board.note(f"Other terms in the model: {others}.")
    _more_notes(board, one, labels)
    _note_fit(ask, board, look, one)
    board.note_stars()
    board.tables |= one.tables
    board.not_made |= one.not_made
    return board


def _shown(one: Known, show: Any) -> tuple[Known, list[Term]]:
    """The model with the terms of ``show=`` only, and the terms that are left out."""
    if show is None:
        return one, []
    if one.visits:
        raise InputError(
            "show= does not fit a table by visit. It shows only the comparison at each "
            "visit, and a note names the other predictors. Leave show= out."
        )
    all_ = {"*".join(term): term for term in one.terms}
    wanted = {"*".join(_parts(name)) for name in _listed(show)}
    if not wanted:
        raise InputError('show=: name a predictor, for example show=["sex"].')
    for name in wanted:
        if name not in all_:
            raise InputError(
                f"show=: {name!r} is not one of the predictors. "
                + nearest(name, dict.fromkeys(all_), "They are")
            )
    keep = tuple(term for name, term in all_.items() if name in wanted)
    return replace(one, terms=keep), [t for t in one.terms if t not in keep]


def _asked_test(note: str, after: Sequence[Any]) -> str:
    """The method with the test of ``.p_values()``, if that one names a test."""
    for step in after:
        if (how := step.options["tests"]) != "as fitted":
            name = "Wald" if how == "wald" else how
            note = re.sub(
                "(Wald|likelihood ratio) tests, type 3", f"{name} tests, type 3", note
            )
    # As in SAS, the p of a line stays a Wald test. Only the overall p is another one.
    overall = " Overall p-value: likelihood ratio test, type 3." if after else ""
    return note.replace(
        ", likelihood ratio tests, type 3.",
        f". p-value in each row: Wald test.{overall}",
    )


def _nobody(ask: Ask) -> Mask:
    return np.zeros(ask.data.count, bool)


def _name(labels: Mapping[str, str], term: Term) -> str:
    whole = "*".join(term)
    for text, label in labels.items():
        if _parts(text) == term and len(term) > 1:
            return label
    return labels.get(whole) or " * ".join(labels.get(c) or c for c in term)


def _place_of(at: Any, labels: Mapping[str, str]) -> str:
    """``", if Sex is F"``."""
    if not at:
        return ""
    return ", if " + " and ".join(f"{labels.get(c) or c} is {v}" for c, v in at)


def _lines(
    one: Known, labels: Mapping[str, str], per: Mapping[str, float]
) -> list[Line]:
    out: list[Line] = []
    shown_means = False
    for term in one.terms:
        found = {
            title: [r for r in rows if tuple(r.columns) == term]
            for title, rows in one.parts
        }
        rows = found[one.parts[-1][0]]
        text, block = _name(labels, term), "*".join(term)
        at = rows[0].at if rows else ()
        suffix = _place_of(at, labels)
        within = ", ".join(f"{c} = {v}" for c, v in at)
        if not any(c in one.levels for c in term):
            step = [f"per {per[c]:g}" for c in term if per.get(c, 1) != 1]
            label = ", ".join([text, *step]) + suffix
            all_ = _n_at(one, at) if at else (one.n, one.events)
            out.append(
                Line(
                    label, 0, "value", block, block, within=within,
                    n=all_[0], events=all_[1], test=block, at=at,
                    effects=_of(found, lambda r: True),
                )
            )  # fmt: skip
            continue
        out.append(Line(text + suffix, 0, "heading", block, block, test=block))
        if len(term) == 1:
            name = term[0]
            means = {
                r.levels[0]: r for r in one.means if tuple(r.columns) == term
            } if not at else {}  # fmt: skip
            shown_means = shown_means or bool(means)
            for level in one.levels[name]:
                n, events = (
                    _n_at(one, [(name, level), *at])
                    if at
                    else one.counts.get((name, level), (None, None))
                )
                effects = _of(found, partial(_has_level, (level,)))
                home = level == one.reference.get(name)
                out.append(
                    Line(
                        level, 1, "level", block, name, level,
                        one.reference.get(name) if effects else None, within, n, events,
                        effects, home, means.get(level), at=at,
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
            effects = _of(found, partial(_has_level, row.levels))
            out.append(
                Line(
                    " * ".join(pieces), 1, "level", block, block, str(row.level),
                    None if row.reference is None else str(row.reference), within,
                    effects=effects,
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


def _n_at(one: Known, pairs: Sequence[Any]) -> tuple[int | None, int | None]:
    return (None, None) if one.count_at is None else one.count_at(pairs)


def _has_level(levels: tuple[Any, ...], row: Any) -> bool:
    return [*map(str, row.levels)] == [*map(str, levels)]


def _of(found: Mapping[str, Any], fits: Callable[[Any], bool]) -> dict[str, Any]:
    return {
        title: row
        for title, rows in found.items()
        for row in [next((r for r in rows if fits(r)), None)]
        if row is not None
    }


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
                    effects={"": effect[0]} if effect else {},
                    is_reference=level == home, mean=mean[0] if mean else None,
                )
            )  # fmt: skip
    return out


# ---- the cells


def defaults(one: Known) -> list[str]:
    """The columns, if nothing is written."""
    out = [] if one.n is None else ["n"]
    out += ["events"] if one.events is not None else []
    out += ["mean (ci)"] if one.means else []
    return [*out, f"{one.measure} (ci)", "p"]


COUNTS = {"n", "N", "events", "percent"}


def _checked(pattern: Pattern, one: Known) -> Pattern:
    """Does this column fit the model?"""
    if pattern.call is not None:
        raise InputError(".stats(): a model has no single values for your function.")
    fits = {"n", "N", one.measure, "estimate", "p", "statistic", "stars"}
    if one.events is not None:
        fits |= {"events", "percent"}
    ratio = one.measure != "difference"
    if not ratio:
        fits.add("se")
    if one.means:
        fits.add("mean")
    for slot in pattern.slots:
        if slot.base in fits and slot.name != "percent ci":
            continue
        if slot.base == "se":
            raise InputError(
                f".stats(): {one.measure} has no standard error of its own. The one of "
                'its logarithm is in .tables["estimates"].'
            )
        if slot.base == "mean" and not one.about.has_means:
            raise InputError(
                f".stats(): a model of kind {one.kind!r} has no adjusted means, only "
                f"{one.measure}s."
            )
        if slot.base == "mean":
            raise InputError(
                ".stats(): for adjusted means say whose: means= with one of the "
                "predictors."
            )
        listed = ", ".join(sorted(fits - {"N", "estimate", "stars"}, key=str.lower))
        raise InputError(
            f".stats(): {pattern.text!r} does not fit this model, which gives "
            f"{one.measure}s. Use {listed}, and ci."
        )
    kinds = {_group(s.base) for s in pattern.slots}
    if len(kinds) > 1:
        raise InputError(
            f".stats(): {pattern.text!r} mixes counts, means and effects. Write a list "
            "with one text for each column."
        )
    return pattern


def _group(base: str) -> str:
    return "count" if base in COUNTS else "mean" if base == "mean" else "effect"


def _is_effect(pattern: Pattern) -> bool:
    return _group(pattern.slots[0].base) == "effect" and not pattern.only_p


@dataclass(frozen=True)
class Place:
    """A column, and what stands in it."""

    key: str
    part: str
    pattern: Pattern | None
    """``None``: the overall test."""
    first: bool = False
    """The first column with an effect: here stands "reference"."""


def _place(
    board: Board, one: Known, patterns: Sequence[Pattern], tests: Mapping[str, Any]
) -> list[Place]:
    parts = [title for title, _ in one.parts]
    counts = [p for p in patterns if _group(p.slots[0].base) == "count"]
    rest = [p for p in patterns if p not in counts]
    several = len(parts) > 1
    out: list[Place] = []

    def add(pattern: Pattern | None, part: str, first: bool = False) -> None:
        label = "Overall p" if pattern is None else _label(pattern, one)
        short = re.sub(r" \([\d.]+% CI\)$", "", label)
        key = f"{part} | {short}" if part else short
        while any(c.key == key for c in board.columns):
            key += " "
        role = "effect" if pattern is None else _group(pattern.slots[0].base)
        role = "p" if pattern is None or pattern.only_p else role
        board.columns.append(Column(key, label, (part,) if part else (), role=role))
        out.append(Place(key, part, pattern, first))

    if several:
        for p in counts:
            add(p, "")
    for i, part in enumerate(parts):
        ready = i > 0
        for p in rest if several else patterns:
            kind = _group(p.slots[0].base)
            if kind == "mean" and part != parts[-1]:
                continue
            effect = _is_effect(p)
            add(p, part, effect and not ready)
            ready = ready or effect
        if tests:
            add(None, part)
    return out


def _label(pattern: Pattern, one: Known) -> str:
    if pattern.own_label is not None:
        return pattern.own_label
    text = pattern.label(one.confidence)
    if _group(pattern.slots[0].base) == "mean":
        return re.sub(r"^Mean", one.about.mean, text)
    return "p" if text == "P" else text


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
    return _print.Places(one.places.data, max(one.places.centre, need))


def _write(
    ask: Ask, board: Board, one: Known, line: Line, where: list[Place],
    tests: Mapping[str, Any],
) -> None:  # fmt: skip
    cells: dict[str, str] = {}
    behind: dict[str, Callable[[], Mask]] = {}
    context = RowsBehind(ask.data, _nobody(ask))
    for place in where:
        if place.pattern is None:
            found = [t for t in tests[place.part] if t.column == line.test]
            if found:
                have = Have({"p": found[0].p_value}, methods={"p": found[0].method})
                cells[place.key] = _p(board, have, context, line, place.part)
            continue
        kind = _group(place.pattern.slots[0].base)
        have_: Have | None = None
        if kind == "count":
            if line.n is not None:
                have_ = _counts(line)
                mask = _behind(ask, one, line, place.pattern)
                if mask is not None:
                    behind[place.key] = mask
        elif kind == "mean":
            have_ = _mean(one, line)
        else:
            row = line.effects.get(place.part)
            if row is None:
                if line.is_reference and place.first:
                    cells[place.key] = "reference"
                continue
            if math.isnan(row.estimate):
                said = board.look._last("no value")
                text = "not estimable" if said is None else said
                cells[place.key] = "" if place.pattern.only_p else text
            have_ = _effect(one, row)
        if have_ is None:
            continue
        text = board.write(
            place.pattern, have_, context,
            table="counts" if kind == "count" else f"{kind}s",
            column=line.column, level=line.level, within=line.within,
            group=place.part, versus=line.versus if kind == "effect" else None,
        )  # fmt: skip
        cells.setdefault(place.key, text)
    kind = line.kind
    board.rows.append(
        Row(
            line.label,
            cells,
            line.indent,
            kind,
            line.block,
            source=line,
            behind=behind,
            line="model",
        )
    )


def _own_lines(board: Board, one: Known, keys: Sequence[str]) -> None:
    """Let a slope line up only with rows that have as many decimals.

    It often has more than the differences. Else the others print with holes:
    ``-0.5   (-2.2  , 1.1)``.
    """

    def decimals(row: Row) -> tuple[int, ...]:
        found = (re.search(r"[.,](\d+)", row.cells.get(key, "")) for key in keys)
        return tuple(len(one[1]) if one else 0 for one in found)

    rows = [r for r in board.rows if r.source.effects]
    slope = [_has_number(one, _parts(r.source.column)) for r in rows]
    others = {decimals(r) for r, is_one in zip(rows, slope, strict=True) if not is_one}
    for row, is_one in zip(rows, slope, strict=True):
        if is_one and (own := decimals(row)) not in others:
            row.line = f"model {own}"


def _p(board: Board, have: Have, context: Any, line: Line, part: str) -> str:
    return board.write(
        board.p_cell, have, context, table="tests", column=line.column, group=part
    )


def _counts(line: Line) -> Have:
    assert line.n is not None
    values: dict[str, Any] = {"n": line.n, "N": line.n, "events": line.events}
    if line.events is not None:
        values["percent"] = 100 * line.events / line.n if line.n else None
    return Have(values, line.events, line.n)


def _mean(one: Known, line: Line) -> Have | None:
    if line.mean is None:
        return None
    r, scale = line.mean, 100 if one.kind == "logistic" else 1
    pair = (scale * r.conf_low, scale * r.conf_high)
    how = {"mean": r.conf_method or ""}
    return Have(
        {"mean": scale * r.estimate, "mean ci": pair}, places=one.mean_places,
        methods=how, confidence=one.confidence,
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
        methods={one.measure: how, "estimate": how, "p": how},
        effect="centre" if one.measure == "difference" else "ratio",
        measure=one.measure, confidence=one.confidence,
    )  # fmt: skip


def _behind(
    ask: Ask, one: Known, line: Line, pattern: Pattern
) -> Callable[[], Mask] | None:
    """The rows of the data that a count counts."""
    if "fitted model" in ask.options or one.visits or one.fit is None:
        return None
    said = read(ask)
    pairs = [*line.at]
    pairs += [] if line.level is None else [(line.column, line.level)]

    def rows() -> Mask:
        out = _rows_at(said, one.fit._design.used, pairs)
        if "events" in pattern.names and "event" in said.about.needs:
            out &= np.array([v == 1 for v in said.outcome[-1]])
        return out

    return rows


def _more_notes(board: Board, one: Known, labels: Mapping[str, str]) -> None:
    if one.visits:
        others = [
            _name(labels, t)
            for t in one.terms
            if not set(t) & set(one.visits) or not set(t) <= set(one.visits)
        ]
        board.note(
            f"Differences are relative to {one.reference[one.visits[1]]} at the same "
            f"{labels.get(one.visits[0]) or one.visits[0]}."
        )
        if others:
            board.note(f"Other terms in the model: {', '.join(others)}.")
        return
    numbers = [t for t in one.terms if not any(c in one.levels for c in t)]
    if one.measure == "difference" and numbers and len(one.terms) > len(numbers):
        board.note(
            "Numeric predictors: change in the outcome per unit increase, or per the "
            "increase stated in the row."
        )
    joined = [t for t in one.terms if len(t) > 1]
    if not joined or one.fit is None:
        return
    p = {t.column: t.p_value for t in one.fit.tests}
    for term in joined:
        value = p.get("*".join(term), math.nan)
        if math.isnan(value):
            continue
        text = board.ours(_print.p_value(value, ".3f"))
        text = f"p {text}" if text[0] in "<>" else f"p = {text}"
        what = "difference" if one.measure == "difference" else one.measure
        board.note(
            f"{_name(labels, term)}: interaction, the change in the {what} (overall "
            f"{text})."
        )


FIT_WORDS: dict[str, tuple[str, str, str]] = {
    # the word: (the column of .tables["fit"], how it prints, the digits)
    "n": ("rows_used", "N", ".0f"),
    "events": ("events", "events", ".0f"),
    "r_squared": ("r_squared", "R\u00b2", ".3f"),
    "adjusted_r_squared": ("adjusted_r_squared", "adjusted R\u00b2", ".3f"),
    "residual_sd": ("residual_sd", "residual SD", ".4g"),
    "roc_area": ("roc_area", "area under the ROC curve", ".3f"),
    "aic": ("aic", "AIC", ".1f"),
    "bic": ("bic", "BIC", ".1f"),
    "log_likelihood": ("log_likelihood", "log-likelihood", ".1f"),
    "subjects": ("subjects", "subjects", ".0f"),
    "rows_used": ("rows_used", "records", ".0f"),
}
FIT_SHOWN = {
    "linear": ("n", "r_squared", "adjusted_r_squared"),
    "logistic": ("n", "events", "roc_area"),
    "cox": ("n", "events"),
    "mmrm": ("subjects", "rows_used"),
}
"""What ``.show_fit()`` prints if nothing is named. Every other model: n."""


def _note_fit(ask: Ask, board: Board, look: Look, one: Known) -> None:
    said = next((s.what for s in reversed(look.steps) if s.kind == "show fit"), None)
    if said is None:
        return
    rows = one.tables["fit"]["rows"]
    (own,) = rows() if callable(rows) else rows
    has = {w: v for w, (k, *_) in FIT_WORDS.items() if (v := own.get(k)) is not None}
    words = said or [w for w in FIT_SHOWN.get(one.kind, ("n",)) if w in has]
    for word in words:
        if word not in has:
            raise InputError(
                f".show_fit(): a {one.kind} model has no {word!r}. It has "
                f"{', '.join(has)}."
            )
    text = "; ".join(
        f"{'Cox-Snell ' * (one.kind == 'logistic' and word == 'r_squared')}"
        f"{FIT_WORDS[word][1]} = {has[word]:{FIT_WORDS[word][2]}}"
        for word in words
    )
    whole = "Model with all predictors: " if ask.options.get("alone") else ""
    board.note(board.ours(f"{whole or text[:1].upper()}{text[not whole:]}."))


# ---- the result


class ModelResult(Result):
    """The table of a regression model, created by `ts.model`."""

    _has_p = True

    def _build(self) -> Board:
        one = known(self._ask)
        if "numbers" not in self._look.defaults:
            self._look = Look(self._look.steps, {"numbers": defaults(one)})
        return make(self._ask, self._look, self._after)

    def stats(self, rows: Any = None, **more: Any) -> Self:
        """Choose the columns of the table: ``.stats(["n", "odds ratio (ci)", "p"])``.

        Args:
            rows: List with one string for each column. Available are ``n``, ``events``,
                ``events (%)``, the effect of the model (``odds ratio``,
                ``hazard ratio``, ``rate ratio`` or ``difference``), also with ``(ci)``,
                ``p``, ``statistic``, and ``mean`` if you set ``means`` in `ts.model`.
            **more: ``no_value``, the text for an effect that cannot be estimated.

        Raises:
            InputError: The model does not have the statistic, or ``rows`` is a
                dictionary.
        """
        if isinstance(rows, Mapping) or more.get("categories") is not None:
            raise InputError(
                ".stats(): in a model every predictor has the same columns. Write a "
                'list, for example .stats(["n", "odds ratio (ci)", "p"]).'
            )
        return super().stats(rows, **more)

    def precision(self, what: Any = None, **more: Any) -> Self:
        """Set the number of decimals: ``.precision(odds_ratio=".3g", p=".4f")``.

        Args:
            what: One format for the estimates of a linear model or an MMRM. A model
                with ratios requires the name of the statistic.
            **more: Format of single statistics, by name.

        Raises:
            InputError: The format or the statistic does not exist.
        """
        measure = known(self._ask).measure
        if what is not None and measure != "difference":
            word = measure.replace(" ", "_")
            raise InputError(
                f".precision(): say which number, for example {word}='.3g', "
                "ci='.1f' or p='.4f'."
            )
        return super().precision(what, **more)

    def show_fit(self, show: bool | str | Sequence[str] = True) -> Self:
        """Add a line below the table that says how well the model fits.

        For example "N = 189; R\u00b2 = 0.043; adjusted R\u00b2 = 0.033."

        Args:
            show: Statistics to print.
                - ``True``: the usual ones of the model. Linear: n, R squared and
                  adjusted R squared. Logistic: n, events and the area under the ROC
                  curve. Cox: n and events. MMRM: subjects and records. Others: n.
                - One name or a list, for example ``["n", "aic"]``. The names are
                  ``"n"`` and the columns of ``.tables["fit"]``: ``"events"``,
                  ``"r_squared"``, ``"adjusted_r_squared"``, ``"residual_sd"``,
                  ``"roc_area"``, ``"aic"``, ``"bic"``, ``"log_likelihood"`` and
                  ``"subjects"``.
                - ``False``: no line.

        Raises:
            InputError: The model does not have the statistic.
        """
        if isinstance(show, bool):
            return self._add(Step("show fit", () if show else None))
        if not isinstance(show, str | list | tuple):
            raise InputError(
                ".show_fit(): write True, False or a list of names, for example "
                f'["n", "aic"], not {show!r}.'
            )
        words = [show] if isinstance(show, str) else [*show]
        if not words:
            raise InputError(".show_fit(): the list is empty.")
        words = [str(w).strip().lower().replace(" ", "_") for w in words]
        for word in words:
            if word not in FIT_WORDS:
                raise InputError(
                    f".show_fit(): {word!r} is not known. "
                    + nearest(word, FIT_WORDS, "Known are")
                )
        return self._add(Step("show fit", tuple(dict.fromkeys(words))))

    def compare(self, to: str | None = None, *args: Any, **options: Any) -> NoReturn:
        """Not available: set the reference level in `ts.model`."""
        raise InputError(
            ".compare(): a model compares already. Say with what in the call: "
            f'reference={{"column": {to or "value"!r}}}. For every pair add means=, '
            'and look at .tables["differences"].'
        )

    def p_values(
        self,
        tests: Any = None,
        *,
        stars: bool | Sequence[float] = False,
        **options: Any,
    ) -> Self:
        """Add one p-value for each predictor, which tests all its categories together.

        Args:
            tests: ``"wald"`` or ``"likelihood ratio"``. Default: the test of the model.
            stars: Stars behind every p-value of the table, as in `Result.p_values`.
                The limits also apply to ``{stars}`` in ``.stats()``.
            **options: Not available for a model.

        Raises:
            InputError: The test does not exist, or the model was fitted by another
                package.
        """
        if options or not (tests is None or isinstance(tests, str)):
            more = f" {next(iter(options))}= is not for a model." if options else ""
            raise InputError(
                f'.p_values(): write nothing, "wald" or "likelihood ratio".{more}'
            )
        if tests is not None:
            one_of(tests, ("wald", "likelihood ratio"), "tests")
        if known(self._ask).kind == "mmrm":
            raise InputError(
                ".p_values(): the rows of this table are visits, not predictors. The "
                'test of each term is in .tables["tests"].'
            )
        if known(self._ask).tests is None:
            raise InputError(
                ".p_values(): the model was fitted elsewhere, so there is no test of "
                "all categories together."
            )
        return self._then(
            "p_values", tests=tests or "as fitted", stars=star_limits(stars)
        )
