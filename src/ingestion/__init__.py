"""Data ingestion layer for SEC EDGAR reports and financial filings."""

from src.ingestion.edgar import EdgarClient

__all__ = ["EdgarClient"]
