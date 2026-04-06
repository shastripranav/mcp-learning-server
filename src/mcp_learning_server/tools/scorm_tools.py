"""SCORM package management tools for the MCP server.

Four tools: parse_package, get_metadata, list_scos, get_launch_url.
"""

from __future__ import annotations

import json
import logging

from mcp.server.fastmcp import FastMCP

from mcp_learning_server.clients.scorm_parser import (
    SCORMParseError,
    extract_scos,
    parse_scorm_package,
)

logger = logging.getLogger(__name__)


def register_scorm_tools(mcp: FastMCP):
    @mcp.tool()
    async def scorm_parse_package(package_path: str) -> str:
        """Parse a SCORM 1.2/2004 zip package and extract its complete structure.

        Returns JSON with version, title, organizations, items, resources, and SCO list.
        """
        try:
            manifest = parse_scorm_package(package_path)
            scos = extract_scos(manifest)

            result = {
                "version": manifest.version.value if manifest.version else None,
                "title": manifest.title,
                "description": manifest.description,
                "identifier": manifest.identifier,
                "default_organization": manifest.default_org,
                "organizations": [
                    {
                        "identifier": org.identifier,
                        "title": org.title,
                        "items": _serialize_items(org.items),
                    }
                    for org in manifest.organizations
                ],
                "resources": [
                    {
                        "identifier": r.identifier,
                        "type": r.type,
                        "href": r.href,
                        "scorm_type": r.scorm_type,
                        "file_count": len(r.files),
                    }
                    for r in manifest.resources
                ],
                "scos": [s.model_dump() for s in scos],
                "sco_count": len(scos),
                "resource_count": len(manifest.resources),
            }
            return json.dumps(result, indent=2)
        except SCORMParseError as exc:
            return json.dumps({"error": str(exc)})

    @mcp.tool()
    async def scorm_get_metadata(package_path: str) -> str:
        """Get course title, description, version, and SCO count from a SCORM manifest."""
        try:
            manifest = parse_scorm_package(package_path)
            scos = extract_scos(manifest)
            total_files = sum(len(r.files) for r in manifest.resources)

            result = {
                "title": manifest.title,
                "description": manifest.description,
                "version": manifest.version.value if manifest.version else None,
                "sco_count": len(scos),
                "total_files": total_files,
            }
            return json.dumps(result, indent=2)
        except SCORMParseError as exc:
            return json.dumps({"error": str(exc)})

    @mcp.tool()
    async def scorm_list_scos(package_path: str) -> str:
        """List all Shareable Content Objects with their titles and sequencing order."""
        try:
            manifest = parse_scorm_package(package_path)
            scos = extract_scos(manifest)
            return json.dumps([s.model_dump() for s in scos], indent=2)
        except SCORMParseError as exc:
            return json.dumps({"error": str(exc)})

    @mcp.tool()
    async def scorm_get_launch_url(package_path: str, sco_id: str) -> str:
        """Get the launch URL for a specific SCO within a SCORM package."""
        try:
            manifest = parse_scorm_package(package_path)
            scos = extract_scos(manifest)

            for sco in scos:
                if sco.id == sco_id:
                    return json.dumps(
                        {
                            "sco_id": sco.id,
                            "title": sco.title,
                            "launch_url": sco.launch_url,
                        }
                    )

            return json.dumps({"error": f"SCO '{sco_id}' not found in package"})
        except SCORMParseError as exc:
            return json.dumps({"error": str(exc)})


def _serialize_items(items) -> list[dict]:
    return [
        {
            "identifier": item.identifier,
            "title": item.title,
            "identifierref": item.identifierref,
            "children": _serialize_items(item.children),
        }
        for item in items
    ]
