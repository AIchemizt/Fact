"""Pydantic V2 data validation schemas for financial statement extraction."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class RiskCategory(str, Enum):
    REGULATORY = "REGULATORY"
    OPERATIONAL = "OPERATIONAL"
    COMPETITIVE = "COMPETITIVE"
    FINANCIAL = "FINANCIAL"


class MetricReceipt(BaseModel):
    """Zero-Trust Proof receipt for a single extracted number."""
    metric_name: str = Field(description="Name of the financial metric")
    raw_value: float = Field(description="Numerical value in USD")
    unit: str = Field(default="USD", description="Currency unit")
    fiscal_year: int = Field(description="Fiscal year of reporting")
    source_section: str = Field(description="Exact section from Form 10-K, e.g. Item 8 Note 12")
    source_quote: str = Field(description="Verbatim substring quote from official filing")
    page_or_note: Optional[str] = Field(default=None, description="Page number or footnote reference")
    is_verified: bool = Field(default=False, description="Whether citation was verified verbatim in source")


class RiskFactor(BaseModel):
    """Key corporate risk disclosure extracted from Item 1A."""
    title: str = Field(description="Short, punchy risk headline")
    summary: str = Field(description="1-2 sentence plain English explanation")
    category: RiskCategory = Field(description="Classification of the risk")
    severity: str = Field(default="HIGH", description="HIGH, MEDIUM, or LOW")
    source_quote: str = Field(description="Verbatim supporting sentence from Section 1A")


class FinancialStatement(BaseModel):
    """Structured financial facts extracted from Form 10-K Item 8."""
    company_name: str
    ticker: str
    fiscal_year: int

    # Core Income Statement Metrics (in USD)
    total_revenue: float = Field(gt=0, description="Total net revenue")
    gross_profit: Optional[float] = Field(default=None, description="Gross profit (None for financial brokerages/services)")
    operating_income: Optional[float] = Field(default=None, description="Operating income (EBIT, None for banks/oil/insurers)")
    net_income: float = Field(description="Net income after tax")
    rd_expense: Optional[float] = Field(default=None, description="Research & Development expense (None if not reported)")

    # Core Balance Sheet Metrics (in USD)
    cash_and_equivalents: float = Field(gt=0, description="Cash, cash equivalents, and marketable securities")
    total_assets: float = Field(gt=0, description="Total consolidated assets")
    total_liabilities: float = Field(gt=0, description="Total consolidated liabilities")
    stockholder_equity: float = Field(description="Total shareholders' equity")
    total_debt: Optional[float] = Field(default=None, description="Total short and long-term debt (None if not reported)")

    @field_validator("rd_expense", "total_debt", "gross_profit", "operating_income", mode="before")
    @classmethod
    def coerce_empty_to_none(cls, v: Optional[float]) -> Optional[float]:
        """Preserve None for metrics that are not reported by a company."""
        if v is None or v == "":
            return None
        return float(v)

    # Math Invariant Check
    @field_validator("stockholder_equity")
    @classmethod
    def validate_accounting_equation(cls, equity: float, info) -> float:
        # Note: Detailed floating point equality handled in guards.py
        return equity


class ExtractionReport(BaseModel):
    """Master response schema returned by the extraction pipeline."""
    company_name: str
    ticker: str
    fiscal_year: int
    financials: FinancialStatement
    proof_receipts: List[MetricReceipt]
    risk_radar: List[RiskFactor]
    consensus_score: float = Field(default=1.0, description="Consensus agreement ratio (0.0 - 1.0)")
    math_invariant_passed: bool = Field(default=False, description="Assets == Liabilities + Equity check")
    citations_verified_count: int = Field(default=0)
    execution_time_ms: float = Field(default=0.0)
    estimated_cost_usd: float = Field(default=0.0)
