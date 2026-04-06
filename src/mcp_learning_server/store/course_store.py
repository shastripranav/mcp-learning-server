"""SQLite-backed course catalog storage.

Stores courses as JSON-serialized rows with a handful of indexed columns
for filtering. The full Course model is round-tripped through JSON, so
nested modules and skills lists survive the sqlite boundary without an ORM.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from mcp_learning_server.models.course_models import Course


class CourseStore:
    def __init__(self, db_path: str | Path = ":memory:"):
        self._db_path = str(db_path)
        self._conn: sqlite3.Connection | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            parent = Path(self._db_path).parent
            if self._db_path != ":memory:":
                parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(self._db_path)
            self._conn.row_factory = sqlite3.Row
            self._create_tables()
        return self._conn

    def _create_tables(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                domain TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                duration_hours REAL NOT NULL,
                data TEXT NOT NULL
            )
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_courses_domain ON courses(domain)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_courses_status ON courses(status)")
        self.conn.commit()

    def upsert(self, course: Course):
        data = course.model_dump(mode="json")
        self.conn.execute(
            """
            INSERT OR REPLACE INTO courses (id, title, domain, difficulty, status, duration_hours, data)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                course.id,
                course.title,
                course.domain,
                course.difficulty,
                course.status,
                course.duration_hours,
                json.dumps(data),
            ),
        )
        self.conn.commit()

    def get(self, course_id: str) -> Course | None:
        row = self.conn.execute("SELECT data FROM courses WHERE id = ?", (course_id,)).fetchone()
        if not row:
            return None
        return Course.model_validate_json(row["data"])

    def list_courses(
        self,
        status: str | None = None,
        domain: str | None = None,
        search: str | None = None,
    ) -> list[Course]:
        query = "SELECT data FROM courses WHERE 1=1"
        params: list = []

        if status:
            query += " AND status = ?"
            params.append(status)
        if domain:
            query += " AND domain = ?"
            params.append(domain)

        rows = self.conn.execute(query, params).fetchall()
        courses = [Course.model_validate_json(r["data"]) for r in rows]

        if search:
            courses = [c for c in courses if c.matches_search(search)]

        return courses

    def search(self, query: str, limit: int = 10) -> list[Course]:
        """Full-text search across title, description, skills, domain."""
        all_courses = self.list_courses()
        q = query.lower()

        scored = []
        for c in all_courses:
            score = 0
            if q in c.title.lower():
                score += 3
            if q in c.description.lower():
                score += 1
            if any(q in s.lower() for s in c.skills):
                score += 2
            if q in c.domain.lower():
                score += 1

            if score > 0:
                scored.append((score, c))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [c for _, c in scored[:limit]]

    def count(self) -> int:
        row = self.conn.execute("SELECT COUNT(*) as cnt FROM courses").fetchone()
        return row["cnt"]

    def close(self):
        if self._conn:
            self._conn.close()
            self._conn = None

    def seed_if_empty(self):
        if self.count() == 0:
            for course in _build_seed_courses():
                self.upsert(course)


def _build_seed_courses() -> list[Course]:
    """Generate 25 realistic enterprise training courses across 5 domains."""
    from datetime import datetime

    courses = [
        # --- Technical ---
        Course(
            id="tech-python-101",
            title="Python Fundamentals",
            description="Core Python programming concepts including data types, control flow, functions, and OOP basics. Designed for developers new to Python.",
            domain="Technical",
            difficulty="beginner",
            duration_hours=8.0,
            skills=["python", "programming", "oop"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Getting Started with Python",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Data Types and Variables",
                    "order": 2,
                    "duration_minutes": 60,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Control Flow",
                    "order": 3,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Functions and Modules",
                    "order": 4,
                    "duration_minutes": 55,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "OOP Basics",
                    "order": 5,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Final Assessment",
                    "order": 6,
                    "duration_minutes": 30,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 3, 1),
            updated_at=datetime(2025, 11, 15),
        ),
        Course(
            id="tech-cloud-fundamentals",
            title="Cloud Computing Fundamentals",
            description="Introduction to cloud architecture, IaaS/PaaS/SaaS models, and major cloud provider services. Covers AWS, Azure, and GCP at a conceptual level.",
            domain="Technical",
            difficulty="beginner",
            duration_hours=6.0,
            skills=["cloud computing", "aws", "azure", "infrastructure"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "What is Cloud Computing",
                    "order": 1,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Service Models",
                    "order": 2,
                    "duration_minutes": 50,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Cloud Providers Overview",
                    "order": 3,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Hands-on Lab",
                    "order": 4,
                    "duration_minutes": 90,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Assessment",
                    "order": 5,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 1, 10),
            updated_at=datetime(2025, 9, 20),
        ),
        Course(
            id="tech-docker-k8s",
            title="Docker and Kubernetes in Practice",
            description="Container orchestration from first principles. Build, ship, and run containerized applications with Docker and Kubernetes.",
            domain="Technical",
            difficulty="intermediate",
            duration_hours=12.0,
            skills=["docker", "kubernetes", "devops", "containers"],
            prerequisites=["tech-cloud-fundamentals"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Docker Basics",
                    "order": 1,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Building Images",
                    "order": 2,
                    "duration_minutes": 75,
                    "type": "lab",
                },
                {
                    "id": "m3",
                    "title": "Kubernetes Architecture",
                    "order": 3,
                    "duration_minutes": 55,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Deployments and Services",
                    "order": 4,
                    "duration_minutes": 90,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Scaling and Monitoring",
                    "order": 5,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Final Project",
                    "order": 6,
                    "duration_minutes": 120,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 4, 5),
            updated_at=datetime(2026, 1, 8),
        ),
        Course(
            id="tech-api-design",
            title="RESTful API Design and Development",
            description="Design and build production-quality REST APIs. Covers resource modeling, authentication, versioning, pagination, and documentation.",
            domain="Technical",
            difficulty="intermediate",
            duration_hours=10.0,
            skills=["api design", "rest", "authentication", "backend development"],
            prerequisites=["tech-python-101"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "REST Principles",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Resource Modeling",
                    "order": 2,
                    "duration_minutes": 50,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Authentication Patterns",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Building an API",
                    "order": 4,
                    "duration_minutes": 120,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "API Documentation",
                    "order": 5,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 30,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 5, 12),
            updated_at=datetime(2025, 12, 3),
        ),
        Course(
            id="tech-microservices",
            title="Microservices Architecture",
            description="Advanced patterns for building distributed systems. Service decomposition, event-driven architecture, saga patterns, and observability.",
            domain="Technical",
            difficulty="advanced",
            duration_hours=16.0,
            skills=[
                "microservices",
                "distributed systems",
                "event-driven architecture",
                "system design",
            ],
            prerequisites=["tech-api-design", "tech-docker-k8s"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Monolith to Microservices",
                    "order": 1,
                    "duration_minutes": 55,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Service Communication",
                    "order": 2,
                    "duration_minutes": 70,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Data Management Patterns",
                    "order": 3,
                    "duration_minutes": 80,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Event-Driven Architecture",
                    "order": 4,
                    "duration_minutes": 90,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Observability",
                    "order": 5,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Capstone Project",
                    "order": 6,
                    "duration_minutes": 180,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 6, 20),
            updated_at=datetime(2026, 2, 14),
        ),
        # --- Compliance ---
        Course(
            id="comp-data-privacy",
            title="Data Privacy and GDPR Essentials",
            description="Understand data protection regulations, GDPR requirements, and organizational compliance obligations. Required for all employees handling personal data.",
            domain="Compliance",
            difficulty="beginner",
            duration_hours=3.0,
            skills=["data privacy", "gdpr", "compliance", "regulations"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "What is GDPR",
                    "order": 1,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Data Subject Rights",
                    "order": 2,
                    "duration_minutes": 25,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Your Responsibilities",
                    "order": 3,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Compliance Quiz",
                    "order": 4,
                    "duration_minutes": 20,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2024, 11, 1),
            updated_at=datetime(2025, 8, 10),
        ),
        Course(
            id="comp-infosec-awareness",
            title="Information Security Awareness",
            description="Annual security awareness training covering phishing, social engineering, password hygiene, and incident reporting procedures.",
            domain="Compliance",
            difficulty="beginner",
            duration_hours=2.0,
            skills=["information security", "cybersecurity", "phishing awareness"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Security Threats Overview",
                    "order": 1,
                    "duration_minutes": 20,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Phishing and Social Engineering",
                    "order": 2,
                    "duration_minutes": 25,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Password and Access Management",
                    "order": 3,
                    "duration_minutes": 20,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Incident Reporting",
                    "order": 4,
                    "duration_minutes": 15,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Assessment",
                    "order": 5,
                    "duration_minutes": 15,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2024, 9, 15),
            updated_at=datetime(2025, 9, 15),
        ),
        Course(
            id="comp-anti-harassment",
            title="Workplace Harassment Prevention",
            description="Mandatory training on recognizing, preventing, and reporting workplace harassment. Covers legal frameworks and organizational policies.",
            domain="Compliance",
            difficulty="beginner",
            duration_hours=1.5,
            skills=["workplace safety", "harassment prevention", "hr compliance"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Understanding Harassment",
                    "order": 1,
                    "duration_minutes": 25,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Bystander Intervention",
                    "order": 2,
                    "duration_minutes": 20,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Reporting Procedures",
                    "order": 3,
                    "duration_minutes": 15,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Assessment",
                    "order": 4,
                    "duration_minutes": 15,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2024, 6, 1),
            updated_at=datetime(2025, 6, 1),
        ),
        Course(
            id="comp-ethics-business",
            title="Business Ethics and Code of Conduct",
            description="Covers ethical decision-making, conflicts of interest, anti-bribery laws, and the organization's code of conduct.",
            domain="Compliance",
            difficulty="beginner",
            duration_hours=2.5,
            skills=["business ethics", "code of conduct", "anti-corruption"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Ethical Frameworks",
                    "order": 1,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Conflicts of Interest",
                    "order": 2,
                    "duration_minutes": 25,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Anti-Bribery and Corruption",
                    "order": 3,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Case Studies",
                    "order": 4,
                    "duration_minutes": 35,
                    "type": "reading",
                },
                {
                    "id": "m5",
                    "title": "Assessment",
                    "order": 5,
                    "duration_minutes": 20,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 2, 15),
            updated_at=datetime(2025, 10, 22),
        ),
        Course(
            id="comp-sox-compliance",
            title="SOX Compliance for IT Professionals",
            description="Sarbanes-Oxley compliance requirements for IT teams. Covers controls, audit trails, access management, and change management.",
            domain="Compliance",
            difficulty="intermediate",
            duration_hours=4.0,
            skills=["sox compliance", "audit", "it controls", "change management"],
            prerequisites=["comp-infosec-awareness"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "SOX Overview",
                    "order": 1,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "IT General Controls",
                    "order": 2,
                    "duration_minutes": 45,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Access Management",
                    "order": 3,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Change Management",
                    "order": 4,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Assessment",
                    "order": 5,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 7, 1),
            updated_at=datetime(2025, 12, 18),
        ),
        # --- Leadership ---
        Course(
            id="lead-new-manager",
            title="New Manager Essentials",
            description="Transition from individual contributor to manager. Covers delegation, one-on-ones, giving feedback, and managing former peers.",
            domain="Leadership",
            difficulty="beginner",
            duration_hours=6.0,
            skills=["management", "delegation", "feedback", "leadership"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "The Manager Mindset",
                    "order": 1,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Effective Delegation",
                    "order": 2,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Running One-on-Ones",
                    "order": 3,
                    "duration_minutes": 30,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Giving and Receiving Feedback",
                    "order": 4,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Managing Former Peers",
                    "order": 5,
                    "duration_minutes": 25,
                    "type": "reading",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 20,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 1, 20),
            updated_at=datetime(2025, 8, 5),
        ),
        Course(
            id="lead-strategic-thinking",
            title="Strategic Thinking for Leaders",
            description="Develop strategic planning skills. Covers vision setting, competitive analysis, OKR frameworks, and communicating strategy.",
            domain="Leadership",
            difficulty="intermediate",
            duration_hours=8.0,
            skills=["strategic thinking", "okrs", "vision", "planning"],
            prerequisites=["lead-new-manager"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Strategic vs Operational",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Competitive Analysis",
                    "order": 2,
                    "duration_minutes": 55,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "OKR Framework",
                    "order": 3,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Communicating Strategy",
                    "order": 4,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Strategy Workshop",
                    "order": 5,
                    "duration_minutes": 90,
                    "type": "lab",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 3, 15),
            updated_at=datetime(2025, 11, 28),
        ),
        Course(
            id="lead-conflict-resolution",
            title="Conflict Resolution and Difficult Conversations",
            description="Navigate workplace conflicts productively. Covers mediation techniques, active listening, and de-escalation strategies.",
            domain="Leadership",
            difficulty="intermediate",
            duration_hours=4.5,
            skills=["conflict resolution", "communication", "mediation", "emotional intelligence"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Understanding Conflict",
                    "order": 1,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Active Listening",
                    "order": 2,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "De-escalation Strategies",
                    "order": 3,
                    "duration_minutes": 40,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Difficult Conversations Framework",
                    "order": 4,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Role Play Exercises",
                    "order": 5,
                    "duration_minutes": 60,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 4, 10),
            updated_at=datetime(2025, 10, 5),
        ),
        Course(
            id="lead-executive-presence",
            title="Executive Presence and Influence",
            description="Build gravitas, communication power, and appearance that commands attention in senior leadership contexts.",
            domain="Leadership",
            difficulty="advanced",
            duration_hours=10.0,
            skills=["executive presence", "influence", "public speaking", "leadership presence"],
            prerequisites=["lead-strategic-thinking"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "The Three Pillars of Presence",
                    "order": 1,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Commanding a Room",
                    "order": 2,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Storytelling for Leaders",
                    "order": 3,
                    "duration_minutes": 55,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Stakeholder Management",
                    "order": 4,
                    "duration_minutes": 60,
                    "type": "reading",
                },
                {
                    "id": "m5",
                    "title": "Board Presentation Skills",
                    "order": 5,
                    "duration_minutes": 90,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 8, 1),
            updated_at=datetime(2026, 1, 20),
        ),
        Course(
            id="lead-coaching-mentoring",
            title="Coaching and Mentoring Skills",
            description="Learn the GROW coaching model, give developmental feedback, and build mentoring relationships that accelerate growth.",
            domain="Leadership",
            difficulty="intermediate",
            duration_hours=5.0,
            skills=["coaching", "mentoring", "feedback", "talent development"],
            prerequisites=["lead-new-manager"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Coaching vs Mentoring",
                    "order": 1,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "The GROW Model",
                    "order": 2,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Practice Sessions",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Building a Mentoring Program",
                    "order": 4,
                    "duration_minutes": 35,
                    "type": "reading",
                },
                {
                    "id": "m5",
                    "title": "Assessment",
                    "order": 5,
                    "duration_minutes": 20,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 5, 18),
            updated_at=datetime(2025, 12, 10),
        ),
        # --- Product ---
        Course(
            id="prod-product-management",
            title="Product Management Foundations",
            description="Core PM skills: user research, prioritization frameworks, roadmapping, and stakeholder management for new product managers.",
            domain="Product",
            difficulty="beginner",
            duration_hours=8.0,
            skills=["product management", "user research", "prioritization", "roadmapping"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "The PM Role",
                    "order": 1,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "User Research Methods",
                    "order": 2,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Prioritization Frameworks",
                    "order": 3,
                    "duration_minutes": 45,
                    "type": "reading",
                },
                {
                    "id": "m4",
                    "title": "Roadmap Planning",
                    "order": 4,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Stakeholder Communication",
                    "order": 5,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 2, 1),
            updated_at=datetime(2025, 9, 30),
        ),
        Course(
            id="prod-agile-scrum",
            title="Agile and Scrum Mastery",
            description="Deep dive into agile methodologies with focus on Scrum. Covers sprint planning, retrospectives, velocity tracking, and scaling agile.",
            domain="Product",
            difficulty="intermediate",
            duration_hours=7.0,
            skills=["agile", "scrum", "sprint planning", "project management"],
            prerequisites=["prod-product-management"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Agile Principles",
                    "order": 1,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Scrum Framework",
                    "order": 2,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Sprint Planning Workshop",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Retrospectives That Work",
                    "order": 4,
                    "duration_minutes": 30,
                    "type": "reading",
                },
                {
                    "id": "m5",
                    "title": "Scaling Agile",
                    "order": 5,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 3, 22),
            updated_at=datetime(2025, 11, 1),
        ),
        Course(
            id="prod-ux-design",
            title="UX Design for Product Teams",
            description="User experience fundamentals for non-designers. Covers usability principles, wireframing, prototyping, and user testing.",
            domain="Product",
            difficulty="beginner",
            duration_hours=5.5,
            skills=["ux design", "wireframing", "prototyping", "usability"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "UX Fundamentals",
                    "order": 1,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Wireframing Basics",
                    "order": 2,
                    "duration_minutes": 50,
                    "type": "lab",
                },
                {
                    "id": "m3",
                    "title": "Prototyping Tools",
                    "order": 3,
                    "duration_minutes": 45,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Usability Testing",
                    "order": 4,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Design Critique",
                    "order": 5,
                    "duration_minutes": 30,
                    "type": "reading",
                },
            ],
            created_at=datetime(2025, 6, 8),
            updated_at=datetime(2025, 12, 15),
        ),
        Course(
            id="prod-ab-testing",
            title="A/B Testing and Experimentation",
            description="Design and analyze experiments to drive product decisions. Statistical significance, sample sizing, and interpreting results.",
            domain="Product",
            difficulty="intermediate",
            duration_hours=6.0,
            skills=["a/b testing", "experimentation", "statistics", "data-driven decisions"],
            prerequisites=["prod-product-management"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Experimentation Culture",
                    "order": 1,
                    "duration_minutes": 30,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Hypothesis Formation",
                    "order": 2,
                    "duration_minutes": 35,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Statistical Foundations",
                    "order": 3,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Running Experiments",
                    "order": 4,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Interpreting Results",
                    "order": 5,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 7, 14),
            updated_at=datetime(2026, 1, 5),
        ),
        Course(
            id="prod-growth-metrics",
            title="Growth Metrics and Analytics",
            description="Understand acquisition funnels, retention cohorts, LTV calculations, and building growth dashboards for product teams.",
            domain="Product",
            difficulty="advanced",
            duration_hours=9.0,
            skills=["growth metrics", "analytics", "retention", "ltv"],
            prerequisites=["prod-ab-testing"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "The Growth Model",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Acquisition Funnels",
                    "order": 2,
                    "duration_minutes": 55,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Retention Cohorts",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "LTV and Unit Economics",
                    "order": 4,
                    "duration_minutes": 50,
                    "type": "reading",
                },
                {
                    "id": "m5",
                    "title": "Dashboard Workshop",
                    "order": 5,
                    "duration_minutes": 90,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 9, 1),
            updated_at=datetime(2026, 2, 20),
        ),
        # --- Data Science ---
        Course(
            id="ds-sql-analytics",
            title="SQL for Data Analytics",
            description="Write analytical SQL queries from scratch. Covers joins, window functions, CTEs, and performance optimization for analysts.",
            domain="Data Science",
            difficulty="beginner",
            duration_hours=7.0,
            skills=["sql", "data analytics", "databases", "reporting"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "SQL Fundamentals",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Joins and Subqueries",
                    "order": 2,
                    "duration_minutes": 55,
                    "type": "lab",
                },
                {
                    "id": "m3",
                    "title": "Window Functions",
                    "order": 3,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "CTEs and Advanced Queries",
                    "order": 4,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Query Optimization",
                    "order": 5,
                    "duration_minutes": 40,
                    "type": "reading",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 25,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2024, 12, 1),
            updated_at=datetime(2025, 7, 22),
        ),
        Course(
            id="ds-machine-learning",
            title="Machine Learning Essentials",
            description="Practical introduction to ML algorithms. Covers supervised/unsupervised learning, model evaluation, feature engineering, and scikit-learn.",
            domain="Data Science",
            difficulty="intermediate",
            duration_hours=14.0,
            skills=["machine learning", "scikit-learn", "model evaluation", "feature engineering"],
            prerequisites=["tech-python-101", "ds-sql-analytics"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "ML Overview",
                    "order": 1,
                    "duration_minutes": 50,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Supervised Learning",
                    "order": 2,
                    "duration_minutes": 70,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Feature Engineering",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Model Evaluation",
                    "order": 4,
                    "duration_minutes": 55,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Unsupervised Learning",
                    "order": 5,
                    "duration_minutes": 65,
                    "type": "video",
                },
                {
                    "id": "m6",
                    "title": "ML Project",
                    "order": 6,
                    "duration_minutes": 150,
                    "type": "lab",
                },
                {
                    "id": "m7",
                    "title": "Assessment",
                    "order": 7,
                    "duration_minutes": 30,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 2, 10),
            updated_at=datetime(2025, 10, 18),
        ),
        Course(
            id="ds-data-visualization",
            title="Data Visualization and Storytelling",
            description="Tell compelling stories with data. Covers visualization best practices, chart selection, and building executive dashboards.",
            domain="Data Science",
            difficulty="beginner",
            duration_hours=5.0,
            skills=["data visualization", "storytelling", "dashboards", "tableau"],
            prerequisites=[],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Visualization Principles",
                    "order": 1,
                    "duration_minutes": 35,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Chart Selection Guide",
                    "order": 2,
                    "duration_minutes": 30,
                    "type": "reading",
                },
                {
                    "id": "m3",
                    "title": "Building Dashboards",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Data Storytelling",
                    "order": 4,
                    "duration_minutes": 40,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Portfolio Project",
                    "order": 5,
                    "duration_minutes": 75,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 5, 5),
            updated_at=datetime(2025, 11, 12),
        ),
        Course(
            id="ds-deep-learning",
            title="Deep Learning with PyTorch",
            description="Neural networks from theory to production. Covers CNNs, RNNs, transformers, and deploying models with PyTorch.",
            domain="Data Science",
            difficulty="advanced",
            duration_hours=20.0,
            skills=["deep learning", "pytorch", "neural networks", "transformers"],
            prerequisites=["ds-machine-learning"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Neural Network Fundamentals",
                    "order": 1,
                    "duration_minutes": 60,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "PyTorch Basics",
                    "order": 2,
                    "duration_minutes": 75,
                    "type": "lab",
                },
                {
                    "id": "m3",
                    "title": "CNNs for Computer Vision",
                    "order": 3,
                    "duration_minutes": 90,
                    "type": "video",
                },
                {
                    "id": "m4",
                    "title": "Sequence Models",
                    "order": 4,
                    "duration_minutes": 80,
                    "type": "video",
                },
                {
                    "id": "m5",
                    "title": "Transformers and Attention",
                    "order": 5,
                    "duration_minutes": 95,
                    "type": "lab",
                },
                {
                    "id": "m6",
                    "title": "Model Deployment",
                    "order": 6,
                    "duration_minutes": 70,
                    "type": "lab",
                },
                {
                    "id": "m7",
                    "title": "Capstone Project",
                    "order": 7,
                    "duration_minutes": 240,
                    "type": "lab",
                },
            ],
            created_at=datetime(2025, 8, 15),
            updated_at=datetime(2026, 2, 1),
        ),
        Course(
            id="ds-nlp-fundamentals",
            title="Natural Language Processing Fundamentals",
            description="Process and analyze text data. Covers tokenization, embeddings, sentiment analysis, and building NLP pipelines.",
            domain="Data Science",
            difficulty="intermediate",
            duration_hours=11.0,
            skills=["nlp", "text processing", "sentiment analysis", "embeddings"],
            prerequisites=["ds-machine-learning"],
            status="active",
            modules=[
                {
                    "id": "m1",
                    "title": "Text Preprocessing",
                    "order": 1,
                    "duration_minutes": 45,
                    "type": "video",
                },
                {
                    "id": "m2",
                    "title": "Tokenization and Embeddings",
                    "order": 2,
                    "duration_minutes": 55,
                    "type": "video",
                },
                {
                    "id": "m3",
                    "title": "Sentiment Analysis",
                    "order": 3,
                    "duration_minutes": 60,
                    "type": "lab",
                },
                {
                    "id": "m4",
                    "title": "Named Entity Recognition",
                    "order": 4,
                    "duration_minutes": 50,
                    "type": "lab",
                },
                {
                    "id": "m5",
                    "title": "Building NLP Pipelines",
                    "order": 5,
                    "duration_minutes": 90,
                    "type": "lab",
                },
                {
                    "id": "m6",
                    "title": "Assessment",
                    "order": 6,
                    "duration_minutes": 30,
                    "type": "assessment",
                },
            ],
            created_at=datetime(2025, 10, 1),
            updated_at=datetime(2026, 3, 10),
        ),
    ]

    return courses
