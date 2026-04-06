import pytest

from mcp_learning_server.clients.scorm_parser import (
    SCORMParseError,
    extract_scos,
    parse_scorm_package,
)
from mcp_learning_server.models.scorm_models import SCORMVersion


class TestSCORM12Parsing:
    def test_parse_basic_structure(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        assert manifest.identifier == "test-scorm12"
        assert manifest.version == SCORMVersion.V12
        assert manifest.title == "Test Course 1.2"

    def test_organizations_parsed(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        assert len(manifest.organizations) == 1
        assert manifest.organizations[0].identifier == "org-1"
        assert len(manifest.organizations[0].items) == 2

    def test_resources_parsed(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        assert len(manifest.resources) == 2
        assert manifest.resources[0].scorm_type == "sco"
        assert manifest.resources[0].href == "lesson1/index.html"

    def test_sco_extraction(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        scos = extract_scos(manifest)
        assert len(scos) == 2
        assert scos[0].title == "Lesson One"
        assert scos[0].launch_url == "lesson1/index.html"
        assert scos[0].sequence_number == 1
        assert scos[1].sequence_number == 2

    def test_file_refs(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        res_1 = manifest.resources[0]
        assert len(res_1.files) == 2
        assert res_1.files[0].href == "lesson1/index.html"


class TestSCORM2004Parsing:
    def test_parse_2004_structure(self, scorm2004_zip):
        manifest = parse_scorm_package(str(scorm2004_zip))
        assert manifest.identifier == "test-scorm2004"
        assert manifest.version == SCORMVersion.V2004_4TH

    def test_nested_items(self, scorm2004_zip):
        manifest = parse_scorm_package(str(scorm2004_zip))
        org = manifest.organizations[0]
        assert len(org.items) == 2
        assert len(org.items[1].children) == 1
        assert org.items[1].children[0].title == "Sub-module Beta 1"

    def test_sco_extraction_with_nested(self, scorm2004_zip):
        manifest = parse_scorm_package(str(scorm2004_zip))
        scos = extract_scos(manifest)
        assert len(scos) == 3
        assert scos[2].title == "Sub-module Beta 1"
        assert scos[2].launch_url == "beta/sub1.html"

    def test_2004_scorm_type_case(self, scorm2004_zip):
        """SCORM 2004 uses camelCase scormType, not lowercase scormtype."""
        manifest = parse_scorm_package(str(scorm2004_zip))
        for res in manifest.resources:
            assert res.scorm_type == "sco"


class TestParserErrors:
    def test_nonexistent_path(self):
        with pytest.raises(SCORMParseError, match="not found"):
            parse_scorm_package("/nonexistent/path.zip")

    def test_not_a_zip(self, tmp_path):
        fake = tmp_path / "fake.zip"
        fake.write_text("not a zip")
        with pytest.raises(SCORMParseError, match="Not a valid zip"):
            parse_scorm_package(str(fake))

    def test_no_manifest(self, tmp_path):
        import io
        import zipfile

        zip_path = tmp_path / "empty.zip"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("readme.txt", "no manifest here")
        zip_path.write_bytes(buf.getvalue())

        with pytest.raises(SCORMParseError, match="No imsmanifest.xml"):
            parse_scorm_package(str(zip_path))
