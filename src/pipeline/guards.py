"""Deterministic code-level invariant guards for financial verification.

Core Philosophy: 'Hard invariants belong in CODE, not prompts.'
"""

import re
from typing import Tuple, List, Optional
from src.core.schemas import FinancialStatement, MetricReceipt


def normalize_text_for_matching(text: str) -> str:
    """Normalize whitespace and punctuation for resilient verbatim matching."""
    # Replace all whitespace sequences (including newlines and non-breaking spaces) with a single space
    cleaned = re.sub(r'\s+', ' ', text)
    return cleaned.strip().lower()


def verify_citation_verbatim(quote: str, raw_document: str) -> bool:
    """Assert that the extracted quote exists word-for-word in the official source text.
    
    Zero-tolerance for hallucinated quotes.
    """
    if not quote or not raw_document:
        return False

    norm_quote = normalize_text_for_matching(quote)
    norm_doc = normalize_text_for_matching(raw_document)

    # Substring check on normalized strings
    return norm_quote in norm_doc


def validate_accounting_equation(stmt: FinancialStatement, tolerance: float = 1.0) -> Tuple[bool, Optional[str]]:
    """Enforce the Fundamental Accounting Equation:
    
    Total Assets == Total Liabilities + Shareholders' Equity
    
    Returns (True, None) if valid, or (False, error_message) if violated.
    """
    expected_assets = stmt.total_liabilities + stmt.stockholder_equity
    delta = abs(stmt.total_assets - expected_assets)

    if delta > tolerance:
        return (
            False,
            f"Accounting equation violation: Assets (${stmt.total_assets:,.2f}) != "
            f"Liabilities (${stmt.total_liabilities:,.2f}) + Equity (${stmt.stockholder_equity:,.2f}). "
            f"Discrepancy: ${delta:,.2f}"
        )
    return (True, None)


def validate_operating_math(stmt: FinancialStatement) -> Tuple[bool, List[str]]:
    """Enforce logical sanity checks on corporate operations:
    1. Gross Profit must be <= Total Revenue (if gross profit is reported)
    2. R&D Expense must be <= Total Revenue (if R&D is reported)
    3. Operating Income must be <= Gross Profit (if gross profit is reported)
    """
    violations = []

    if stmt.gross_profit is not None:
        if stmt.gross_profit > stmt.total_revenue:
            violations.append(
                f"Gross profit (${stmt.gross_profit:,.2f}) exceeds total revenue (${stmt.total_revenue:,.2f})"
            )

        if stmt.operating_income is not None and stmt.operating_income > stmt.gross_profit:
            violations.append(
                f"Operating income (${stmt.operating_income:,.2f}) exceeds gross profit (${stmt.gross_profit:,.2f})"
            )

    rd = stmt.rd_expense or 0.0
    if rd > stmt.total_revenue:
        violations.append(
            f"R&D expense (${rd:,.2f}) exceeds total revenue (${stmt.total_revenue:,.2f})"
        )

    return (len(violations) == 0, violations)
