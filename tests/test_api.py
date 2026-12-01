"""Asynchronous integration tests for the FastAPI REST API."""

import pytest
from httpx import AsyncClient, ASGITransport
from src.api.app import app
from src.db.session import init_db


@pytest.fixture(autouse=True)
def setup_db():
    """Ensure database tables are initialized before tests."""
    init_db()


@pytest.mark.asyncio
async def test_health_check_endpoint():
    """Verify /api/v1/health returns online status and valid DB connection."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "online"
        assert data["app"] == "fact"
        assert data["database"] == "healthy"


@pytest.mark.asyncio
async def test_trigger_extraction_endpoint():
    """Verify POST /api/v1/extract parses Apple sample text and returns verified report."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "ticker": "AAPL",
            "company_name": "Apple Inc.",
            "fiscal_year": 2024
        }
        response = await client.post("/api/v1/extract", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "SUCCESS"
        assert data["ticker"] == "AAPL"
        assert data["math_verified"] is True
        assert data["financials"]["total_revenue"] == 391035.0
        assert data["financials"]["rd_expense"] == 31370.0
        assert len(data["proof_receipts"]) > 0


@pytest.mark.asyncio
async def test_get_companies_and_summary_endpoint():
    """Verify GET /api/v1/companies and GET /api/v1/companies/{ticker}/summary."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # First ensure extraction is done
        await client.post("/api/v1/extract", json={"ticker": "AAPL", "company_name": "Apple Inc."})

        # List companies
        resp_list = await client.get("/api/v1/companies")
        assert resp_list.status_code == 200
        companies = resp_list.json()
        assert any(c["ticker"] == "AAPL" for c in companies)

        # Get summary for AAPL
        resp_summary = await client.get("/api/v1/companies/AAPL/summary")
        assert resp_summary.status_code == 200
        summary = resp_summary.json()
        assert summary["ticker"] == "AAPL"
        assert summary["company_name"] == "Apple Inc."
        assert summary["math_verified"] is True
        assert summary["financials"]["net_income"] == 93736.0
        assert len(summary["audit_receipts"]) > 0
        assert len(summary["risk_radar"]) > 0


@pytest.mark.asyncio
async def test_fuzzy_search_and_typo_resolution():
    """Verify /api/v1/companies/search and fuzzy resolution for typos like 'Aplpe'."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Ensure AAPL exists in database
        await client.post("/api/v1/extract", json={"ticker": "AAPL", "company_name": "Apple Inc."})

        # Test fuzzy search endpoint with misspelling 'Aplpe'
        resp_search = await client.get("/api/v1/companies/search?q=Aplpe")
        assert resp_search.status_code == 200
        matches = resp_search.json()
        assert len(matches) > 0
        assert matches[0]["ticker"] == "AAPL"

        # Test summary endpoint resolving typo 'Aplpe' to AAPL
        resp_typo = await client.get("/api/v1/companies/Aplpe/summary")
        assert resp_typo.status_code == 200
        summary = resp_typo.json()
        assert summary["ticker"] == "AAPL"


@pytest.mark.asyncio
async def test_semantic_risk_search_endpoint():
    """Verify /api/v1/risks/search returns semantically relevant risk factors."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Ensure AAPL is extracted so risks exist
        await client.post("/api/v1/extract", json={"ticker": "AAPL", "company_name": "Apple Inc."})

        # Search for supply chain disruptions in plain English
        resp = await client.get("/api/v1/risks/search?q=supply+chain+fabrication+disruptions")
        assert resp.status_code == 200
        matches = resp.json()
        assert len(matches) > 0
        # Cosine similarity should be positive
        assert matches[0]["similarity_score"] > 0.3
        assert "ticker" in matches[0]
        assert "title" in matches[0]


@pytest.mark.asyncio
async def test_client_side_vector_search_endpoint():
    """Verify POST /api/v1/risks/search/vector processes pre-computed client vectors."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 384-dimensional vector from client CPU
        dummy_vector = [0.01] * 384
        payload = {
            "vector": dummy_vector,
            "threshold": 0.0,
            "limit": 3
        }
        resp = await client.post("/api/v1/risks/search/vector", json=payload)
        assert resp.status_code == 200
        matches = resp.json()
        assert len(matches) > 0
        assert "ticker" in matches[0]
        assert "similarity_score" in matches[0]

