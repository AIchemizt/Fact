"""Supabase Object Storage Vault for SEC Filings and Financial Artifacts."""

from __future__ import annotations

import logging
import time
from typing import Optional
from supabase import create_client, Client
from src.core.config import settings

logger = logging.getLogger(__name__)


def get_supabase_client() -> Optional[Client]:
    """Initialize and return a Supabase client if credentials are configured."""
    if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
        return None
    try:
        return create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    except Exception as e:
        logger.warning(f"Failed to initialize Supabase client: {e}")
        return None


def upload_filing_to_vault(
    ticker: str,
    fiscal_year: int | str,
    content: str,
    file_extension: str = "txt",
) -> Optional[str]:
    """Upload raw/cleaned 10-K filing text to Supabase Object Storage ('fact-vault').

    Args:
        ticker: Stock ticker symbol (e.g. 'AAPL').
        fiscal_year: Fiscal year (e.g. 2024).
        content: Raw or cleaned filing text content.
        file_extension: File extension (defaults to 'txt').

    Returns:
        Permanent public URL to access the archived document, or None if failed.
    """
    client = get_supabase_client()
    if not client:
        logger.info("Supabase credentials not configured; skipping cloud vault archival.")
        return None

    clean_ticker = ticker.upper().strip()
    filename = f"{clean_ticker.lower()}_{fiscal_year}_10k.{file_extension}"
    bucket = settings.SUPABASE_STORAGE_BUCKET

    try:
        content_bytes = content.encode("utf-8")
        client.storage.from_(bucket).upload(
            filename,
            content_bytes,
            file_options={"content-type": "text/plain; charset=utf-8", "upsert": "true"},
        )
        public_url = client.storage.from_(bucket).get_public_url(filename)
        # Cache-bust so re-uploads (upserts) never serve a stale CDN copy
        public_url = f"{public_url}?v={int(time.time())}"
        logger.info(f"Successfully archived {clean_ticker} 10-K to Supabase Vault: {public_url}")
        return public_url
    except Exception as e:
        logger.error(f"Error uploading {filename} to Supabase Vault ({bucket}): {e}")
        return None
