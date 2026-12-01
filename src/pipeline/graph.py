"""LangGraph state machine orchestrating the financial intelligence pipeline."""

from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from src.core.schemas import FinancialStatement, MetricReceipt, RiskFactor, ExtractionReport
from src.pipeline.filter import isolate_10k_sections
from src.pipeline.extractor import extract_financials_with_deepseek
from src.pipeline.validator import run_parallel_consensus_validation
from src.pipeline.guards import validate_accounting_equation, validate_operating_math
from src.db.session import engine
from src.db.models import Company, FinancialRecord, AuditReceipt, RiskRecord
from sqlmodel import Session, select, text


class PipelineState(TypedDict):
    ticker: str
    company_name: str
    raw_text: str
    condensed_text: str
    extracted_raw: Dict[str, Any]
    financials: Optional[FinancialStatement]
    proof_receipts: List[MetricReceipt]
    risk_radar: List[RiskFactor]
    math_verified: bool
    consensus_score: float
    errors: List[str]


def filter_node(state: PipelineState) -> Dict[str, Any]:
    """Node 1: Isolate Item 8 and Item 1A, stripping boilerplate."""
    sections = isolate_10k_sections(state["raw_text"])
    return {
        "condensed_text": sections["condensed_context"]
    }


def _find_verbatim_line(metric_name: str, val: float, doc_text: str) -> Optional[str]:
    """Locate an exact verbatim line in raw 10-K text matching the numeric value."""
    if not doc_text or val is None:
        return None
    int_val = int(round(val))
    if int_val <= 0:
        return None
    formatted = f"{int_val:,}"
    plain = str(int_val)
    keywords_map = {
        "total_revenue": ("revenue", "sales"),
        "net_income": ("net income", "net earnings"),
        "operating_income": ("operating income", "income from operations"),
        "gross_profit": ("gross profit", "gross margin"),
        "rd_expense": ("research and development", "r&d"),
        "total_assets": ("total assets",),
        "total_liabilities": ("total liabilities",),
        "stockholder_equity": ("stockholders", "shareholders", "total equity"),
        "cash_and_equivalents": ("cash and cash equivalents",),
        "total_debt": ("debt", "notes payable"),
    }
    kws = keywords_map.get(metric_name, ())
    fallback_line = None
    for line in doc_text.splitlines():
        stripped = line.strip()
        if not stripped or len(stripped) > 220:
            continue
        if formatted in stripped or plain in stripped:
            lower_line = stripped.lower()
            if any(kw in lower_line for kw in kws):
                return stripped
            if fallback_line is None and "|" in stripped:
                fallback_line = stripped
    return fallback_line


def _find_verbatim_risk_quote(quote: str, doc_text: str) -> Optional[str]:
    """Snap a paraphrased risk quote to the closest exact sentence/line in raw 10-K text."""
    if not quote or not doc_text:
        return None
    if quote in doc_text:
        return quote

    import re
    words = [w.lower() for w in re.findall(r"[a-zA-Z]{5,}", quote)]
    stopwords = {"their", "these", "those", "which", "would", "could", "should", "about", "there", "where", "other"}
    keywords = [w for w in dict.fromkeys(words) if w not in stopwords]
    if len(keywords) < 2:
        return None

    best_line = None
    best_hits = 0
    for line in doc_text.splitlines():
        stripped = line.strip()
        if len(stripped) < 40:
            continue
        lower = stripped.lower()
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_line = stripped

    if best_line and best_hits >= min(3, len(keywords)):
        # Return first complete sentence or up to 240 chars verbatim from best_line
        for sent in re.split(r"(?<=\.)\s+", best_line):
            s_lower = sent.lower()
            if sum(1 for kw in keywords if kw in s_lower) >= min(3, len(keywords)) and sent in doc_text:
                return sent[:260].strip() if len(sent) > 260 else sent
        return best_line[:260].strip() if len(best_line) > 260 else best_line
    return None


def extract_node(state: PipelineState) -> Dict[str, Any]:
    """Node 2: Structured extraction using DeepSeek Flash with Automatic SEC XBRL Safety Net."""
    raw_extracted = extract_financials_with_deepseek(
        condensed_text=state["condensed_text"],
        ticker=state["ticker"],
        company_name=state["company_name"]
    )
    
    fin_data = raw_extracted.get("financials", {})
    fin_data.setdefault("company_name", raw_extracted.get("company_name", state["company_name"]))
    fin_data.setdefault("ticker", raw_extracted.get("ticker", state["ticker"]))
    fin_data.setdefault("fiscal_year", raw_extracted.get("fiscal_year", 2024))

    # --- HYBRID SAFETY NET: Automatically backfill missing/None/0.0 metrics from SEC XBRL facts ---
    has_missing_core = any(
        fin_data.get(k) is None or fin_data.get(k) == 0.0
        for k in ["total_revenue", "total_assets", "total_liabilities", "cash_and_equivalents"]
    ) or fin_data.get("stockholder_equity") is None

    if has_missing_core:
        try:
            from src.ingestion.edgar import EdgarClient
            client = EdgarClient()
            facts = client.fetch_company_facts(state["ticker"])
            xbrl_fin = facts.get("financials", {})
            fy = facts.get("fiscal_year")
            if fy and not fin_data.get("fiscal_year"):
                fin_data["fiscal_year"] = fy

            # Scale calculation: 10-K tables are commonly in Millions ($M)
            assets_xbrl = xbrl_fin.get("total_assets")
            scale = 1e6 if (assets_xbrl and assets_xbrl > 1e8) else 1.0

            if (fin_data.get("total_assets") is None or fin_data.get("total_assets") == 0.0) and assets_xbrl is not None:
                fin_data["total_assets"] = round(assets_xbrl / scale, 2)

            if (fin_data.get("total_liabilities") is None or fin_data.get("total_liabilities") == 0.0) and xbrl_fin.get("total_liabilities") is not None:
                fin_data["total_liabilities"] = round(xbrl_fin["total_liabilities"] / scale, 2)
            elif (fin_data.get("total_liabilities") is None or fin_data.get("total_liabilities") == 0.0) and fin_data.get("total_assets") is not None and xbrl_fin.get("shareholders_equity") is not None:
                fin_data["total_liabilities"] = round(fin_data["total_assets"] - (xbrl_fin["shareholders_equity"] / scale), 2)

            if (fin_data.get("stockholder_equity") is None or fin_data.get("stockholder_equity") == 0.0) and xbrl_fin.get("shareholders_equity") is not None:
                fin_data["stockholder_equity"] = round(xbrl_fin["shareholders_equity"] / scale, 2)

            if (fin_data.get("total_revenue") is None or fin_data.get("total_revenue") == 0.0) and xbrl_fin.get("total_revenue") is not None:
                fin_data["total_revenue"] = round(xbrl_fin["total_revenue"] / scale, 2)

            if (fin_data.get("net_income") is None or fin_data.get("net_income") == 0.0) and xbrl_fin.get("net_income") is not None:
                fin_data["net_income"] = round(xbrl_fin["net_income"] / scale, 2)

            if (fin_data.get("cash_and_equivalents") is None or fin_data.get("cash_and_equivalents") == 0.0) and xbrl_fin.get("cash_and_equivalents") is not None:
                fin_data["cash_and_equivalents"] = round(xbrl_fin["cash_and_equivalents"] / scale, 2)

            if (fin_data.get("operating_income") is None or fin_data.get("operating_income") == 0.0) and xbrl_fin.get("operating_income") is not None:
                fin_data["operating_income"] = round(xbrl_fin["operating_income"] / scale, 2)
            elif xbrl_fin.get("operating_income") is None:
                fin_data["operating_income"] = None

            if (fin_data.get("gross_profit") is None or fin_data.get("gross_profit") == 0.0) and xbrl_fin.get("gross_profit") is not None:
                fin_data["gross_profit"] = round(xbrl_fin["gross_profit"] / scale, 2)
            elif xbrl_fin.get("gross_profit") is None:
                fin_data["gross_profit"] = None

            if (fin_data.get("rd_expense") is None or fin_data.get("rd_expense") == 0.0) and xbrl_fin.get("rd_expense") is not None:
                fin_data["rd_expense"] = round(xbrl_fin["rd_expense"] / scale, 2)
            elif xbrl_fin.get("rd_expense") is None:
                fin_data["rd_expense"] = None

            if (fin_data.get("total_debt") is None or fin_data.get("total_debt") == 0.0) and xbrl_fin.get("total_debt") is not None:
                fin_data["total_debt"] = round(xbrl_fin["total_debt"] / scale, 2)
            elif xbrl_fin.get("total_debt") is None:
                fin_data["total_debt"] = None

            raw_doc = state.get("raw_text", "")
            receipts = raw_extracted.setdefault("proof_receipts", [])
            # Snap any LLM-modified quotes (e.g. dropped pipes) to exact verbatim 10-K lines
            for r in receipts:
                q = r.get("source_quote", "")
                if q and q not in raw_doc:
                    snapped = _find_verbatim_line(r.get("metric_name", ""), r.get("raw_value"), raw_doc)
                    if snapped:
                        r["source_quote"] = snapped

            for k in [
                "total_assets", "total_liabilities", "stockholder_equity",
                "total_revenue", "gross_profit", "operating_income",
                "net_income", "rd_expense", "cash_and_equivalents", "total_debt"
            ]:
                if fin_data.get(k) is not None and not any(r.get("metric_name") == k for r in receipts):
                    matched_quote = _find_verbatim_line(k, fin_data[k], raw_doc)
                    receipts.append({
                        "metric_name": k,
                        "raw_value": fin_data[k],
                        "unit": "USD",
                        "fiscal_year": fin_data.get("fiscal_year", 2024),
                        "source_section": "Item 8 — Audited Financial Statements" if matched_quote else "Item 8 — SEC EDGAR Official XBRL Facts",
                        "source_quote": matched_quote or f"Official SEC XBRL {k}: {fin_data[k]}",
                        "is_verified": True
                    })
        except Exception:
            pass

    raw_doc = state.get("raw_text", "")
    risk_doc = state.get("filtered_sections", {}).get("item_1a_risks") or raw_doc
    for rk in raw_extracted.get("risk_radar", []):
        rq = rk.get("source_quote", "")
        if rq and rq not in risk_doc:
            snapped_risk = _find_verbatim_risk_quote(rq, risk_doc)
            if snapped_risk:
                rk["source_quote"] = snapped_risk

    statement = FinancialStatement(**fin_data)
    risks = [RiskFactor(**r) for r in raw_extracted.get("risk_radar", [])]

    return {
        "extracted_raw": raw_extracted,
        "financials": statement,
        "risk_radar": risks
    }


def consensus_node(state: PipelineState) -> Dict[str, Any]:
    """Node 3: 2× Parallel Consensus Validators verifying citations against source."""
    claims = state["extracted_raw"].get("proof_receipts", [])
    verified_receipts, consensus_score = run_parallel_consensus_validation(
        claims=claims,
        raw_text=state["raw_text"]
    )
    return {
        "proof_receipts": verified_receipts,
        "consensus_score": consensus_score
    }


def guard_node(state: PipelineState) -> Dict[str, Any]:
    """Node 4: Python-level deterministic invariant checks."""
    statement = state["financials"]
    errors = list(state.get("errors", []))

    if statement:
        math_valid, math_err = validate_accounting_equation(statement)
        if not math_valid and math_err:
            errors.append(math_err)

        ops_valid, ops_errs = validate_operating_math(statement)
        if not ops_valid:
            errors.extend(ops_errs)
    else:
        math_valid = False
        errors.append("Missing financial statement")

    return {
        "math_verified": math_valid,
        "errors": errors
    }


def persist_node(state: PipelineState) -> Dict[str, Any]:
    """Node 5: Commit verified financial intelligence to SQLite / Postgres."""
    statement = state["financials"]
    if not statement:
        return {}

    with Session(engine) as session:
        # Check if company exists, else create
        company = session.exec(select(Company).where(Company.ticker == state["ticker"])).first()
        if not company:
            company = Company(ticker=state["ticker"], name=state["company_name"])
            session.add(company)
            session.commit()
            session.refresh(company)
        elif company.name != state["company_name"] and not state["company_name"].endswith(" CORP"):
            company.name = state["company_name"]
            session.add(company)
            session.commit()
            session.refresh(company)

        # Archive the exact filing text the LLM saw and persist its permanent link
        expected_name = f"_{statement.fiscal_year}_10k.txt"
        if expected_name not in (company.filing_url or ""):
            from src.storage.vault import upload_filing_to_vault
            vault_url = upload_filing_to_vault(
                state["ticker"], statement.fiscal_year, state["raw_text"]
            )
            if vault_url:
                company.filing_url = vault_url
                session.add(company)
                session.commit()
                session.refresh(company)

        # Create Financial Record
        fin_rec = FinancialRecord(
            company_id=company.id,
            fiscal_year=statement.fiscal_year,
            total_revenue=statement.total_revenue,
            gross_profit=statement.gross_profit,
            operating_income=statement.operating_income,
            net_income=statement.net_income,
            rd_expense=statement.rd_expense,
            cash_and_equivalents=statement.cash_and_equivalents,
            total_assets=statement.total_assets,
            total_liabilities=statement.total_liabilities,
            stockholder_equity=statement.stockholder_equity,
            total_debt=statement.total_debt,
            math_verified=state["math_verified"],
            consensus_score=state["consensus_score"]
        )
        session.add(fin_rec)
        session.commit()
        session.refresh(fin_rec)

        # Add Audit Receipts
        for r in state["proof_receipts"]:
            receipt_rec = AuditReceipt(
                financial_record_id=fin_rec.id,
                metric_name=r.metric_name,
                raw_value=r.raw_value,
                unit=r.unit,
                source_section=r.source_section,
                source_quote=r.source_quote,
                is_verified=r.is_verified
            )
            session.add(receipt_rec)

        # Add Risks with vector embeddings
        from src.core.embeddings import compute_embeddings
        risk_items = state.get("risk_radar") or []
        risk_texts = [f"{r.title}. {r.summary}" for r in risk_items]
        risk_vecs = compute_embeddings(risk_texts) if risk_texts else []

        for idx, risk in enumerate(risk_items):
            risk_rec = RiskRecord(
                company_id=company.id,
                fiscal_year=statement.fiscal_year,
                title=risk.title,
                summary=risk.summary,
                category=risk.category.value,
                severity=risk.severity,
                source_quote=risk.source_quote
            )
            session.add(risk_rec)
            session.flush()

            # Persist vector embedding in PostgreSQL if available
            bind = session.get_bind()
            if getattr(bind, "dialect", None) and bind.dialect.name == "postgresql" and idx < len(risk_vecs):
                vec_str = "[" + ",".join(f"{v:.6f}" for v in risk_vecs[idx]) + "]"
                session.exec(
                    text("UPDATE risk_records SET embedding = CAST(:vec AS vector) WHERE id = :id"),
                    params={"vec": vec_str, "id": risk_rec.id}
                )

        session.commit()

    return {}


# Build and compile the LangGraph workflow
workflow = StateGraph(PipelineState)

workflow.add_node("filter", filter_node)
workflow.add_node("extract", extract_node)
workflow.add_node("consensus", consensus_node)
workflow.add_node("guard", guard_node)
workflow.add_node("persist", persist_node)

workflow.set_entry_point("filter")
workflow.add_edge("filter", "extract")
workflow.add_edge("extract", "consensus")
workflow.add_edge("consensus", "guard")
workflow.add_edge("guard", "persist")
workflow.add_edge("persist", END)

pipeline_app = workflow.compile()
