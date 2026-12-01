"""Global pytest configuration and fixtures."""

import os
import pytest
from sqlmodel import Session, select
from src.db.session import engine, init_db
from src.db.models import Company, FinancialRecord, AuditReceipt, RiskRecord

# Ensure testing environment is active for all tests ($0 cost, 100% deterministic)
os.environ["ENVIRONMENT"] = "testing"
os.environ["DEEPSEEK_API_KEY"] = "mock_test_key"


@pytest.fixture(autouse=True)
def clean_test_company():
    """Ensure clean test slate for AAPL before each test."""
    init_db()
    with Session(engine) as session:
        company = session.exec(select(Company).where(Company.ticker == "AAPL")).first()
        if company:
            records = session.exec(select(FinancialRecord).where(FinancialRecord.company_id == company.id)).all()
            for r in records:
                receipts = session.exec(select(AuditReceipt).where(AuditReceipt.financial_record_id == r.id)).all()
                for rc in receipts:
                    session.delete(rc)
                session.delete(r)
            risks = session.exec(select(RiskRecord).where(RiskRecord.company_id == company.id)).all()
            for rk in risks:
                session.delete(rk)
            session.delete(company)
            session.commit()
    yield
