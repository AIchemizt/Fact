"""Database fuzzy search implementation with pg_trgm and SQLite fallback."""

from __future__ import annotations

import difflib
import logging
from typing import List, Dict, Any
from sqlmodel import Session, select, text
from src.db.models import Company

logger = logging.getLogger(__name__)


def search_companies_fuzzy(
    query: str,
    session: Session,
    threshold: float = 0.2,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """Search companies by ticker or name with typo-tolerance.

    Uses PostgreSQL native pg_trgm similarity when available,
    with a graceful Python difflib fallback for SQLite environments.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    bind = session.get_bind()
    is_postgres = getattr(bind, "dialect", None) and bind.dialect.name == "postgresql"

    if is_postgres:
        sql = text("""
            WITH combined AS (
                SELECT ticker, name,
                       GREATEST(similarity(name, :q), similarity(ticker, :q)) AS similarity_score,
                       1 AS priority
                FROM companies
                WHERE similarity(name, :q) >= :thresh OR similarity(ticker, :q) >= :thresh
                   OR ticker ILIKE :prefix OR name ILIKE :contains
                UNION ALL
                SELECT ticker, name,
                       GREATEST(similarity(name, :q), similarity(ticker, :q)) AS similarity_score,
                       2 AS priority
                FROM sec_directory
                WHERE similarity(name, :q) >= :thresh OR similarity(ticker, :q) >= :thresh
                   OR ticker ILIKE :prefix OR name ILIKE :contains
            )
            SELECT DISTINCT ON (ticker) ticker, name, similarity_score, priority
            FROM combined
            ORDER BY ticker, priority ASC, similarity_score DESC
        """)
        rows = session.exec(
            sql,
            params={
                "q": clean_query,
                "thresh": threshold,
                "prefix": f"{clean_query.upper()}%",
                "contains": f"%{clean_query}%",
            }
        ).all()

        # Sort combined distinct results by priority (analyzed first) then similarity
        sorted_rows = sorted(rows, key=lambda r: (r[3], -float(r[2])))[:limit]
        return [
            {
                "ticker": row[0],
                "name": row[1],
                "similarity_score": round(float(row[2]), 4),
            }
            for row in sorted_rows
        ]

    # SQLite fallback for offline / mock testing
    companies = session.exec(select(Company)).all()
    matches = []
    q_lower = clean_query.lower()
    for c in companies:
        name_sim = difflib.SequenceMatcher(None, q_lower, c.name.lower()).ratio()
        ticker_sim = difflib.SequenceMatcher(None, q_lower, c.ticker.lower()).ratio()
        max_sim = max(name_sim, ticker_sim)

        # Prefix or exact substring bonus
        if c.ticker.lower().startswith(q_lower) or q_lower in c.name.lower():
            max_sim = max(max_sim, 0.6)

        if max_sim >= threshold:
            matches.append({
                "ticker": c.ticker,
                "name": c.name,
                "similarity_score": round(max_sim, 4),
            })

    matches.sort(key=lambda m: m["similarity_score"], reverse=True)
    return matches[:limit]


def search_risks_semantic(
    query: str,
    session: Session,
    threshold: float = 0.58,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Semantic AI risk search using hybrid entity matching and pgvector cosine similarity (<=>).
    
    Filters out noise/gibberish by enforcing a strict relevance threshold (0.58).
    If query matches a company ticker or name, returns that company's verified risks.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    bind = session.get_bind()
    is_postgres = getattr(bind, "dialect", None) and bind.dialect.name == "postgresql"

    # Step 1: Hybrid check - did the user search for a specific company?
    if is_postgres:
        comp = session.exec(
            text("""
                SELECT id, ticker, name FROM companies 
                WHERE ticker ILIKE :q OR name ILIKE :like OR similarity(name, :q) > 0.35 
                LIMIT 1
            """),
            params={"q": clean_query.upper(), "like": f"%{clean_query}%"}
        ).first()
        if comp:
            rows = session.exec(
                text("""
                    SELECT c.ticker, c.name, r.id, r.title, r.summary, r.category, r.severity,
                           1.0 AS similarity_score
                    FROM risk_records r
                    JOIN companies c ON c.id = r.company_id
                    WHERE r.company_id = :cid
                    ORDER BY r.id ASC
                    LIMIT :lim
                """),
                params={"cid": comp[0], "lim": limit}
            ).all()
            return [
                {
                    "ticker": row[0],
                    "company_name": row[1],
                    "risk_id": row[2],
                    "title": row[3],
                    "summary": row[4],
                    "category": row[5],
                    "severity": row[6],
                    "similarity_score": 1.0,
                }
                for row in rows
            ]

    # Step 2: Semantic vector search with strict relevance cutoff
    from src.core.embeddings import compute_embedding
    query_vec = compute_embedding(clean_query)

    if is_postgres:
        vec_str = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"
        sql = text("""
            SELECT c.ticker, c.name, r.id, r.title, r.summary, r.category, r.severity,
                   ROUND(CAST(1 - (r.embedding <=> CAST(:q_vec AS vector)) AS numeric), 4) AS similarity_score
            FROM risk_records r
            JOIN companies c ON c.id = r.company_id
            WHERE r.embedding IS NOT NULL
              AND (1 - (r.embedding <=> CAST(:q_vec AS vector))) >= :threshold
            ORDER BY r.embedding <=> CAST(:q_vec AS vector) ASC
            LIMIT :lim
        """)
        rows = session.exec(sql, params={"q_vec": vec_str, "threshold": threshold, "lim": limit}).all()
        return [
            {
                "ticker": row[0],
                "company_name": row[1],
                "risk_id": row[2],
                "title": row[3],
                "summary": row[4],
                "category": row[5],
                "severity": row[6],
                "similarity_score": float(row[7]),
            }
            for row in rows
        ]

    # SQLite fallback
    from src.db.models import RiskRecord
    risks = session.exec(select(RiskRecord)).all()
    if not risks:
        return []

    from src.core.embeddings import compute_embeddings
    import math

    risk_texts = [f"{r.title}. {r.summary}" for r in risks]
    doc_vecs = compute_embeddings(risk_texts)

    def cosine_similarity(v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    results = []
    q_lower = clean_query.lower()
    for r, v in zip(risks, doc_vecs):
        c = session.exec(select(Company).where(Company.id == r.company_id)).first()
        is_comp_match = c and (c.ticker.lower() == q_lower or q_lower in c.name.lower())
        sim = 1.0 if is_comp_match else cosine_similarity(query_vec, v)

        if is_comp_match or sim >= threshold:
            results.append({
                "ticker": c.ticker if c else "UNKNOWN",
                "company_name": c.name if c else "Unknown Corporation",
                "risk_id": r.id or 0,
                "title": r.title,
                "summary": r.summary,
                "category": r.category,
                "severity": r.severity,
                "similarity_score": round(sim, 4),
            })

    results.sort(key=lambda x: x["similarity_score"], reverse=True)
    return results[:limit]


def search_risks_by_raw_vector(
    vector: List[float],
    session: Session,
    threshold: float = 0.58,
    limit: int = 10,
) -> List[Dict[str, Any]]:
    """Execute vector cosine distance search directly from pre-computed client vector (0 server AI compute)."""
    bind = session.get_bind()
    is_postgres = getattr(bind, "dialect", None) and bind.dialect.name == "postgresql"

    if is_postgres:
        vec_str = "[" + ",".join(f"{v:.6f}" for v in vector) + "]"
        sql = text("""
            SELECT c.ticker, c.name, r.id, r.title, r.summary, r.category, r.severity,
                   ROUND(CAST(1 - (r.embedding <=> CAST(:q_vec AS vector)) AS numeric), 4) AS similarity_score
            FROM risk_records r
            JOIN companies c ON c.id = r.company_id
            WHERE r.embedding IS NOT NULL
              AND (1 - (r.embedding <=> CAST(:q_vec AS vector))) >= :threshold
            ORDER BY r.embedding <=> CAST(:q_vec AS vector) ASC
            LIMIT :lim
        """)
        rows = session.exec(sql, params={"q_vec": vec_str, "threshold": threshold, "lim": limit}).all()
        return [
            {
                "ticker": row[0],
                "company_name": row[1],
                "risk_id": row[2],
                "title": row[3],
                "summary": row[4],
                "category": row[5],
                "severity": row[6],
                "similarity_score": float(row[7]),
            }
            for row in rows
        ]

    from src.db.models import RiskRecord
    risks = session.exec(select(RiskRecord)).all()
    if not risks:
        return []

    from src.core.embeddings import compute_embeddings
    import math

    risk_texts = [f"{r.title}. {r.summary}" for r in risks]
    doc_vecs = compute_embeddings(risk_texts)

    def cosine_similarity(v1: List[float], v2: List[float]) -> float:
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    results = []
    for r, v in zip(risks, doc_vecs):
        sim = cosine_similarity(vector, v)
        if sim >= threshold:
            c = session.exec(select(Company).where(Company.id == r.company_id)).first()
            results.append({
                "ticker": c.ticker if c else "UNKNOWN",
                "company_name": c.name if c else "Unknown Corporation",
                "risk_id": r.id or 0,
                "title": r.title,
                "summary": r.summary,
                "category": r.category,
                "severity": r.severity,
                "similarity_score": round(sim, 4),
            })

    results.sort(key=lambda x: x["similarity_score"], reverse=True)
    return results[:limit]
