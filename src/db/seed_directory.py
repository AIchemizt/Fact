"""Seed the SEC Directory table with all ~10,000 publicly traded US stocks with ultra-fast bulk insert."""

from __future__ import annotations

import logging
import datetime
import httpx
from sqlmodel import text
from src.db.session import engine, init_db
from src.db.models import SecDirectory

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def seed_sec_directory() -> int:
    """Download SEC official company_tickers.json and populate sec_directory."""
    init_db()

    url = "https://www.sec.gov/files/company_tickers.json"
    headers = {
        "User-Agent": "FactIntelligenceEngine/1.0 (contact@factintelligence.dev)",
        "Accept-Encoding": "gzip, deflate",
        "Host": "www.sec.gov",
    }

    logger.info("Downloading master ticker registry from SEC EDGAR...")
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        data = resp.json()

    records = []
    seen_tickers = set()
    now = datetime.datetime.now(datetime.timezone.utc)
    for entry in data.values():
        raw_ticker = entry.get("ticker", "").strip().upper()
        raw_name = entry.get("title", "").strip()
        cik_int = entry.get("cik_str")
        if raw_ticker and raw_name and cik_int is not None:
            if raw_ticker in seen_tickers:
                continue
            seen_tickers.add(raw_ticker)
            padded_cik = str(cik_int).zfill(10)
            records.append((
                raw_ticker[:15],
                raw_name[:255],
                padded_cik[:20],
                now,
            ))

    logger.info(f"Loaded {len(records)} unique public companies from SEC EDGAR.")

    bind = engine
    is_postgres = getattr(bind, "dialect", None) and bind.dialect.name == "postgresql"

    # Fast multi-row bulk insert
    with engine.connect() as conn:
        raw_conn = conn.connection
        if is_postgres:
            from psycopg2.extras import execute_values
            cursor = raw_conn.cursor()
            sql = """
                INSERT INTO sec_directory (ticker, name, cik, created_at)
                VALUES %s
                ON CONFLICT (ticker) DO UPDATE 
                SET name = EXCLUDED.name, cik = EXCLUDED.cik;
            """
            logger.info("Bulk-inserting 10,000+ companies via psycopg2 execute_values...")
            execute_values(cursor, sql, records, page_size=2500)
            raw_conn.commit()
            cursor.close()

            # Ensure GIN trigram indexes exist
            logger.info("Ensuring GIN trigram indexes on sec_directory...")
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm;"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_sec_directory_name_trgm ON sec_directory USING gin (name gin_trgm_ops);"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_sec_directory_ticker_trgm ON sec_directory USING gin (ticker gin_trgm_ops);"))
            conn.commit()
        else:
            conn.execute(
                text("INSERT OR REPLACE INTO sec_directory (ticker, name, cik, created_at) VALUES (:t, :n, :c, :d)"),
                [{"t": r[0], "n": r[1], "c": r[2], "d": r[3]} for r in records]
            )
            conn.commit()

    logger.info(f"Successfully seeded {len(records)} companies into sec_directory!")
    return len(records)


if __name__ == "__main__":
    count = seed_sec_directory()
    print(f"Total SEC companies seeded: {count}")
