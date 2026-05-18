# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-05-18

### Added

- 13 MCP tools across three learning domains: SCORM (4), xAPI analytics (5), and course management (4)
- 4 MCP resources for direct data access: course catalog, learner profile, learner progress, and org-wide completion rates
- Dual transport support: stdio (for Claude Desktop and other local clients) and streamable-http (for remote/web clients)
- SCORM tools: package parsing, metadata extraction, SCO listing, and launch URL resolution for both SCORM 1.2 and SCORM 2004 with full namespace handling
- xAPI analytics tools: statement query against any LRS, aggregated learner progress, completion rates, skill-gap detection, and natural-language activity summaries
- Course management tools: catalog listing with filters, course detail lookup, relevance-ranked search, and personalized recommendations
- SQLite-backed course catalog seeded with 25 courses spanning Technical, Compliance, Leadership, Product, and Data Science domains
- Pydantic v2 schemas for SCORM, xAPI, and course models with validated tool inputs/outputs
- Configurable backing data sources via environment variables (LRS endpoint/credentials, SCORM storage path, course DB path, transport, host/port)
- Documented integration recipe for Claude Desktop
- Python 3.11 and 3.12 support (matrix-tested in CI)
