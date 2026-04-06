from mcp_learning_server.store.course_store import CourseStore


class TestCourseStore:
    def test_upsert_and_get(self, course_store):
        course = course_store.get("test-course-1")
        assert course is not None
        assert course.title == "Test Course Alpha"
        assert course.domain == "Technical"

    def test_list_all(self, course_store):
        courses = course_store.list_courses()
        assert len(courses) == 3

    def test_filter_by_status(self, course_store):
        active = course_store.list_courses(status="active")
        assert len(active) == 2
        drafts = course_store.list_courses(status="draft")
        assert len(drafts) == 1

    def test_filter_by_domain(self, course_store):
        tech = course_store.list_courses(domain="Technical")
        assert len(tech) == 2
        leadership = course_store.list_courses(domain="Leadership")
        assert len(leadership) == 1

    def test_search(self, course_store):
        results = course_store.search("testing")
        assert len(results) >= 2

    def test_search_by_skill(self, course_store):
        results = course_store.search("automation")
        assert len(results) >= 1
        assert results[0].id == "test-course-2"

    def test_search_returns_empty(self, course_store):
        results = course_store.search("nonexistent-keyword-xyz")
        assert len(results) == 0

    def test_count(self, course_store):
        assert course_store.count() == 3

    def test_course_not_found(self, course_store):
        assert course_store.get("nonexistent-id") is None

    def test_upsert_updates_existing(self, course_store):
        course = course_store.get("test-course-1")
        course.title = "Updated Title"
        course_store.upsert(course)
        updated = course_store.get("test-course-1")
        assert updated.title == "Updated Title"


class TestSeedData:
    def test_seed_creates_courses(self):
        store = CourseStore(":memory:")
        store.seed_if_empty()
        assert store.count() == 25

    def test_seed_covers_all_domains(self):
        store = CourseStore(":memory:")
        store.seed_if_empty()
        courses = store.list_courses()
        domains = {c.domain for c in courses}
        assert domains == {"Technical", "Compliance", "Leadership", "Product", "Data Science"}

    def test_seed_has_all_difficulty_levels(self):
        store = CourseStore(":memory:")
        store.seed_if_empty()
        courses = store.list_courses()
        difficulties = {c.difficulty for c in courses}
        assert "beginner" in difficulties
        assert "intermediate" in difficulties
        assert "advanced" in difficulties

    def test_seed_idempotent(self):
        store = CourseStore(":memory:")
        store.seed_if_empty()
        store.seed_if_empty()
        assert store.count() == 25
