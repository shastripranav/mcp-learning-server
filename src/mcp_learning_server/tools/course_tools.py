"""Course management tools for the MCP server.

Four tools: list, get_details, search, recommend.
"""

from __future__ import annotations

import json
import logging

from mcp.server.fastmcp import FastMCP

from mcp_learning_server.clients.lrs_client import LRSClient, LRSError
from mcp_learning_server.config import get_config
from mcp_learning_server.models.xapi_models import VERB_REGISTRY
from mcp_learning_server.store.course_store import CourseStore

logger = logging.getLogger(__name__)


def _get_store() -> CourseStore:
    cfg = get_config()
    store = CourseStore(cfg.db_path)
    store.seed_if_empty()
    return store


def register_course_tools(mcp: FastMCP):
    @mcp.tool()
    async def course_list(
        status: str | None = None,
        domain: str | None = None,
        search: str | None = None,
    ) -> str:
        """List all courses with optional filtering.

        Args:
            status: Filter by status — "active", "archived", or "draft".
            domain: Filter by domain — e.g. "Technical", "Compliance".
            search: Free-text search across title, description, skills.
        """
        store = _get_store()
        courses = store.list_courses(status=status, domain=domain, search=search)
        result = [
            {
                "id": c.id,
                "title": c.title,
                "domain": c.domain,
                "status": c.status,
                "duration_hours": c.duration_hours,
                "difficulty": c.difficulty,
                "skills": c.skills,
            }
            for c in courses
        ]
        return json.dumps(result, indent=2)

    @mcp.tool()
    async def course_get_details(course_id: str) -> str:
        """Get full course details including prerequisites, skills, and modules."""
        store = _get_store()
        course = store.get(course_id)
        if not course:
            return json.dumps({"error": f"Course '{course_id}' not found"})
        return json.dumps(course.model_dump(mode="json"), indent=2)

    @mcp.tool()
    async def course_search(query: str, limit: int = 10) -> str:
        """Search across the course catalog by keyword.

        Results are ranked by relevance: title matches score highest,
        then skills, then description and domain.
        """
        store = _get_store()
        courses = store.search(query, limit=limit)
        result = [
            {
                "id": c.id,
                "title": c.title,
                "domain": c.domain,
                "difficulty": c.difficulty,
                "duration_hours": c.duration_hours,
                "skills": c.skills,
            }
            for c in courses
        ]
        return json.dumps(result, indent=2)

    @mcp.tool()
    async def course_recommend(
        agent_email: str,
        count: int = 5,
    ) -> str:
        """Recommend courses for a learner based on their history and skill gaps.

        Looks at the learner's completed courses and scores, identifies skill
        gaps, and recommends courses that address those gaps or build on
        existing strengths.
        """
        cfg = get_config()
        store = _get_store()
        all_courses = store.list_courses(status="active")
        course_by_id = {c.id: c for c in all_courses}

        completed_ids: set[str] = set()
        scores_by_activity: dict[str, float] = {}

        if cfg.lrs_configured:
            lrs = LRSClient(
                endpoint=cfg.lrs_endpoint,
                username=cfg.lrs_username,
                password=cfg.lrs_password,
            )
            try:
                async with lrs:
                    stmts = await lrs.get_all_statements(agent_email=agent_email)

                completed_verb = VERB_REGISTRY["completed"]
                for stmt in stmts:
                    act_id = stmt.object.id
                    course_id = act_id.rsplit("/", 1)[-1] if "/" in act_id else act_id

                    if stmt.verb.id == completed_verb:
                        completed_ids.add(course_id)

                    if stmt.result and stmt.result.score and stmt.result.score.scaled is not None:
                        prev = scores_by_activity.get(course_id, 0)
                        scores_by_activity[course_id] = max(prev, stmt.result.score.scaled)
            except LRSError:
                logger.warning("Could not fetch learner data from LRS for recommendations")

        # score each candidate course
        weak_skills: dict[str, float] = {}
        for course_id, score in scores_by_activity.items():
            course = course_by_id.get(course_id)
            if course and score < 0.7:
                for skill in course.skills:
                    current = weak_skills.get(skill, 1.0)
                    weak_skills[skill] = min(current, score)

        recommendations = []
        for course in all_courses:
            if course.id in completed_ids:
                continue

            relevance = 0.0
            reasons = []

            # boost courses that address weak skills
            for skill in course.skills:
                if skill in weak_skills:
                    gap = 0.7 - weak_skills[skill]
                    relevance += gap * 3
                    reasons.append(f"Addresses skill gap in '{skill}'")

            # boost courses whose prerequisites are met
            prereqs_met = all(p in completed_ids for p in course.prerequisites)
            if course.prerequisites and prereqs_met:
                relevance += 1.0
                reasons.append("Prerequisites completed")
            elif course.prerequisites and not prereqs_met:
                relevance -= 2.0

            # slight boost for beginner courses when learner has few completions
            if len(completed_ids) < 3 and course.difficulty == "beginner":
                relevance += 0.5
                if not reasons:
                    reasons.append("Good starting point")

            if not reasons:
                reasons.append("Broadens skill coverage")

            recommendations.append(
                {
                    "course": {"id": course.id, "title": course.title, "domain": course.domain},
                    "reason": "; ".join(reasons),
                    "relevance_score": round(relevance, 2),
                }
            )

        recommendations.sort(key=lambda r: r["relevance_score"], reverse=True)
        return json.dumps(recommendations[:count], indent=2)
