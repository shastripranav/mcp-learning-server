import io
import json
import zipfile
from pathlib import Path

import pytest

from mcp_learning_server.models.course_models import Course
from mcp_learning_server.store.course_store import CourseStore

FIXTURES = Path(__file__).parent / "fixtures"

SCORM_12_MANIFEST = """\
<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="test-scorm12"
    xmlns="http://www.imsproject.org/xsd/imscp_rootv1p1p2"
    xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_rootv1p2">
  <metadata>
    <schemaversion>1.2</schemaversion>
    <description>A test SCORM 1.2 package</description>
  </metadata>
  <organizations default="org-1">
    <organization identifier="org-1">
      <title>Test Course 1.2</title>
      <item identifier="item-1" identifierref="res-1">
        <title>Lesson One</title>
      </item>
      <item identifier="item-2" identifierref="res-2">
        <title>Lesson Two</title>
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="res-1" type="webcontent" adlcp:scormtype="sco" href="lesson1/index.html">
      <file href="lesson1/index.html"/>
      <file href="lesson1/style.css"/>
    </resource>
    <resource identifier="res-2" type="webcontent" adlcp:scormtype="sco" href="lesson2/index.html">
      <file href="lesson2/index.html"/>
    </resource>
  </resources>
</manifest>
"""

SCORM_2004_MANIFEST = """\
<?xml version="1.0" encoding="UTF-8"?>
<manifest identifier="test-scorm2004"
    xmlns="http://www.imsglobal.org/xsd/imscp_v1p1"
    xmlns:adlcp="http://www.adlnet.org/xsd/adlcp_v1p3">
  <metadata>
    <schemaversion>2004 4th Edition</schemaversion>
  </metadata>
  <organizations default="org-1">
    <organization identifier="org-1">
      <title>Test Course 2004</title>
      <item identifier="item-1" identifierref="res-1">
        <title>Module Alpha</title>
      </item>
      <item identifier="item-2" identifierref="res-2">
        <title>Module Beta</title>
        <item identifier="item-2a" identifierref="res-3">
          <title>Sub-module Beta 1</title>
        </item>
      </item>
    </organization>
  </organizations>
  <resources>
    <resource identifier="res-1" type="webcontent" adlcp:scormType="sco" href="alpha/index.html">
      <file href="alpha/index.html"/>
    </resource>
    <resource identifier="res-2" type="webcontent" adlcp:scormType="sco" href="beta/index.html">
      <file href="beta/index.html"/>
    </resource>
    <resource identifier="res-3" type="webcontent" adlcp:scormType="sco" href="beta/sub1.html">
      <file href="beta/sub1.html"/>
    </resource>
  </resources>
</manifest>
"""


@pytest.fixture
def scorm12_zip(tmp_path) -> Path:
    zip_path = tmp_path / "scorm12.zip"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("imsmanifest.xml", SCORM_12_MANIFEST)
        zf.writestr("lesson1/index.html", "<html><body>Lesson 1</body></html>")
        zf.writestr("lesson1/style.css", "body{}")
        zf.writestr("lesson2/index.html", "<html><body>Lesson 2</body></html>")
    zip_path.write_bytes(buf.getvalue())
    return zip_path


@pytest.fixture
def scorm2004_zip(tmp_path) -> Path:
    zip_path = tmp_path / "scorm2004.zip"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("imsmanifest.xml", SCORM_2004_MANIFEST)
        zf.writestr("alpha/index.html", "<html>Alpha</html>")
        zf.writestr("beta/index.html", "<html>Beta</html>")
        zf.writestr("beta/sub1.html", "<html>Sub1</html>")
    zip_path.write_bytes(buf.getvalue())
    return zip_path


@pytest.fixture
def course_store() -> CourseStore:
    store = CourseStore(":memory:")
    fixtures = FIXTURES / "sample_courses.json"
    courses_data = json.loads(fixtures.read_text())
    for data in courses_data:
        store.upsert(Course.model_validate(data))
    return store


@pytest.fixture
def sample_statements() -> list[dict]:
    return json.loads((FIXTURES / "sample_statements.json").read_text())
