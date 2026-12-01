"""Supabase Cloud Object Storage for SEC 10-K Filings and Financial Artifacts."""

from src.storage.vault import get_supabase_client, upload_filing_to_vault

__all__ = ["get_supabase_client", "upload_filing_to_vault"]
