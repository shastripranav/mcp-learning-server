"""MCP Resource definitions — read-only data exposed to AI agents.

Four resources:
  learning://courses                         — full course catalog
  learning://learner/{email}/profile         — learner profile with history
  learning://learner/{email}/progress        — current progress across courses
  learning://analytics/completion-rates      — org-wide completion stats
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict

from mcp.server.fastmcp import FastMCP

from mcp_learning_server.clients.lrs_client import LRSClient, LRSError
from mcp_learning_server.config import get_config
from mcp_learning_server.models.xapi_models import VERB_REGISTRY
from mcp_learning_server.store.course_store import CourseStore

logger = logging.getLogger(__name__)


def register_resources(mcp: FastMCP):
    @mcp.resource("learning://courses")
    async def get_course_catalog() -> str:
        """Full course catalog as JSON."""
        cfg = get_config()
        store = CourseStore(cfg.db_path)
        store.seed_if_empty()
        courses = store.list_courses()
        data = [
            {
                "id": c.id,
                "title": c.title,
                "domain": c.domain,
                "difficulty": c.difficulty,
                "duration_hours": c.duration_hours,
                "skills": c.skills,
                "status": c.status,
            }
            for c in courses
        ]
        return json.dumps(data, indent=2)

    @mcp.resource("learning://learner/{email}/profile")
    async def get_learner_profile(email: str) -> str:
        """Learner profile with history summary."""
        cfg = get_config()
        profile = {
            "email": email,
            "courses_completed": 0,
            "total_learning_hours": 0,
            "top_skills": [],
            "recent_courses": [],
        }

        if not cfg.lrs_configured:
            profile["note"] = "No LRS configured — showing empty profile"
            return json.dumps(profile, indent=2)

        client = LRSClient(
            endpoint=cfg.lrs_endpoint,
            username=cfg.lrs_username,
            password=cfg.lrs_password,
        )
        try:
            async with client:
                stmts = await client.get_all_statements(agent_email=email)
        except LRSError:
            profile["note"] = "Could not fetch data from LRS"
            return json.dumps(profile, indent=2)

        completed_verb = VERB_REGISTRY["completed"]
        completed_courses = set()
        skills_seen: dict[str, int] = defaultdict(int)
        total_seconds = 0

        store = CourseStore(cfg.db_path)
        store.seed_if_empty()
        all_courses = {c.id: c for c in store.list_courses()}

        for stmt in stmts:
            if stmt.verb.id == completed_verb:
                act_id = stmt.object.id
                course_id = act_id.rsplit("/", 1)[-1] if "/" in act_id else act_id
                completed_courses.add(course_id)

                course = all_courses.get(course_id)
                if course:
                    for skill in course.skills:
                        skills_seen[skill] += 1

            if stmt.result and stmt.result.duration:
                total_seconds += _parse_duration(stmt.result.duration)

        top_skills = sorted(skills_seen.items(), key=lambda x: x[1], reverse=True)
        profile["courses_completed"] = len(completed_courses)
        profile["total_learning_hours"] = round(total_seconds / 3600, 1)
        profile["top_skills"] = [s for s, _ in top_skills[:8]]
        profile["recent_courses"] = list(completed_courses)[:5]

        return json.dumps(profile, indent=2)

    @mcp.resource("learning://learner/{email}/progress")
    async def get_learner_progress(email: str) -> str:
        """Current progress across all courses."""
        cfg = get_config()

        if not cfg.lrs_configured:
            return json.dumps(
                {
                    "email": email,
                    "note": "No LRS configured",
                    "courses": [],
                },
                indent=2,
            )

        client = LRSClient(
            endpoint=cfg.lrs_endpoint,
            username=cfg.lrs_username,
            password=cfg.lrs_password,
        )
        try:
            async with client:
                stmts = await client.get_all_statements(agent_email=email)
        except LRSError:
            return json.dumps({"email": email, "error": "LRS unavailable", "courses": []})

        completed_verb = VERB_REGISTRY["completed"]
        initialized_verb = VERB_REGISTRY["initialized"]

        by_course: dict[str, dict] = defaultdict(
            lambda: {
                "status": "not_started",
                "score": None,
                "last_accessed": None,
            }
        )

        for stmt in stmts:
            act_id = stmt.object.id
            entry = by_course[act_id]

            if stmt.verb.id == initialized_verb and entry["status"] == "not_started":
                entry["status"] = "in_progress"
            if stmt.verb.id == completed_verb:
                entry["status"] = "completed"
            if stmt.result and stmt.result.score and stmt.result.score.scaled is not None:
                entry["score"] = stmt.result.score.scaled
            if stmt.timestamp:
                ts = stmt.timestamp.isoformat()
                if not entry["last_accessed"] or ts > entry["last_accessed"]:
                    entry["last_accessed"] = ts

        courses = [{"activity_id": k, **v} for k, v in by_course.items()]
        courses.sort(key=lambda c: c.get("last_accessed") or "", reverse=True)

        return json.dumps({"email": email, "courses": courses}, indent=2)

    @mcp.resource("learning://analytics/completion-rates")
    async def get_completion_rates() -> str:
        """Org-wide completion rate data."""
        cfg = get_config()

        if not cfg.lrs_configured:
            return json.dumps(
                {
                    "note": "No LRS configured",
                    "overall_rate": 0,
                    "by_course": [],
                },
                indent=2,
            )

        client = LRSClient(
            endpoint=cfg.lrs_endpoint,
            username=cfg.lrs_username,
            password=cfg.lrs_password,
        )
        try:
            async with client:
                stmts = await client.get_all_statements()
        except LRSError:
            return json.dumps({"error": "LRS unavailable"})

        completed_verb = VERB_REGISTRY["completed"]
        initialized_verb = VERB_REGISTRY["initialized"]
        attempted_verb = VERB_REGISTRY["attempted"]

        by_course: dict[str, dict] = defaultdict(lambda: {"enrolled": set(), "completed": set()})

        for stmt in stmts:
            email = stmt.actor.mbox.replace("mailto:", "") if stmt.actor.mbox else None
            if not email:
                continue
            act = stmt.object.id
            if stmt.verb.id in (initialized_verb, attempted_verb):
                by_course[act]["enrolled"].add(email)
            if stmt.verb.id == completed_verb:
                by_course[act]["completed"].add(email)
                by_course[act]["enrolled"].add(email)

        items = []
        for act_id, data in by_course.items():
            enrolled = len(data["enrolled"])
            completed = len(data["completed"])
            items.append(
                {
                    "activity_id": act_id,
                    "enrolled": enrolled,
                    "completed": completed,
                    "rate": round(completed / enrolled, 3) if enrolled else 0,
                }
            )

        total_e = sum(i["enrolled"] for i in items)
        total_c = sum(i["completed"] for i in items)

        return json.dumps(
            {
                "overall_rate": round(total_c / total_e, 3) if total_e else 0,
                "total_enrolled": total_e,
                "total_completed": total_c,
                "by_course": items,
            },
            indent=2,
        )


def _parse_duration(d: str) -> float:
    """Best-effort ISO 8601 duration to seconds."""
    if not d or not d.startswith("P"):
        return 0
    s = d[1:]
    if "T" in s:
        s = s.split("T", 1)[1]
    seconds = 0.0
    buf = ""
    for ch in s:
        if ch.isdigit() or ch == ".":
            buf += ch
        elif ch == "H" and buf:
            seconds += float(buf) * 3600
            buf = ""
        elif ch == "M" and buf:
            seconds += float(buf) * 60
            buf = ""
        elif ch == "S" and buf:
            seconds += float(buf)
            buf = ""
    return seconds
