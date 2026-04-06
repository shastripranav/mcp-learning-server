"""xAPI analytics tools for the MCP server.

Five tools: get_statements, get_learner_progress, get_completion_rates,
get_skill_gaps, summarize_activity.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from mcp.server.fastmcp import FastMCP

from mcp_learning_server.clients.lrs_client import LRSClient, LRSError
from mcp_learning_server.config import get_config
from mcp_learning_server.models.xapi_models import VERB_REGISTRY
from mcp_learning_server.store.course_store import CourseStore

logger = logging.getLogger(__name__)


def _get_lrs_client() -> LRSClient | None:
    cfg = get_config()
    if not cfg.lrs_configured:
        return None
    return LRSClient(
        endpoint=cfg.lrs_endpoint,
        username=cfg.lrs_username,
        password=cfg.lrs_password,
    )


def _get_course_store() -> CourseStore:
    cfg = get_config()
    store = CourseStore(cfg.db_path)
    store.seed_if_empty()
    return store


def register_xapi_tools(mcp: FastMCP):
    @mcp.tool()
    async def xapi_get_statements(
        agent_email: str,
        verb: str | None = None,
        activity_id: str | None = None,
        since: str | None = None,
        limit: int = 25,
    ) -> str:
        """Query xAPI statements from the connected LRS with filters.

        Args:
            agent_email: Learner's email address.
            verb: Filter by verb (e.g. "completed", "attempted").
            activity_id: Filter by activity IRI.
            since: ISO date string — only statements after this date.
            limit: Max statements to return (default 25).
        """
        client = _get_lrs_client()
        if not client:
            return json.dumps({"error": "No LRS configured. Set MCP_LRS_ENDPOINT."})

        try:
            async with client:
                result = await client.get_statements(
                    agent_email=agent_email,
                    verb=verb,
                    activity_id=activity_id,
                    since=since,
                    limit=limit,
                )
            stmts = [s.model_dump(exclude_none=True, mode="json") for s in result.statements]
            return json.dumps({"statements": stmts, "count": len(stmts)}, indent=2)
        except LRSError as exc:
            return json.dumps({"error": str(exc)})

    @mcp.tool()
    async def xapi_get_learner_progress(
        agent_email: str,
        course_id: str | None = None,
    ) -> str:
        """Get aggregated progress summary for a learner across all or specific courses.

        Returns courses started, completed, average score, total time, and recent activity.
        """
        client = _get_lrs_client()
        if not client:
            return json.dumps({"error": "No LRS configured. Set MCP_LRS_ENDPOINT."})

        try:
            async with client:
                stmts = await client.get_all_statements(
                    agent_email=agent_email,
                    activity_id=course_id,
                )
        except LRSError as exc:
            return json.dumps({"error": str(exc)})

        by_activity: dict[str, dict] = defaultdict(
            lambda: {
                "initialized": False,
                "completed": False,
                "score": None,
                "duration_seconds": 0,
                "last_verb": None,
                "last_timestamp": None,
            }
        )

        completed_verb = VERB_REGISTRY["completed"]
        initialized_verb = VERB_REGISTRY["initialized"]
        attempted_verb = VERB_REGISTRY["attempted"]

        for stmt in stmts:
            act_id = stmt.object.id
            entry = by_activity[act_id]

            if stmt.verb.id in (initialized_verb, attempted_verb):
                entry["initialized"] = True
            if stmt.verb.id == completed_verb:
                entry["completed"] = True

            if stmt.result and stmt.result.score and stmt.result.score.scaled is not None:
                entry["score"] = stmt.result.score.scaled

            if stmt.result and stmt.result.duration:
                entry["duration_seconds"] += _parse_iso_duration(stmt.result.duration)

            entry["last_verb"] = (
                stmt.verb.display.get("en-US", stmt.verb.id) if stmt.verb.display else stmt.verb.id
            )
            if stmt.timestamp:
                entry["last_timestamp"] = stmt.timestamp.isoformat()

        courses_started = sum(1 for v in by_activity.values() if v["initialized"])
        courses_completed = sum(1 for v in by_activity.values() if v["completed"])
        scores = [v["score"] for v in by_activity.values() if v["score"] is not None]
        avg_score = round(sum(scores) / len(scores), 3) if scores else None
        total_seconds = sum(v["duration_seconds"] for v in by_activity.values())

        recent = sorted(
            [
                {"activity_id": k, "last_verb": v["last_verb"], "timestamp": v["last_timestamp"]}
                for k, v in by_activity.items()
                if v["last_timestamp"]
            ],
            key=lambda x: x["timestamp"] or "",
            reverse=True,
        )[:5]

        progress = {
            "agent_email": agent_email,
            "courses_started": courses_started,
            "courses_completed": courses_completed,
            "avg_score": avg_score,
            "total_hours": round(total_seconds / 3600, 1),
            "recent_activity": recent,
        }
        return json.dumps(progress, indent=2)

    @mcp.tool()
    async def xapi_get_completion_rates(
        activity_id: str | None = None,
        group_by: str = "course",
    ) -> str:
        """Get completion rates across courses or for a specific program.

        Args:
            activity_id: Filter to a specific course/program IRI.
            group_by: Group results by "course" or "learner".
        """
        client = _get_lrs_client()
        if not client:
            return json.dumps({"error": "No LRS configured. Set MCP_LRS_ENDPOINT."})

        try:
            async with client:
                all_stmts = await client.get_all_statements(activity_id=activity_id)
        except LRSError as exc:
            return json.dumps({"error": str(exc)})

        completed_verb = VERB_REGISTRY["completed"]
        initialized_verb = VERB_REGISTRY["initialized"]
        attempted_verb = VERB_REGISTRY["attempted"]

        if group_by == "learner":
            by_learner: dict[str, dict] = defaultdict(
                lambda: {"enrolled": set(), "completed": set()}
            )
            for stmt in all_stmts:
                email = _extract_email(stmt.actor)
                if not email:
                    continue
                act = stmt.object.id
                if stmt.verb.id in (initialized_verb, attempted_verb):
                    by_learner[email]["enrolled"].add(act)
                if stmt.verb.id == completed_verb:
                    by_learner[email]["completed"].add(act)
                    by_learner[email]["enrolled"].add(act)

            items = []
            for email, data in by_learner.items():
                enrolled = len(data["enrolled"])
                completed = len(data["completed"])
                items.append(
                    {
                        "learner": email,
                        "enrolled": enrolled,
                        "completed": completed,
                        "rate": round(completed / enrolled, 3) if enrolled else 0,
                    }
                )
        else:
            # group by course
            by_course: dict[str, dict] = defaultdict(
                lambda: {"enrolled": set(), "completed": set()}
            )
            for stmt in all_stmts:
                email = _extract_email(stmt.actor)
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
                        "total_enrolled": enrolled,
                        "total_completed": completed,
                        "completion_rate": round(completed / enrolled, 3) if enrolled else 0,
                    }
                )

        total_enrolled = sum(i.get("enrolled", i.get("total_enrolled", 0)) for i in items)
        total_completed = sum(i.get("completed", i.get("total_completed", 0)) for i in items)

        result = {
            "group_by": group_by,
            "total_enrolled": total_enrolled,
            "total_completed": total_completed,
            "completion_rate": round(total_completed / total_enrolled, 3) if total_enrolled else 0,
            "breakdown": items,
        }
        return json.dumps(result, indent=2)

    @mcp.tool()
    async def xapi_get_skill_gaps(
        agent_email: str,
        threshold: float = 0.7,
    ) -> str:
        """Identify skills where a learner scores below a threshold.

        Maps courses to skills from the catalog, derives skill scores from
        course scores, and flags anything below the threshold.
        """
        client = _get_lrs_client()
        if not client:
            return json.dumps({"error": "No LRS configured. Set MCP_LRS_ENDPOINT."})

        try:
            async with client:
                stmts = await client.get_all_statements(agent_email=agent_email)
        except LRSError as exc:
            return json.dumps({"error": str(exc)})

        # collect best score per activity
        scores_by_activity: dict[str, float] = {}
        for stmt in stmts:
            if stmt.result and stmt.result.score and stmt.result.score.scaled is not None:
                act_id = stmt.object.id
                current = scores_by_activity.get(act_id, 0)
                scores_by_activity[act_id] = max(current, stmt.result.score.scaled)

        store = _get_course_store()
        all_courses = store.list_courses(status="active")

        # map skills -> (scores, courses)
        skill_data: dict[str, list[tuple[float, str]]] = defaultdict(list)
        course_by_id = {c.id: c for c in all_courses}

        for act_id, score in scores_by_activity.items():
            # FIXME: activity IDs from the LRS may not match catalog IDs directly
            course_id = act_id.rsplit("/", 1)[-1] if "/" in act_id else act_id
            course = course_by_id.get(course_id)
            if course:
                for skill in course.skills:
                    skill_data[skill].append((score, course.title))

        gaps = []
        for skill, entries in skill_data.items():
            avg = sum(s for s, _ in entries) / len(entries)
            if avg < threshold:
                relevant_courses = [
                    {"id": c.id, "title": c.title}
                    for c in all_courses
                    if skill in c.skills and c.id not in scores_by_activity
                ]
                gaps.append(
                    {
                        "skill": skill,
                        "current_score": round(avg, 3),
                        "threshold": threshold,
                        "gap": round(threshold - avg, 3),
                        "recommended_courses": relevant_courses[:3],
                    }
                )

        gaps.sort(key=lambda g: g["gap"], reverse=True)
        return json.dumps(gaps, indent=2)

    @mcp.tool()
    async def xapi_summarize_activity(
        agent_email: str,
        days: int = 30,
    ) -> str:
        """Generate a natural language summary of recent learning activity.

        Args:
            agent_email: Learner's email address.
            days: Number of days to look back (default 30).
        """
        client = _get_lrs_client()
        if not client:
            return json.dumps({"error": "No LRS configured. Set MCP_LRS_ENDPOINT."})

        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

        try:
            async with client:
                stmts = await client.get_all_statements(agent_email=agent_email, since=since)
        except LRSError as exc:
            return json.dumps({"error": str(exc)})

        if not stmts:
            return f"No learning activity found for {agent_email} in the last {days} days."

        completed_verb = VERB_REGISTRY["completed"]
        attempted_verb = VERB_REGISTRY["attempted"]

        completed_courses: list[str] = []
        in_progress: set[str] = set()
        scores: list[float] = []
        total_seconds = 0

        for stmt in stmts:
            name = _get_activity_name(stmt)
            if stmt.verb.id == completed_verb:
                completed_courses.append(name)
            elif stmt.verb.id == attempted_verb:
                in_progress.add(name)

            if stmt.result and stmt.result.score and stmt.result.score.scaled is not None:
                scores.append(stmt.result.score.scaled * 100)

            if stmt.result and stmt.result.duration:
                total_seconds += _parse_iso_duration(stmt.result.duration)

        # remove completed from in-progress
        in_progress -= set(completed_courses)

        parts = [f"In the last {days} days"]
        name_part = agent_email.split("@")[0].replace(".", " ").title()

        if completed_courses:
            course_list = ", ".join(completed_courses)
            parts.append(
                f"{name_part} completed {len(completed_courses)} course(s) ({course_list})"
            )
        else:
            parts.append(f"{name_part} has not completed any courses")

        if scores:
            avg = round(sum(scores) / len(scores), 1)
            parts.append(f"with an average score of {avg}%")

        hours = round(total_seconds / 3600, 1)
        if hours > 0:
            parts.append(f"spending {hours} hours on learning activities")

        if in_progress:
            progress_list = ", ".join(sorted(in_progress))
            parts.append(
                f"and is currently in progress on {len(in_progress)} course(s): {progress_list}"
            )

        summary = ", ".join(parts) + "."
        # clean up double commas from empty sections
        summary = summary.replace(", ,", ",").replace(" ,", ",")
        return summary


def _extract_email(actor) -> str | None:
    if actor.mbox:
        return actor.mbox.replace("mailto:", "")
    return None


def _get_activity_name(stmt) -> str:
    defn = stmt.object.definition
    if defn and defn.name:
        return defn.name.get("en-US", defn.name.get("en", stmt.object.id))
    return stmt.object.id


def _parse_iso_duration(duration_str: str) -> float:
    """Parse ISO 8601 duration (PT1H30M) into seconds. Best-effort."""
    if not duration_str or not duration_str.startswith("P"):
        return 0

    s = duration_str[1:]  # strip P
    if "T" in s:
        s = s.split("T", 1)[1]

    seconds = 0.0
    num_buf = ""
    for ch in s:
        if ch.isdigit() or ch == ".":
            num_buf += ch
        elif ch == "H" and num_buf:
            seconds += float(num_buf) * 3600
            num_buf = ""
        elif ch == "M" and num_buf:
            seconds += float(num_buf) * 60
            num_buf = ""
        elif ch == "S" and num_buf:
            seconds += float(num_buf)
            num_buf = ""

    return seconds
