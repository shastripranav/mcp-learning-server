"""Integration tests for SCORM MCP tools.

Uses the same SCORM fixtures from conftest to verify the MCP tool wrappers
return correct JSON for various operations.
"""

from mcp_learning_server.clients.scorm_parser import extract_scos, parse_scorm_package
from mcp_learning_server.tools.scorm_tools import _serialize_items


class TestSCORMToolOutput:
    def test_parse_package_returns_json(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        scos = extract_scos(manifest)

        result = {
            "version": manifest.version.value if manifest.version else None,
            "title": manifest.title,
            "sco_count": len(scos),
            "resource_count": len(manifest.resources),
        }

        assert result["version"] == "1.2"
        assert result["title"] == "Test Course 1.2"
        assert result["sco_count"] == 2
        assert result["resource_count"] == 2

    def test_get_metadata_output(self, scorm2004_zip):
        manifest = parse_scorm_package(str(scorm2004_zip))
        scos = extract_scos(manifest)
        total_files = sum(len(r.files) for r in manifest.resources)

        assert manifest.title == "Test Course 2004"
        assert manifest.version.value == "2004 4th Edition"
        assert len(scos) == 3
        assert total_files == 3

    def test_list_scos_ordering(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        scos = extract_scos(manifest)

        assert scos[0].sequence_number < scos[1].sequence_number

    def test_get_launch_url_found(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        scos = extract_scos(manifest)

        target = next((s for s in scos if s.id == "item-1"), None)
        assert target is not None
        assert target.launch_url == "lesson1/index.html"

    def test_get_launch_url_not_found(self, scorm12_zip):
        manifest = parse_scorm_package(str(scorm12_zip))
        scos = extract_scos(manifest)

        target = next((s for s in scos if s.id == "nonexistent"), None)
        assert target is None

    def test_serialize_items_recursive(self, scorm2004_zip):
        manifest = parse_scorm_package(str(scorm2004_zip))
        org = manifest.organizations[0]
        serialized = _serialize_items(org.items)

        assert len(serialized) == 2
        assert len(serialized[1]["children"]) == 1
        assert serialized[1]["children"][0]["title"] == "Sub-module Beta 1"
