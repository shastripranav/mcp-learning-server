import pytest

from mcp_learning_server.models.xapi_models import (
    Activity,
    Actor,
    Result,
    Score,
    Statement,
    StatementResult,
    Verb,
)


class TestXAPIModels:
    def test_actor_from_email(self):
        actor = Actor.from_email("test@example.com", name="Test User")
        assert actor.mbox == "mailto:test@example.com"
        assert actor.name == "Test User"

    def test_actor_from_email_with_mailto(self):
        actor = Actor.from_email("mailto:test@example.com")
        assert actor.mbox == "mailto:test@example.com"

    def test_actor_requires_identifier(self):
        with pytest.raises(ValueError):
            Actor(name="No ID")

    def test_verb_from_registry(self):
        verb = Verb.from_registry("completed")
        assert "completed" in verb.id
        assert verb.display == {"en-US": "completed"}

    def test_verb_unknown_raises(self):
        with pytest.raises(ValueError, match="Unknown verb"):
            Verb.from_registry("nonexistent")

    def test_statement_roundtrip(self):
        stmt = Statement(
            actor=Actor.from_email("test@test.com"),
            verb=Verb.from_registry("completed"),
            object=Activity(id="https://example.com/course/1"),
            result=Result(
                score=Score(scaled=0.85),
                completion=True,
                duration="PT1H30M",
            ),
        )
        data = stmt.model_dump(exclude_none=True, mode="json")
        parsed = Statement.model_validate(data)
        assert parsed.actor.mbox == "mailto:test@test.com"
        assert parsed.result.score.scaled == 0.85

    def test_statement_result_pagination(self):
        stmts = [
            Statement(
                actor=Actor.from_email("test@test.com"),
                verb=Verb.from_registry("completed"),
                object=Activity(id="https://example.com/c1"),
            ),
        ]
        result = StatementResult(statements=stmts, more="/xapi/statements?page=2")
        assert len(result.statements) == 1
        assert result.more == "/xapi/statements?page=2"


class TestDurationParser:
    def test_parse_hours_minutes(self):
        from mcp_learning_server.tools.xapi_tools import _parse_iso_duration

        assert _parse_iso_duration("PT1H30M") == 5400
        assert _parse_iso_duration("PT2H") == 7200
        assert _parse_iso_duration("PT45M") == 2700

    def test_parse_seconds(self):
        from mcp_learning_server.tools.xapi_tools import _parse_iso_duration

        assert _parse_iso_duration("PT30S") == 30
        assert _parse_iso_duration("PT1H30M45S") == 5445

    def test_parse_empty(self):
        from mcp_learning_server.tools.xapi_tools import _parse_iso_duration

        assert _parse_iso_duration("") == 0
        assert _parse_iso_duration("not-a-duration") == 0

    # TODO: add edge case tests for decimal durations like PT1.5H
