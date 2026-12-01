"""Unit tests for Pydantic V2 schemas and SQLModel persistence."""

import pytest
from sqlmodel import Session, select, create_engine, SQLModel
from src.core.schemas import FinancialStatement, MetricReceipt, RiskFactor, RiskCategory
from src.db.models import Company, FinancialRecord, AuditReceipt, RiskRecord


@pytest.fixture
def test_engine():
    """In-memory SQLite engine for isolated unit testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    SQLModel.metadata.create_all(engine)
    return engine


def test_financial_statement_schema_validation():
    """Test that Apple FY2024 financial numbers parse and validate cleanly."""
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
        stockholder_equity=56950.0,
        total_debt=91831.0
    )
    assert stmt.ticker == "AAPL"
    assert stmt.total_revenue == 391035.0
    # Core Balance Sheet Invariant: Assets == Liabilities + Equity
    assert stmt.total_assets == stmt.total_liabilities + stmt.stockholder_equity


def test_zero_trust_metric_receipt():
    """Test Zero-Trust Proof receipt schema."""
    receipt = MetricReceipt(
        metric_name="rd_expense",
        raw_value=31370.0,
        unit="USD",
        fiscal_year=2024,
        source_section="Item 8 — Consolidated Statements of Operations",
        source_quote="Research and development: $31,370",
        page_or_note="Note 12",
        is_verified=True
    )
    assert receipt.is_verified is True
    assert "31,370" in receipt.source_quote


def test_sqlmodel_database_crud(test_engine):
    """Test full relational CRUD operations in SQLite."""
    with Session(test_engine) as session:
        # 1. Create Company
        company = Company(ticker="AAPL", name="Apple Inc.", cik="0000320193")
        session.add(company)
        session.commit()
        session.refresh(company)

        assert company.id is not None

        # 2. Add Financial Record
        fin = FinancialRecord(
            company_id=company.id,
            fiscal_year=2024,
            total_revenue=391035.0,
            gross_profit=180683.0,
            operating_income=123216.0,
            net_income=93736.0,
            rd_expense=31370.0,
            cash_and_equivalents=29942.0,
            total_assets=364980.0,
            total_liabilities=308030.0,
            stockholder_equity=56950.0,
            total_debt=91831.0,
            math_verified=True,
            consensus_score=1.0
        )
        session.add(fin)
        session.commit()
        session.refresh(fin)

        # 3. Add Audit Receipt
        receipt = AuditReceipt(
            financial_record_id=fin.id,
            metric_name="total_revenue",
            raw_value=391035.0,
            source_section="Item 8",
            source_quote="Total net sales: $391,035",
            is_verified=True
        )
        session.add(receipt)
        session.commit()

        # 4. Query with Relationships
        query = select(Company).where(Company.ticker == "AAPL")
        db_company = session.exec(query).first()
        assert db_company is not None
        assert len(db_company.financial_records) == 1
        assert db_company.financial_records[0].net_income == 93736.0
        assert len(db_company.financial_records[0].audit_receipts) == 1
        assert db_company.financial_records[0].audit_receipts[0].is_verified is True
