"""Unit tests for the SEC EDGAR ingestion client."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import httpx
from src.ingestion.edgar import EdgarClient, KNOWN_CIKS


def test_resolve_known_cik():
    """Verify known tickers resolve without network calls."""
    client = EdgarClient()
    assert client.resolve_cik("AAPL") == "0000320193"
    assert client.resolve_cik("nvda") == "0001045810"
    assert client.resolve_cik("MSFT") == "0000789019"


def test_resolve_dynamic_cik_mock():
    """Verify dynamic CIK resolution queries SEC ticker directory."""
    client = EdgarClient()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "0": {"cik_str": 123456, "ticker": "TESTCORP", "title": "Test Corporation"}
    }
    mock_resp.raise_for_status = MagicMock()

    mock_http_client = MagicMock()
    mock_http_client.get.return_value = mock_resp

    cik = client.resolve_cik("TESTCORP", client=mock_http_client)
    assert cik == "0000123456"
    assert KNOWN_CIKS["TESTCORP"] == "0000123456"


def test_get_latest_10k_metadata_mock():
    """Verify locating the latest 10-K filing from submissions metadata."""
    client = EdgarClient()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "name": "NVIDIA CORP",
        "filings": {
            "recent": {
                "form": ["10-Q", "10-K", "8-K"],
                "accessionNumber": ["0001045810-26-000099", "0001045810-26-000021", "0001045810-26-000010"],
                "primaryDocument": ["nvda-20260426.htm", "nvda-20260125.htm", "nvda-20260115.htm"],
                "filingDate": ["2026-05-20", "2026-02-25", "2026-01-15"],
                "reportDate": ["2026-04-26", "2026-01-25", "2026-01-15"],
            }
        }
    }
    mock_resp.raise_for_status = MagicMock()

    mock_http_client = MagicMock()
    mock_http_client.get.return_value = mock_resp

    meta = client.get_latest_10k_metadata("0001045810", client=mock_http_client)
    assert meta["company_name"] == "NVIDIA CORP"
    assert meta["form"] == "10-K"
    assert meta["accession_number"] == "0001045810-26-000021"
    assert meta["filing_date"] == "2026-02-25"
    assert meta["primary_document"] == "nvda-20260125.htm"
    assert "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000021/nvda-20260125.htm" in meta["document_url"]


def test_fetch_and_save_10k_mock(tmp_path: Path):
    """Verify complete download and file saving pipeline with mocked network."""
    client = EdgarClient()
    sample_html = "<html><body><h1>Item 1A. Risk Factors</h1><p>Competition and AI chips.</p></body></html>"

    with patch.object(client, "resolve_cik", return_value="0001045810"), \
         patch.object(client, "get_latest_10k_metadata", return_value={             "cik": "0001045810",
             "company_name": "NVIDIA CORP",
             "form": "10-K",
             "accession_number": "0001045810-26-000021",
             "filing_date": "2026-02-25",
             "report_date": "2026-01-25",
             "primary_document": "nvda-20260125.htm",
             "document_url": "https://example.com/doc.htm",
         }), \
         patch.object(client, "download_filing_text", return_value="Item 1A. Risk Factors\nCompetition and AI chips."), \
         patch("src.storage.vault.upload_filing_to_vault", return_value=None):

        out_file = client.fetch_and_save_10k("NVDA", output_dir=tmp_path)
        assert out_file.exists()
        assert out_file.name == "nvda_2026_10k.txt"

        content = out_file.read_text(encoding="utf-8")
        assert "SEC FORM 10-K FILING: NVIDIA CORP" in content
        assert "Competition and AI chips" in content


def test_fetch_company_facts_mock():
    """Verify fetching and parsing official SEC Company Facts XBRL."""
    client = EdgarClient()
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "entityName": "TEST CORP",
        "facts": {
            "us-gaap": {
                "Revenues": {
                    "units": {
                        "USD": [{"form": "10-K", "fy": 2025, "val": 100000.0, "end": "2025-12-31"}]
                    }
                },
                "Assets": {
                    "units": {
                        "USD": [{"form": "10-K", "fy": 2025, "val": 500000.0, "end": "2025-12-31"}]
                    }
                },
                "Liabilities": {
                    "units": {
                        "USD": [{"form": "10-K", "fy": 2025, "val": 300000.0, "end": "2025-12-31"}]
                    }
                },
                "StockholdersEquity": {
                    "units": {
                        "USD": [{"form": "10-K", "fy": 2025, "val": 200000.0, "end": "2025-12-31"}]
                    }
                },
                "NetIncomeLoss": {
                    "units": {
                        "USD": [{"form": "10-K", "fy": 2025, "val": 25000.0, "end": "2025-12-31"}]
                    }
                }
            }
        }
    }
    mock_resp.raise_for_status = MagicMock()

    mock_http_client = MagicMock()
    mock_http_client.get.return_value = mock_resp

    with patch.object(client, "resolve_cik", return_value="0001045810"):
        facts = client.fetch_company_facts("TESTCORP", client=mock_http_client)
        assert facts["ticker"] == "TESTCORP"
        assert facts["fiscal_year"] == 2025
        assert facts["financials"]["total_revenue"] == 100000.0
        assert facts["financials"]["total_assets"] == 500000.0
        assert facts["financials"]["total_liabilities"] == 300000.0
        assert facts["financials"]["shareholders_equity"] == 200000.0
        assert facts["financials"]["net_income"] == 25000.0
        assert facts["math_verified"] is True
        assert facts["accounting_delta"] == 0.0
