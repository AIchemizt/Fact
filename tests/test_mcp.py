"""Unit tests for the FastMCP tool implementations."""

import pytest
from starlette.testclient import TestClient
from src.mcp.server import get_company_financials, get_risk_radar, verify_claim_citation
from src.db.session import init_db
from src.api.app import app


@pytest.fixture(autouse=True)
def seed_data():
    """Seed Apple data via TestClient before MCP tests."""
    init_db()
    with TestClient(app) as client:
        client.post("/api/v1/extract", json={"ticker": "AAPL", "company_name": "Apple Inc."})


def test_mcp_get_company_financials():
    """Verify MCP tool returns formatted financial metrics for AAPL."""
    output = get_company_financials("AAPL")
    assert "Apple Inc." in output
    assert "AAPL" in output
    assert "$391,035.00M" in output
    assert "$93,736.00M" in output
    assert "PASSED (Zero Hallucination)" in output


def test_mcp_get_risk_radar():
    """Verify MCP tool returns risk radar for AAPL."""
    output = get_risk_radar("AAPL")
    assert "Risk Radar" in output
    assert "Global Supply Chain" in output


def test_mcp_verify_claim_citation():
    """Verify MCP citation confirmation tool."""
    # Verbatim quote from Apple filing
    res = verify_claim_citation("AAPL", "Total net sales: $391,035")
    assert "✔ VERIFIED" in res

    # Bogus quote
    bogus_res = verify_claim_citation("AAPL", "Total net sales were over $1 Trillion")
    assert "⚠ UNVERIFIED" in bogus_res
