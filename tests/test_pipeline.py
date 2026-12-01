"""End-to-end unit test of the LangGraph consensus pipeline using offline Apple sample."""

from pathlib import Path
from src.pipeline.graph import pipeline_app
from src.db.session import engine, init_db
from src.db.models import Company, FinancialRecord
from sqlmodel import Session, select


def test_langgraph_pipeline_execution():
    """Run full LangGraph workflow on Apple 2024 Form 10-K sample text."""
    # Ensure tables exist
    init_db()

    # Load offline sample data ($0 API cost)
    sample_path = Path("data/sample_10k/apple_2024_10k_sample.txt")
    assert sample_path.exists(), "Sample file must exist"
    raw_text = sample_path.read_text(encoding="utf-8")

    initial_state = {
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "raw_text": raw_text,
        "condensed_text": "",
        "extracted_raw": {},
        "financials": None,
        "proof_receipts": [],
        "risk_radar": [],
        "math_verified": False,
        "consensus_score": 0.0,
        "errors": []
    }

    # Execute the LangGraph state machine
    final_state = pipeline_app.invoke(initial_state)

    # 1. Verify Extracted Metrics
    stmt = final_state["financials"]
    assert stmt is not None
    assert stmt.ticker == "AAPL"
    assert stmt.total_revenue == 391035.0
    assert stmt.rd_expense == 31370.0
    assert stmt.net_income == 93736.0

    # 2. Verify Deterministic Math Invariant
    assert final_state["math_verified"] is True
    assert stmt.total_assets == stmt.total_liabilities + stmt.stockholder_equity

    # 3. Verify Proof Receipts (Citations)
    receipts = final_state["proof_receipts"]
    assert len(receipts) > 0
    # Every verified receipt must have true verbatim match
    for r in receipts:
        if r.is_verified:
            assert r.source_quote != ""

    # 4. Verify Database Persistence
    with Session(engine) as session:
        db_company = session.exec(select(Company).where(Company.ticker == "AAPL")).first()
        assert db_company is not None
        assert db_company.name == "Apple Inc."

        fin_recs = session.exec(
            select(FinancialRecord).where(FinancialRecord.company_id == db_company.id)
        ).all()
        assert len(fin_recs) >= 1
        latest = fin_recs[-1]
        assert latest.total_revenue == 391035.0
        assert latest.math_verified is True
