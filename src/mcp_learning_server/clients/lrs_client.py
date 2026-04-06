"""Async LRS client for querying xAPI statements.

LRS client for querying xAPI Learning Record Stores. This is read-heavy — the MCP server
mostly queries and aggregates statements rather than sending them.
"""

from __future__ import annotations

import json
import logging

import httpx

from mcp_learning_server.models.xapi_models import (
    VERB_REGISTRY,
    Statement,
    StatementResult,
)

logger = logging.getLogger(__name__)

XAPI_CONTENT_TYPE = "application/json"
XAPI_VERSION_HEADER = "X-Experience-API-Version"
XAPI_VERSION = "1.0.3"


class LRSError(Exception):
    pass


class LRSAuthError(LRSError):
    pass


class LRSConnectionError(LRSError):
    pass


class LRSClient:
    """Async client for communicating with an xAPI Learning Record Store.

    Designed for the MCP server's analytics use case — primarily GET
    operations with filtering and auto-pagination.
    """

    def __init__(
        self,
        endpoint: str,
        username: str | None = None,
        password: str | None = None,
        timeout: float = 30.0,
    ):
        self._endpoint = endpoint.rstrip("/") + "/"
        self._auth = (username, password) if username and password else None
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {
                XAPI_VERSION_HEADER: XAPI_VERSION,
                "Content-Type": XAPI_CONTENT_TYPE,
            }
            self._client = httpx.AsyncClient(
                base_url=self._endpoint,
                auth=self._auth,
                headers=headers,
                timeout=self._timeout,
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> LRSClient:
        return self

    async def __aexit__(self, *args):
        await self.close()

    def _handle_response(self, resp: httpx.Response) -> httpx.Response:
        if resp.status_code in (401, 403):
            raise LRSAuthError(f"Authentication failed: {resp.status_code}")
        if resp.status_code >= 400:
            raise LRSError(f"LRS returned {resp.status_code}: {resp.text}")
        return resp

    async def get_statements(
        self,
        *,
        agent_email: str | None = None,
        verb: str | None = None,
        activity_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int | None = None,
    ) -> StatementResult:
        """Query statements from the LRS with optional filters."""
        params = _build_query_params(
            agent_email=agent_email,
            verb=verb,
            activity_id=activity_id,
            since=since,
            until=until,
            limit=limit,
        )

        client = self._get_client()
        try:
            resp = await client.get("statements", params=params)
        except httpx.ConnectError as exc:
            raise LRSConnectionError(f"Cannot connect to LRS at {self._endpoint}") from exc

        self._handle_response(resp)
        data = resp.json()
        return StatementResult(
            statements=[Statement.model_validate(s) for s in data.get("statements", [])],
            more=data.get("more"),
        )

    async def get_all_statements(self, **kwargs) -> list[Statement]:
        """Auto-paginate through all matching statements."""
        all_stmts: list[Statement] = []
        result = await self.get_statements(**kwargs)
        all_stmts.extend(result.statements)

        # xAPI pagination uses opaque 'more' tokens, not offset
        while result.more:
            result = await self._follow_more(result.more)
            all_stmts.extend(result.statements)

        return all_stmts

    async def _follow_more(self, more_url: str) -> StatementResult:
        client = self._get_client()
        try:
            resp = await client.get(more_url)
        except httpx.ConnectError as exc:
            raise LRSConnectionError("Lost connection during pagination") from exc

        self._handle_response(resp)
        data = resp.json()
        return StatementResult(
            statements=[Statement.model_validate(s) for s in data.get("statements", [])],
            more=data.get("more"),
        )

    # TODO: add send_statement for write-path use cases
    async def send_statement(self, statement: Statement) -> str:
        client = self._get_client()
        payload = statement.model_dump(by_alias=True, exclude_none=True, mode="json")
        stmt_id = payload.get("id")

        try:
            if stmt_id:
                resp = await client.put("statements", params={"statementId": stmt_id}, json=payload)
            else:
                resp = await client.post("statements", json=[payload])
        except httpx.ConnectError as exc:
            raise LRSConnectionError("Cannot connect to LRS") from exc

        self._handle_response(resp)
        return stmt_id if stmt_id else resp.json()[0]


def _build_query_params(
    agent_email: str | None = None,
    verb: str | None = None,
    activity_id: str | None = None,
    since: str | None = None,
    until: str | None = None,
    limit: int | None = None,
) -> dict:
    params: dict = {}

    if agent_email:
        mbox = agent_email if agent_email.startswith("mailto:") else f"mailto:{agent_email}"
        params["agent"] = json.dumps({"mbox": mbox, "objectType": "Agent"})

    if verb:
        params["verb"] = verb if verb.startswith("http") else VERB_REGISTRY.get(verb.lower(), verb)

    if activity_id:
        params["activity"] = activity_id
    if since:
        params["since"] = since
    if until:
        params["until"] = until
    if limit is not None:
        params["limit"] = str(limit)

    return params
