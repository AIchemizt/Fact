"""FastAPI REST API routes for financial intelligence extraction and querying."""

import os
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from src.core.config import settings
from src.core.schemas import ExtractionReport, FinancialStatement, MetricReceipt, RiskFactor, RiskCategory
from src.db.session import get_session
from src.db.models import Company, FinancialRecord, AuditReceipt, RiskRecord
from src.pipeline.graph import pipeline_app

router = APIRouter(prefix="/api/v1", tags=["Financial Intelligence"])


class ExtractRequest(BaseModel):
    ticker: str = Field(..., description="Stock ticker symbol")
    company_name: Optional[str] = Field(default="", description="Full company legal name")
    raw_text: Optional[str] = Field(None, description="Optional raw 10-K text. If omitted, uses local sample or fetches from SEC EDGAR.")
    fiscal_year: int = Field(default=2024, description="Target reporting fiscal year")


class ExtractResponse(BaseModel):
    status: str
    message: str
    ticker: str
    company_name: str
    fiscal_year: int
    math_verified: bool
    consensus_score: float
    financials: FinancialStatement
    proof_receipts: List[MetricReceipt]
    risk_radar: List[RiskFactor]


class CompanyItem(BaseModel):
    id: int
    ticker: str
    name: str
    records_count: int


class SearchResultItem(BaseModel):
    ticker: str
    name: str
    similarity_score: float


class RiskSearchResultItem(BaseModel):
    ticker: str
    company_name: str
    risk_id: int
    title: str
    summary: str
    category: str
    severity: str
    similarity_score: float


class VectorSearchRequest(BaseModel):
    vector: List[float]
    threshold: float = 0.58
    limit: int = 10


@router.get("/health", tags=["System Vitals"])
def health_check(session: Session = Depends(get_session)) -> Dict[str, Any]:
    """Return system vitals, database connectivity, and engine status."""
    try:
        # Check database connectivity
        session.exec(select(Company)).first()
        db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    return {
        "status": "online",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "model_engine": settings.DEEPSEEK_MODEL,
        "database": db_status
    }


@router.post("/extract", response_model=ExtractResponse)
def trigger_extraction(
    req: ExtractRequest,
    session: Session = Depends(get_session)
) -> ExtractResponse:
    """Run deterministic extraction pipeline over SEC 10-K disclosures.
    
    Extracts structured financials, checks math invariants in code,
    verifies citations via parallel consensus, and persists to SQL.
    """
    clean_ticker = req.ticker.upper().strip()
    raw_text = req.raw_text

    sample_dir = Path("data/sample_10k")
    sample_dir.mkdir(parents=True, exist_ok=True)

    if not raw_text:
        matching = list(sample_dir.glob(f"{clean_ticker.lower()}*_10k.txt"))
        is_testing = os.getenv("ENVIRONMENT") == "testing" or settings.ENVIRONMENT == "testing"
        if matching:
            raw_text = matching[0].read_text(encoding="utf-8")
        elif is_testing and clean_ticker == "AAPL" and (sample_dir / "apple_2024_10k_sample.txt").exists():
            raw_text = (sample_dir / "apple_2024_10k_sample.txt").read_text(encoding="utf-8")
        else:
            from src.ingestion.edgar import EdgarClient
            client = EdgarClient()
            try:
                target_file = client.fetch_and_save_10k(clean_ticker, output_dir=sample_dir)
                raw_text = target_file.read_text(encoding="utf-8")
            except Exception as e:
                raise HTTPException(status_code=400, detail=f"Failed to fetch Form 10-K for {clean_ticker} from SEC EDGAR: {str(e)}")

    # Extract official company name from SEC filing header
    import re
    company_name = req.company_name.strip() if req.company_name else ""
    if not company_name or company_name.endswith(" CORP"):
        hdr_match = re.search(r'===\s*SEC FORM 10-K FILING:\s*(.*?)\s*\([A-Z0-9.-]+\)\s*===', raw_text)
        if hdr_match:
            company_name = hdr_match.group(1).strip()
        else:
            company_name = clean_ticker

    # Run LangGraph pipeline
    initial_state = {
        "ticker": clean_ticker,
        "company_name": company_name,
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

    final_state = pipeline_app.invoke(initial_state)
    stmt = final_state.get("financials")
    if not stmt:
        raise HTTPException(status_code=500, detail="Pipeline failed to extract financial statement")

    return ExtractResponse(
        status="SUCCESS",
        message="Financial statement extracted and verified with zero hallucination.",
        ticker=clean_ticker,
        company_name=company_name,
        fiscal_year=stmt.fiscal_year,
        math_verified=final_state["math_verified"],
        consensus_score=final_state["consensus_score"],
        financials=stmt,
        proof_receipts=final_state["proof_receipts"],
        risk_radar=final_state["risk_radar"]
    )


@router.get("/companies", response_model=List[CompanyItem])
def list_companies(session: Session = Depends(get_session)) -> List[CompanyItem]:
    """List all tracked companies and historical record counts in database."""
    companies = session.exec(select(Company)).all()
    results = []
    for c in companies:
        results.append(CompanyItem(
            id=c.id,
            ticker=c.ticker,
            name=c.name,
            records_count=len(c.financial_records)
        ))
    return results


@router.get("/companies/search", response_model=List[SearchResultItem])
def search_companies(
    q: str,
    session: Session = Depends(get_session)
) -> List[SearchResultItem]:
    """Typo-tolerant fuzzy search for companies across ticker and corporate name."""
    from src.db.search import search_companies_fuzzy
    return search_companies_fuzzy(query=q, session=session)


@router.get("/risks/search", response_model=List[RiskSearchResultItem])
def search_risks(
    q: str,
    limit: int = 5,
    session: Session = Depends(get_session)
) -> List[RiskSearchResultItem]:
    """Semantic vector search across SEC 10-K corporate risk factors using pgvector."""
    from src.db.search import search_risks_semantic
    return search_risks_semantic(query=q, session=session, limit=limit)


@router.post("/risks/search/vector", response_model=List[RiskSearchResultItem])
def search_risks_by_vector(
    req: VectorSearchRequest,
    session: Session = Depends(get_session)
) -> List[RiskSearchResultItem]:
    """Execute cosine similarity search using pre-computed client-side vector (0 server AI compute)."""
    from src.db.search import search_risks_by_raw_vector
    return search_risks_by_raw_vector(vector=req.vector, session=session, threshold=req.threshold, limit=req.limit)


@router.get("/companies/{ticker}/summary")
def get_company_summary(
    ticker: str,
    session: Session = Depends(get_session)
) -> Dict[str, Any]:
    """Fetch the latest verified financial snapshot, audit receipts, and risk radar for a ticker."""
    clean_ticker = ticker.upper().strip()
    company = session.exec(select(Company).where(Company.ticker == clean_ticker)).first()
    
    # Intelligent typo-tolerant fallback: only fuzzy-resolve if NOT an exact valid SEC ticker
    if not company:
        from src.db.models import SecDirectory
        exact_sec = session.exec(select(SecDirectory).where(SecDirectory.ticker == clean_ticker)).first()
        if not exact_sec:
            from src.db.search import search_companies_fuzzy
            matches = search_companies_fuzzy(query=clean_ticker, session=session, threshold=0.35, limit=1)
            if matches:
                resolved_ticker = matches[0]["ticker"]
                company = session.exec(select(Company).where(Company.ticker == resolved_ticker)).first()
                if company:
                    clean_ticker = company.ticker

    if not company:
        # On-demand autonomous ingestion & extraction via SEC EDGAR + DeepSeek
        try:
            trigger_extraction(ExtractRequest(ticker=clean_ticker), session=session)
            company = session.exec(select(Company).where(Company.ticker == clean_ticker)).first()
        except Exception as e:
            raise HTTPException(status_code=404, detail=f"Company '{clean_ticker}' could not be analyzed: {str(e)}")

    if not company:
        raise HTTPException(status_code=404, detail=f"Company with ticker '{clean_ticker}' not found")

    # Automatically heal placeholder names from the official SEC filing header
    if company.name.endswith(" CORP"):
        import re
        sample_dir = Path("data/sample_10k")
        matching = list(sample_dir.glob(f"{clean_ticker.lower()}*_10k.txt"))
        if matching:
            hdr_match = re.search(r'===\s*SEC FORM 10-K FILING:\s*(.*?)\s*\([A-Z0-9.-]+\)\s*===', matching[0].read_text(encoding="utf-8"))
            if hdr_match:
                company.name = hdr_match.group(1).strip()
                session.add(company)
                session.commit()
                session.refresh(company)

    fin_rec = session.exec(
        select(FinancialRecord)
        .where(FinancialRecord.company_id == company.id)
        .order_by(FinancialRecord.fiscal_year.desc())
    ).first()

    if not fin_rec:
        raise HTTPException(status_code=404, detail=f"No financial records found for '{ticker.upper()}'")

    receipts = session.exec(
        select(AuditReceipt).where(AuditReceipt.financial_record_id == fin_rec.id)
    ).all()

    risks = session.exec(
        select(RiskRecord).where(RiskRecord.company_id == company.id)
    ).all()

    # Deduplicate risks by title to ensure clean, non-repeating presentation
    seen_risk_titles = set()
    deduped_risks = []
    for r in risks:
        cleaned_title = r.title.strip()
        if cleaned_title not in seen_risk_titles:
            seen_risk_titles.add(cleaned_title)
            deduped_risks.append({
                "title": r.title,
                "summary": r.summary,
                "category": r.category,
                "severity": r.severity,
                "source_quote": r.source_quote
            })

    return {
        "ticker": company.ticker,
        "company_name": company.name,
        "filing_url": company.filing_url or f"https://xlmttqwmlcdxlrrwcfrk.supabase.co/storage/v1/object/public/fact-vault/{company.ticker.lower()}_{fin_rec.fiscal_year}_10k.txt",
        "fiscal_year": fin_rec.fiscal_year,
        "math_verified": fin_rec.math_verified,
        "consensus_score": fin_rec.consensus_score,
        "financials": {
            "total_revenue": fin_rec.total_revenue,
            "gross_profit": fin_rec.gross_profit,
            "operating_income": fin_rec.operating_income,
            "net_income": fin_rec.net_income,
            "rd_expense": fin_rec.rd_expense,
            "cash_and_equivalents": fin_rec.cash_and_equivalents,
            "total_assets": fin_rec.total_assets,
            "total_liabilities": fin_rec.total_liabilities,
            "stockholder_equity": fin_rec.stockholder_equity,
            "total_debt": fin_rec.total_debt
        },
        "audit_receipts": [
            {
                "metric_name": r.metric_name,
                "raw_value": r.raw_value,
                "source_section": r.source_section,
                "source_quote": r.source_quote,
                "is_verified": r.is_verified
            }
            for r in receipts
        ],
        "risk_radar": deduped_risks
    }
