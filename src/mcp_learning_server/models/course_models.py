from datetime import datetime

from pydantic import BaseModel, Field


class Module(BaseModel):
    id: str
    title: str
    order: int
    duration_minutes: int
    type: str  # video, reading, assessment, lab


class Course(BaseModel):
    """A course in the enterprise catalog.

    Stored in SQLite as JSON-serialized rows. The modules and skills fields
    are lists stored as JSON text columns — SQLite doesn't have native arrays
    but this keeps queries simple for the catalog size we're dealing with.
    """

    id: str
    title: str
    description: str
    domain: str
    difficulty: str  # beginner, intermediate, advanced
    duration_hours: float
    skills: list[str] = []
    prerequisites: list[str] = []
    status: str = "active"  # active, archived, draft
    modules: list[Module] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    def matches_search(self, query: str) -> bool:
        q = query.lower()
        return (
            q in self.title.lower()
            or q in self.description.lower()
            or any(q in s.lower() for s in self.skills)
            or q in self.domain.lower()
        )
