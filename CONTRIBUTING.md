# Contributing to mcp-learning-server

This is an MIT-licensed MCP (Model Context Protocol) server for learning platforms. Contributions are welcome — new tools for additional LMS providers, improved SCORM/xAPI handling, and bug reports against real-world course data are all useful.

## How to Contribute

1. Fork the repository on GitHub.
2. Branch off `main` (e.g. `feat/canvas-integration`).
3. Make your changes, run the test suite, and confirm the server still starts cleanly under both stdio and streamable-http transports.
4. Open a pull request describing the new tool or change.

## Development setup

```bash
pip install -e ".[dev]"
```

Run the server locally:

```bash
mcp-learning-server --transport stdio          # for Claude Desktop integration
mcp-learning-server --transport streamable-http --port 8765   # for HTTP clients
```

## Code style

```bash
ruff check src/ tests/
```

## Testing

```bash
pytest -v
```

If you're adding a new MCP tool, please add a test that verifies the tool's input schema, return shape, and error handling. If your tool talks to an external service, please include a mocked response.

## Questions

Open an issue with the `question` label.
