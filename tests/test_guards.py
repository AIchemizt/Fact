"""Unit tests for code-level invariant guards and citation verification."""

import pytest
from src.core.schemas import FinancialStatement
from src.pipeline.guards import (
    validate_accounting_equation,
    validate_operating_math,
    verify_citation_verbatim,
    normalize_text_for_matching
)


def test_accounting_equation_pass():
    """Assets == Liabilities + Equity should pass with zero error."""
    stmt = FinancialStatement(
        company_name="Apple Inc.",
        ticker="AAPL",
        fiscal_year=2024,
        total_revenue=391035.0,
        gross_profit=180683.0,
        operating_income=123216.0,
        net_income=93736.0,
        rd_expense=31370.0,
        cash_and_equivalents=29942.0,
        total_assets=364980.0,
        total_liabilities=308030.0,
        stockholder_equity=56950.0
    )
    is_valid, err = validate_accounting_equation(stmt)
    assert is_valid is True
    assert err is None


def test_accounting_equation_detects_hallucination():
    """Deliberately corrupt Assets and ensure Python guard catches the discrepancy."""
    corrupted_stmt = FinancialStatement(
        company_name="Fake Corp",
        ticker="FAKE",
        fiscal_year=2024,
        total_revenue=100.0,
        gross_profit=50.0,
        operating_income=20.0,
        net_income=10.0,
        cash_and_equivalents=10.0,
        total_assets=999.0,  # Corrupted number!
        total_liabilities=50.0,
        stockholder_equity=30.0
    )
    is_valid, err = validate_accounting_equation(corrupted_stmt)
    assert is_valid is False
    assert "Accounting equation violation" in err
    assert "999" in err


def test_verbatim_citation_matcher():
    """Verify exact substring matching with whitespace normalization."""
    doc = """
    PART II - ITEM 8
    Total net sales:    $391,035 million
    Research and development expense was $31,370 million in fiscal 2024.
    """
    # Exact match
    assert verify_citation_verbatim("Research and development expense was $31,370 million in fiscal 2024.", doc) is True
    
    # Normalized whitespace match (multiple spaces / newline)
    assert verify_citation_verbatim("Total net sales: $391,035 million", doc) is True
    
    # Fake/hallucinated quote must fail
    assert verify_citation_verbatim("Total net sales were over $500 billion", doc) is False
