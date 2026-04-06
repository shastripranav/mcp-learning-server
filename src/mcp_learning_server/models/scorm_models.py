"""SCORM data models for package and manifest representation.

Covers both 1.2 and 2004 manifest structures. Namespace constants live here
so the parser and tools can share them without circular imports.
"""

from enum import Enum

from pydantic import BaseModel


class SCORMVersion(str, Enum):
    V12 = "1.2"
    V2004_3RD = "2004 3rd Edition"
    V2004_4TH = "2004 4th Edition"


class FileRef(BaseModel):
    href: str


class Resource(BaseModel):
    identifier: str
    type: str
    href: str | None = None
    scorm_type: str | None = None
    files: list[FileRef] = []


class Item(BaseModel):
    identifier: str
    title: str
    identifierref: str | None = None
    children: list["Item"] = []


class Organization(BaseModel):
    identifier: str
    title: str
    items: list[Item] = []


class ManifestData(BaseModel):
    """Normalized representation of imsmanifest.xml for both SCORM 1.2 and 2004."""

    identifier: str | None = None
    version: SCORMVersion | None = None
    title: str | None = None
    description: str | None = None
    organizations: list[Organization] = []
    resources: list[Resource] = []
    default_org: str | None = None


class SCOInfo(BaseModel):
    id: str
    title: str
    launch_url: str | None = None
    sequence_number: int = 0


# SCORM namespace map — the main difference between 1.2 and 2004
NAMESPACES = {
    "imscp12": "http://www.imsproject.org/xsd/imscp_rootv1p1p2",
    "imscp2004": "http://www.imsglobal.org/xsd/imscp_v1p1",
    "adlcp12": "http://www.adlnet.org/xsd/adlcp_rootv1p2",
    "adlcp2004": "http://www.adlnet.org/xsd/adlcp_v1p3",
    "imsss": "http://www.imsglobal.org/xsd/imsss",
    "adlseq": "http://www.adlnet.org/xsd/adlseq_v1p3",
    "adlnav": "http://www.adlnet.org/xsd/adlnav_v1p3",
}

NS_TO_VERSION = {
    NAMESPACES["imscp12"]: "1.2",
    NAMESPACES["imscp2004"]: "2004",
}

SCHEMA_VERSION_MAP: dict[str, SCORMVersion] = {
    "1.2": SCORMVersion.V12,
    "2004 3rd edition": SCORMVersion.V2004_3RD,
    "2004 4th edition": SCORMVersion.V2004_4TH,
    "2004 3rd Edition": SCORMVersion.V2004_3RD,
    "2004 4th Edition": SCORMVersion.V2004_4TH,
}
