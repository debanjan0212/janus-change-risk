"""How risky is this change, right now? Plain rules over plain facts, so the same change always gets the same answer.

No model is asked and nothing is fetched. The caller brings the facts (how many copies run, what changed in the last
hour), Janus adds up points and says why. The answer is advice for the person who approves. It never approves anything.
"""

from __future__ import annotations

from datetime import UTC, datetime
from fnmatch import fnmatchcase
from importlib import resources
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

Level = Literal["low", "medium", "high"]
Points = Annotated[int, Field(ge=0, le=100)]
Count = Annotated[int, Field(ge=0)]
# The reasons are shown to the approver, so names may only hold what Kubernetes itself allows in a name. No free text.
Name = Annotated[str, Field(pattern=r"^([a-z0-9]([-a-z0-9.]{0,251}[a-z0-9])?)?$")]
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Change(_Strict):
    """One change that is about to happen, and what is known about its target at this moment."""

    tool: str = Field(pattern=r"^[a-z0-9_.-]{1,100}$")
    namespace: Name = ""
    name: Name = ""
    replicas: Count | None = None  # copies the target is meant to run. None: nobody looked
    ready: Count | None = None  # copies that are healthy now
    when: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    changes_last_hour: Count = 0  # changes already made to this same target
    failures_last_hour: Count = 0  # runs that ended in failure


class Hours(_Strict):
    timezone: str = "UTC"
    start: int = Field(default=9, ge=0, le=23)
    end: int = Field(default=18, ge=1, le=24)
    days: list[Annotated[int, Field(ge=0, le=6)]] = [0, 1, 2, 3, 4]  # Monday is 0

    @field_validator("timezone")
    @classmethod
    def _a_real_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as why:
            raise ValueError(f"'{value}' is not a time zone name like UTC or Asia/Kolkata") from why
        return value

    @model_validator(mode="after")
    def _start_before_end(self) -> Hours:
        if self.start >= self.end:
            raise ValueError("working_hours.start must be earlier than working_hours.end")
        return self


class Freeze(_Strict):
    start: AwareDatetime
    end: AwareDatetime
    why: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _start_before_end(self) -> Freeze:
        if self.start >= self.end:
            raise ValueError("a freeze must start before it ends")
        return self


class PointsFor(_Strict):
    unknown_tool: Points = 40
    sensitive_place: Points = 30
    one_copy: Points = 25
    copies_not_known: Points = 10
    not_all_healthy: Points = 10
    outside_working_hours: Points = 15
    freeze: Points = 40
    changed_recently: Points = 15
    failures_recently: Points = 10


class Rules(_Strict):
    tools: dict[str, Points] = {}
    sensitive: list[str] = []
    working_hours: Hours = Hours()
    freezes: list[Freeze] = []
    points: PointsFor = PointsFor()
    medium_from: Points = 30
    high_from: Points = 60

    @model_validator(mode="after")
    def _medium_below_high(self) -> Rules:
        if self.medium_from >= self.high_from:
            raise ValueError("medium_from must be lower than high_from")
        return self


class Reason(_Strict):
    points: int
    why: str


class Risk(_Strict):
    level: Level
    score: int
    reasons: list[Reason]


class BadRules(Exception):
    """The rules file cannot be used. The message says which setting is wrong."""


def load(path: str | Path | None = None) -> Rules:
    """Read a rules file. With no path, the default pack that ships with this package."""
    try:
        text = Path(path).read_text() if path else resources.files("janus_risk").joinpath("packs/default.yaml").read_text()
        return Rules.model_validate(yaml.safe_load(text) or {})
    except (OSError, yaml.YAMLError, ValidationError) as why:
        raise BadRules(str(why)) from why


def assess(change: Change, rules: Rules) -> Risk:
    """Add up the points for everything that makes this change riskier, and keep the reason for each."""
    points, reasons = rules.points, []

    def add(n: int, why: str) -> None:
        if n:
            reasons.append(Reason(points=n, why=why))

    start = rules.tools.get(change.tool)
    if start is None:
        add(points.unknown_tool, f"{change.tool} is not in the rules, so it starts at {points.unknown_tool}")
    else:
        add(start, f"{change.tool} starts at {start}")

    if any(fnmatchcase(change.namespace, pattern) for pattern in rules.sensitive):
        add(points.sensitive_place, f"namespace '{change.namespace}' is marked sensitive")

    if change.replicas is None:
        add(points.copies_not_known, "nobody checked how many copies run")
    elif change.replicas == 1:
        add(points.one_copy, "only one copy runs, so there is nothing to take over while it changes")
    if change.replicas and change.ready is not None and change.ready < change.replicas:
        add(points.not_all_healthy, f"{change.ready} of {change.replicas} copies are healthy now")

    hours = rules.working_hours
    local = change.when.astimezone(ZoneInfo(hours.timezone))
    if local.weekday() not in hours.days or not hours.start <= local.hour < hours.end:
        add(points.outside_working_hours, f"{DAYS[local.weekday()]} {local:%H:%M} {hours.timezone} is outside working hours")

    for freeze in rules.freezes:
        if freeze.start <= change.when < freeze.end:
            add(points.freeze, f"change freeze: {freeze.why}")
            break

    if change.changes_last_hour:
        add(points.changed_recently, f"this target was already changed {change.changes_last_hour} time(s) in the last hour")
    if change.failures_last_hour:
        add(points.failures_recently, f"{change.failures_last_hour} run(s) failed in the last hour")

    score = min(100, sum(reason.points for reason in reasons))
    level: Level = "high" if score >= rules.high_from else "medium" if score >= rules.medium_from else "low"
    return Risk(level=level, score=score, reasons=reasons)
