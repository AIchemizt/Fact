"""SQLModel relational database models for financial intelligence storage."""

from datetime import datetime, timezone
from typing import List, Optional
from sqlmodel import SQLModel, Field, Relationship


def get_utc_now() -> datetime:
    """Return timezone-aware current UTC time."""
    return datetime.now(timezone.utc)


class Company(SQLModel, table=True):
    __tablename__ = "companies"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticker: str = Field(index=True, unique=True, max_length=10)
    name: str = Field(index=True, max_length=255)
    cik: Optional[str] = Field(default=None, max_length=20)
    filing_url: Optional[str] = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=get_utc_now)

    # Relationships
    financial_records: List["FinancialRecord"] = Relationship(back_populates="company")
    risk_records: List["RiskRecord"] = Relationship(back_populates="company")


class FinancialRecord(SQLModel, table=True):
    __tablename__ = "financial_records"

    id: Optional[int] = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="companies.id", index=True)
    fiscal_year: int = Field(index=True)

    # Income Statement (in USD)
    total_revenue: float
    gross_profit: Optional[float] = Field(default=None)
    operating_income: Optional[float] = Field(default=None)
    net_income: float
    rd_expense: Optional[float] = Field(default=None)

    # Balance Sheet (in USD)
    cash_and_equivalents: float
    total_assets: float
    total_liabilities: float
    stockholder_equity: float
    total_debt: Optional[float] = Field(default=None)

    # Validation Flags
    math_verified: bool = Field(default=False)
    consensus_score: float = Field(default=1.0)
    created_at: datetime = Field(default_factory=get_utc_now)

    # Relationships
    company: Optional[Company] = Relationship(back_populates="financial_records")
    audit_receipts: List["AuditReceipt"] = Relationship(back_populates="financial_record")


class AuditReceipt(SQLModel, table=True):
    __tablename__ = "audit_receipts"

    id: Optional[int] = Field(default=None, primary_key=True)
    financial_record_id: int = Field(foreign_key="financial_records.id", index=True)
    metric_name: str = Field(index=True, max_length=100)
    raw_value: float
    unit: str = Field(default="USD", max_length=10)
    source_section: str = Field(max_length=255)
    source_quote: str
    is_verified: bool = Field(default=False)
    created_at: datetime = Field(default_factory=get_utc_now)

    # Relationships
    financial_record: Optional[FinancialRecord] = Relationship(back_populates="audit_receipts")


class RiskRecord(SQLModel, table=True):
    __tablename__ = "risk_records"

    id: Optional[int] = Field(default=None, primary_key=True)
    company_id: int = Field(foreign_key="companies.id", index=True)
    fiscal_year: int = Field(index=True)
    title: str = Field(max_length=255)
    summary: str
    category: str = Field(max_length=50)
    severity: str = Field(default="HIGH", max_length=20)
    source_quote: str
    created_at: datetime = Field(default_factory=get_utc_now)

    # Relationships
    company: Optional[Company] = Relationship(back_populates="risk_records")


class SecDirectory(SQLModel, table=True):
    __tablename__ = "sec_directory"

    id: Optional[int] = Field(default=None, primary_key=True)
    ticker: str = Field(index=True, unique=True, max_length=15)
    name: str = Field(index=True, max_length=255)
    cik: str = Field(index=True, max_length=20)
    created_at: datetime = Field(default_factory=get_utc_now)
