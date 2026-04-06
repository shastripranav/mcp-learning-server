"""Main MCP server — registers all tools and resources.

Supports both stdio (Claude Desktop, local dev) and streamable-http
(remote deployment) transports.
"""

import logging
import sys

from mcp.server.fastmcp import FastMCP

from mcp_learning_server.config import get_config
from mcp_learning_server.resources import register_resources
from mcp_learning_server.tools import (
    register_course_tools,
    register_scorm_tools,
    register_xapi_tools,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger(__name__)


def _create_server() -> FastMCP:
    cfg = get_config()
    server = FastMCP(
        "Enterprise Learning Server",
        instructions=(
            "Connect AI agents to SCORM packages, xAPI analytics, "
            "and course management systems"
        ),
        host=cfg.server_host,
        port=cfg.server_port,
    )
    register_scorm_tools(server)
    register_xapi_tools(server)
    register_course_tools(server)
    register_resources(server)
    return server


mcp = _create_server()


def main():
    cfg = get_config()
    transport = cfg.transport.lower()

    if transport == "streamable-http":
        logger.info(f"Starting MCP server (streamable-http) on {cfg.server_host}:{cfg.server_port}")
        mcp.run(transport="streamable-http")
    else:
        logger.info("Starting MCP server (stdio)")
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
