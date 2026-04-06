"""xAPI data models for statement and activity representation.

Simplified for the MCP server's read-heavy analytics use case. We parse
statements coming back from the LRS and aggregate them, so we don't need
the full builder API the standalone client provides.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class Account(BaseModel):
    home_page: str = Field(alias="homePage")
    name: str

    model_config = {"populate_by_name": True}


class Actor(BaseModel):
    object_type: str = Field(default="Agent", alias="objectType")
    name: str | None = None
    mbox: str | None = None
    mbox_sha1sum: str | None = None
    openid: str | None = None
    account: Account | None = None

    model_config = {"populate_by_name": True}

    @model_validator(mode="after")
    def _check_identifier(self):
        ids = [self.mbox, self.mbox_sha1sum, self.openid, self.account]
        if sum(1 for x in ids if x is not None) < 1:
            raise ValueError("Actor needs at least one identifier")
        return self

    @classmethod
    def from_email(cls, email: str, name: str | None = None) -> Actor:
        mailto = email if email.startswith("mailto:") else f"mailto:{email}"
        return cls(mbox=mailto, name=name)


VERB_REGISTRY: dict[str, str] = {
    "completed": "http://adlnet.gov/expapi/verbs/completed",
    "passed": "http://adlnet.gov/expapi/verbs/passed",
    "failed": "http://adlnet.gov/expapi/verbs/failed",
    "attempted": "http://adlnet.gov/expapi/verbs/attempted",
    "experienced": "http://adlnet.gov/expapi/verbs/experienced",
    "launched": "http://adlnet.gov/expapi/verbs/launched",
    "answered": "http://adlnet.gov/expapi/verbs/answered",
    "initialized": "http://adlnet.gov/expapi/verbs/initialized",
    "terminated": "http://adlnet.gov/expapi/verbs/terminated",
    "progressed": "http://adlnet.gov/expapi/verbs/progressed",
    "registered": "http://adlnet.gov/expapi/verbs/registered",
    # mastered lives under w3id.org, not adlnet.gov
    "mastered": "https://w3id.org/xapi/adl/verbs/mastered",
}


class Verb(BaseModel):
    id: str
    display: dict[str, str] | None = None

    @classmethod
    def from_registry(cls, name: str) -> Verb:
        key = name.lower()
        if key not in VERB_REGISTRY:
            raise ValueError(f"Unknown verb {name!r}")
        return cls(id=VERB_REGISTRY[key], display={"en-US": key})


class ActivityDefinition(BaseModel):
    type: str | None = None
    name: dict[str, str] | None = None
    description: dict[str, str] | None = None

    model_config = {"populate_by_name": True}


class Activity(BaseModel):
    object_type: str = Field(default="Activity", alias="objectType")
    id: str
    definition: ActivityDefinition | None = None

    model_config = {"populate_by_name": True}


class Score(BaseModel):
    scaled: float | None = None
    raw: float | None = None
    min: float | None = None
    max: float | None = None


class Result(BaseModel):
    score: Score | None = None
    success: bool | None = None
    completion: bool | None = None
    response: str | None = None
    duration: str | None = None


class ContextActivities(BaseModel):
    parent: list[Activity] | None = None
    grouping: list[Activity] | None = None
    category: list[Activity] | None = None
    other: list[Activity] | None = None


class Context(BaseModel):
    registration: str | None = None
    context_activities: ContextActivities | None = Field(default=None, alias="contextActivities")

    model_config = {"populate_by_name": True}


class Statement(BaseModel):
    """An xAPI statement parsed from LRS responses."""

    id: str | None = Field(default_factory=lambda: str(uuid.uuid4()))
    actor: Actor
    verb: Verb
    object: Activity
    result: Result | None = None
    context: Context | None = None
    timestamp: datetime | None = None
    stored: datetime | None = None
    authority: Actor | None = None
    version: str | None = None

    model_config = {"populate_by_name": True}


class StatementResult(BaseModel):
    """GET /statements response — includes the pagination token."""

    statements: list[Statement]
    more: str | None = None


# --- Aggregation models used by analytics tools ---


class LearnerProgress(BaseModel):
    agent_email: str
    courses_started: int = 0
    courses_completed: int = 0
    avg_score: float | None = None
    total_hours: float = 0.0
    recent_activity: list[dict] = []


class CompletionRate(BaseModel):
    activity_id: str | None = None
    activity_name: str | None = None
    total_enrolled: int = 0
    total_completed: int = 0
    completion_rate: float = 0.0


class SkillGap(BaseModel):
    skill: str
    current_score: float
    threshold: float
    gap: float
    recommended_courses: list[dict] = []
