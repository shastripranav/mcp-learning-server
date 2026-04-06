import httpx
import pytest
import respx

from mcp_learning_server.clients.lrs_client import (
    LRSAuthError,
    LRSClient,
)


@pytest.fixture
def lrs_endpoint():
    return "http://test-lrs.example.com/xapi/"


@pytest.fixture
def lrs_client(lrs_endpoint):
    return LRSClient(
        endpoint=lrs_endpoint,
        username="testkey",
        password="testsecret",
    )


class TestLRSClient:
    @respx.mock
    @pytest.mark.asyncio
    async def test_get_statements(self, lrs_client, sample_statements):
        respx.get("http://test-lrs.example.com/xapi/statements").mock(
            return_value=httpx.Response(
                200,
                json={"statements": sample_statements[:2], "more": ""},
            )
        )

        async with lrs_client:
            result = await lrs_client.get_statements(
                agent_email="john.smith@company.com",
                limit=10,
            )

        assert len(result.statements) == 2
        assert result.statements[0].actor.mbox == "mailto:john.smith@company.com"

    @respx.mock
    @pytest.mark.asyncio
    async def test_get_statements_with_verb_filter(self, lrs_client, sample_statements):
        route = respx.get("http://test-lrs.example.com/xapi/statements").mock(
            return_value=httpx.Response(
                200,
                json={"statements": [sample_statements[0]]},
            )
        )

        async with lrs_client:
            result = await lrs_client.get_statements(
                agent_email="john.smith@company.com",
                verb="completed",
            )

        assert len(result.statements) == 1
        req = route.calls[0].request
        assert "completed" in str(req.url)

    @respx.mock
    @pytest.mark.asyncio
    async def test_auth_error(self, lrs_client):
        respx.get("http://test-lrs.example.com/xapi/statements").mock(
            return_value=httpx.Response(401, text="Unauthorized")
        )

        async with lrs_client:
            with pytest.raises(LRSAuthError):
                await lrs_client.get_statements(agent_email="test@test.com")

    @respx.mock
    @pytest.mark.asyncio
    async def test_pagination(self, lrs_client, sample_statements):
        call_count = 0

        def _side_effect(request):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return httpx.Response(
                    200,
                    json={
                        "statements": sample_statements[:2],
                        "more": "statements?page=2",
                    },
                )
            return httpx.Response(
                200,
                json={"statements": sample_statements[2:4]},
            )

        respx.get(url__startswith="http://test-lrs.example.com/xapi/statements").mock(
            side_effect=_side_effect
        )

        async with lrs_client:
            all_stmts = await lrs_client.get_all_statements(
                agent_email="john.smith@company.com",
            )

        assert len(all_stmts) == 4
        assert call_count == 2

    # TODO: add test for send_statement
