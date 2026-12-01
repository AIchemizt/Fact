"""Automated SEC EDGAR 10-K Downloader and Ingestion Module.

Fetches audited annual Form 10-K reports directly from the U.S. Securities
and Exchange Commission (SEC) EDGAR system using SEC-compliant headers,
extracts clean text, and stores them for consensus pipeline extraction.
"""

from __future__ import annotations

import datetime
import html
import logging
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


class HTML10KParser(HTMLParser):
    """High-performance, streaming SEC Form 10-K HTML parser.
    
    Converts SEC HTML/iXBRL filings into clean, pipe-delimited text while
    suppressing hidden taxonomy data and preserving 100% of document content.
    """
    def __init__(self):
        super().__init__()
        self.output = []
        self.table_depth = 0
        self.current_row = []
        self.current_cell = []
        self.in_cell = False
        self.skip_stack = 0
        self.skip_tags = {'script', 'style', 'head', 'ix:header'}

    def handle_starttag(self, tag, attrs):
        attr_dict = dict(attrs)
        style = attr_dict.get('style', '').lower()
        is_hidden = ('display:none' in style or 'display: none' in style)
        
        if tag in self.skip_tags or is_hidden or self.skip_stack > 0:
            self.skip_stack += 1
            return

        if tag == 'table':
            self.table_depth += 1
            self.output.append('\n')
        elif tag == 'tr':
            self.current_row = []
        elif tag in ('td', 'th'):
            self.in_cell = True
            self.current_cell = []
        elif tag in ('p', 'div', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            if self.table_depth == 0:
                self.output.append('\n')

    def handle_endtag(self, tag):
        if self.skip_stack > 0:
            self.skip_stack -= 1
            return

        if tag == 'table':
            self.table_depth = max(0, self.table_depth - 1)
            self.output.append('\n')
        elif tag == 'tr':
            if self.current_row:
                row_str = ' | '.join(self.current_row).strip()
                if row_str:
                    self.output.append(f'| {row_str} |\n')
            self.current_row = []
        elif tag in ('td', 'th'):
            self.in_cell = False
            cell_text = ' '.join(''.join(self.current_cell).split())
            self.current_row.append(cell_text)
            self.current_cell = []
        elif tag in ('p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            if self.table_depth == 0:
                self.output.append('\n')

    def handle_data(self, data):
        if self.skip_stack > 0:
            return
        if self.in_cell:
            self.current_cell.append(data)
        else:
            self.output.append(data)

    def get_clean_text(self) -> str:
        raw = html.unescape(''.join(self.output))
        lines = [re.sub(r'[ \t]+', ' ', line).strip() for line in raw.splitlines()]
        filtered = []
        empty_count = 0
        for l in lines:
            if not l:
                empty_count += 1
                if empty_count <= 2:
                    filtered.append('')
            else:
                empty_count = 0
                filtered.append(l)
        return '\n'.join(filtered)

# Fallback cache for immediate zero-latency resolution
KNOWN_CIKS: Dict[str, str] = {
    "AAPL": "0000320193",
    "NVDA": "0001045810",
    "MSFT": "0000789019",
    "GOOGL": "0001652044",
    "GOOG": "0001652044",
    "AMZN": "0001018724",
    "TSLA": "0001318605",
    "META": "0001326801",
    "XOM": "0000034088",
}


class EdgarClient:
    """Client for querying SEC EDGAR and downloading Form 10-K filings."""

    def __init__(self, user_agent: str = "FactIntelligenceEngine/1.0 (contact@factintelligence.dev)"):
        self.headers = {
            "User-Agent": user_agent,
            "Accept-Encoding": "gzip, deflate",
            "Host": "www.sec.gov",
        }
        self.data_headers = {
            "User-Agent": user_agent,
            "Accept-Encoding": "gzip, deflate",
            "Host": "data.sec.gov",
        }

    def resolve_cik(self, ticker: str, client: Optional[httpx.Client] = None) -> str:
        """Resolve stock ticker symbol to 10-digit zero-padded SEC CIK string."""
        upper_ticker = ticker.upper().strip()
        if upper_ticker in KNOWN_CIKS:
            return KNOWN_CIKS[upper_ticker]

        url = "https://www.sec.gov/files/company_tickers.json"
        should_close = False
        if client is None:
            client = httpx.Client(timeout=10.0)
            should_close = True

        try:
            resp = client.get(url, headers=self.headers)
            resp.raise_for_status()
            data = resp.json()
            for entry in data.values():
                if entry.get("ticker", "").upper() == upper_ticker:
                    cik_int = entry.get("cik_str")
                    padded = str(cik_int).zfill(10)
                    KNOWN_CIKS[upper_ticker] = padded
                    return padded
            raise ValueError(f"Ticker '{upper_ticker}' not found in SEC EDGAR database.")
        finally:
            if should_close:
                client.close()

    def get_latest_10k_metadata(self, cik: str, client: Optional[httpx.Client] = None) -> Dict[str, Any]:
        """Fetch submissions metadata and locate the most recent Form 10-K."""
        padded_cik = cik.zfill(10)
        url = f"https://data.sec.gov/submissions/CIK{padded_cik}.json"
        
        should_close = False
        if client is None:
            client = httpx.Client(timeout=15.0)
            should_close = True

        try:
            resp = client.get(url, headers=self.data_headers)
            resp.raise_for_status()
            data = resp.json()

            company_name = data.get("name", "Unknown Corporation")
            recent = data.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            accessions = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])
            filing_dates = recent.get("filingDate", [])
            report_dates = recent.get("reportDate", [])

            for idx, form_type in enumerate(forms):
                if form_type == "10-K":
                    accession = accessions[idx]
                    acc_no_hyphens = accession.replace("-", "")
                    primary_doc = primary_docs[idx]
                    cik_num = str(int(padded_cik))
                    doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_no_hyphens}/{primary_doc}"

                    return {
                        "cik": padded_cik,
                        "company_name": company_name,
                        "form": form_type,
                        "accession_number": accession,
                        "filing_date": filing_dates[idx],
                        "report_date": report_dates[idx] if idx < len(report_dates) else filing_dates[idx],
                        "primary_document": primary_doc,
                        "document_url": doc_url,
                    }

            raise ValueError(f"No Form 10-K filings found for CIK {padded_cik}.")
        finally:
            if should_close:
                client.close()

    def download_filing_text(self, document_url: str, client: Optional[httpx.Client] = None) -> str:
        """Download filing document HTML and convert to clean text via streaming table-aware HTML10KParser."""
        should_close = False
        if client is None:
            client = httpx.Client(timeout=30.0)
            should_close = True

        try:
            logger.info(f"Downloading filing from {document_url} ...")
            resp = client.get(document_url, headers=self.headers)
            resp.raise_for_status()

            raw_html = resp.text
            parser = HTML10KParser()
            parser.feed(raw_html)
            clean_text = parser.get_clean_text()
            if not clean_text or len(clean_text) < 1000:
                logger.warning("Parser extraction minimal; preserving raw text.")
                return raw_html

            return clean_text
        finally:
            if should_close:
                client.close()

    def download_filing_and_exhibits(self, metadata: Dict[str, Any], client: Optional[httpx.Client] = None) -> str:
        """Download filing document and automatically resolve incorporated exhibits (e.g. Exhibit 13)."""
        should_close = False
        if client is None:
            client = httpx.Client(timeout=30.0)
            should_close = True

        try:
            text = self.download_filing_text(metadata["document_url"], client=client)

            # Check if financial statements or notes are incorporated by reference from Exhibit 13
            lower_text = text.lower()
            if "exhibit 13" in lower_text or "ex-13" in lower_text or ("incorporated by reference" in lower_text and "annual report" in lower_text):
                try:
                    padded_cik = str(metadata.get("cik", "")).zfill(10)
                    cik_num = str(int(padded_cik))
                    acc_no_hyphens = metadata["accession_number"].replace("-", "")
                    idx_url = f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_no_hyphens}/index.json"
                    resp = client.get(idx_url, headers=self.headers)
                    if resp.status_code == 200:
                        items = resp.json().get("directory", {}).get("item", [])
                        for item in items:
                            fname = item.get("name", "").lower()
                            if ("ex13" in fname or "ex-13" in fname or "exhibit13" in fname) and fname.endswith(('.htm', '.html')):
                                ex_url = f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_no_hyphens}/{item['name']}"
                                logger.info(f"Resolving incorporated Exhibit 13: {ex_url}")
                                ex_text = self.download_filing_text(ex_url, client=client)
                                if ex_text:
                                    text = f"{text}\n\n=== SEC EXHIBIT 13: ANNUAL REPORT FINANCIAL STATEMENTS ===\n{ex_text}"
                                break
                except Exception as e:
                    logger.warning(f"Error checking Exhibit 13 for {metadata.get('company_name')}: {e}")

            return text
        finally:
            if should_close:
                client.close()

    def fetch_and_save_10k(self, ticker: str, output_dir: Optional[Path] = None) -> Path:
        """End-to-end pipeline: resolve ticker, download latest 10-K, and save locally."""
        with httpx.Client(timeout=30.0) as client:
            cik = self.resolve_cik(ticker, client=client)
            metadata = self.get_latest_10k_metadata(cik, client=client)
            text = self.download_filing_and_exhibits(metadata, client=client)

            if output_dir is None:
                output_dir = Path(__file__).resolve().parent.parent.parent / "data" / "sample_10k"
            output_dir.mkdir(parents=True, exist_ok=True)

            filing_year = metadata["filing_date"][:4]
            clean_ticker = ticker.upper().strip()
            out_file = output_dir / f"{clean_ticker.lower()}_{filing_year}_10k.txt"

            header = (
                f"=== SEC FORM 10-K FILING: {metadata['company_name']} ({clean_ticker}) ===\n"
                f"CIK: {cik} | Accession: {metadata['accession_number']} | Filing Date: {metadata['filing_date']}\n"
                f"Source: {metadata['document_url']}\n"
                f"========================================================================\n\n"
            )

            # Normalize curly quotes, dashes, bullets, and NBSP to clean ASCII so browsers
            # without UTF-8 headers (e.g. Supabase text/plain) never show mojibake ('â€™')
            replacements = {
                "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
                "\u2013": "-", "\u2014": "-", "\u2022": "*", "\u00a0": " ",
            }
            for bad, good in replacements.items():
                text = text.replace(bad, good)

            out_file.write_text(header + text, encoding="utf-8")
            logger.info(f"Saved {clean_ticker} 10-K ({len(text)} characters) to {out_file}")

            return out_file

    def fetch_company_facts(self, ticker: str, client: Optional[httpx.Client] = None) -> Dict[str, Any]:
        """Fetch official structured SEC XBRL Company Facts JSON ($0 token cost, exact GAAP figures)."""
        should_close = False
        if client is None:
            client = httpx.Client(timeout=15.0)
            should_close = True

        try:
            cik = self.resolve_cik(ticker, client=client)
            url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
            resp = client.get(url, headers=self.data_headers)
            resp.raise_for_status()
            data = resp.json()

            facts = data.get("facts", {}).get("us-gaap", {})

            def get_latest_10k_value(
                concept_keys: list[str],
                is_annual_flow: bool = False
            ) -> tuple[Optional[float], Optional[int]]:
                candidates = []
                for priority_idx, k in enumerate(concept_keys):
                    if k not in facts:
                        continue
                    units = facts[k].get("units", {}).get("USD", [])
                    for u in units:
                        if u.get("form") != "10-K":
                            continue

                        # Annual duration filter for flow metrics (reject quarterly Q4 footnote data)
                        if is_annual_flow:
                            fp = u.get("fp", "")
                            if fp and fp != "FY":
                                continue
                            start = u.get("start", "")
                            end = u.get("end", "")
                            if start and end:
                                try:
                                    d_start = datetime.date.fromisoformat(start)
                                    d_end = datetime.date.fromisoformat(end)
                                    duration_days = (d_end - d_start).days
                                    if duration_days < 300:
                                        continue
                                except Exception:
                                    pass

                        fy = int(u.get("fy", 0) or 0)
                        end_str = str(u.get("end", ""))
                        val = u.get("val")
                        if val is not None:
                            candidates.append((fy, end_str, -priority_idx, float(val)))

                if not candidates:
                    return None, None

                best = max(candidates, key=lambda c: (c[0], c[1], c[2]))
                return best[3], best[0]

            revenue, fy = get_latest_10k_value([
                "RevenueFromContractWithCustomerExcludingAssessedTax",
                "RevenueFromContractWithCustomerIncludingAssessedTax",
                "Revenues",
                "SalesRevenueNet",
                "InterestAndDividendIncomeOperating",
                "InterestIncomeExpenseNet",
                "RevenuesNetOfInterestExpense",
                "InvestmentIncomeNet",
                "NoninterestIncome"
            ], is_annual_flow=True)
            assets, _ = get_latest_10k_value(["Assets"], is_annual_flow=False)
            liabilities, _ = get_latest_10k_value([
                "Liabilities",
            ], is_annual_flow=False)
            equity, _ = get_latest_10k_value([
                "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
                "StockholdersEquity",
                "CommonStockholdersEquity"
            ], is_annual_flow=False)
            net_income, _ = get_latest_10k_value([
                "NetIncomeLoss",
                "ProfitLoss"
            ], is_annual_flow=True)
            cash, _ = get_latest_10k_value([
                "CashAndCashEquivalentsAtCarryingValue",
                "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
            ], is_annual_flow=False)
            operating_income, _ = get_latest_10k_value(["OperatingIncomeLoss"], is_annual_flow=True)
            gross_profit, _ = get_latest_10k_value(["GrossProfit"], is_annual_flow=True)
            rd_expense, _ = get_latest_10k_value([
                "ResearchAndDevelopmentExpense",
                "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"
            ], is_annual_flow=True)
            total_debt, _ = get_latest_10k_value([
                "LongTermDebtNoncurrent",
                "DebtAndCapitalLeaseObligations",
                "DebtInstrumentCarryingAmount",
                "LongTermDebtAndCapitalLeaseObligations"
            ], is_annual_flow=False)

            # Extra equity components for complete economic invariant validation
            minority_interest, _ = get_latest_10k_value(["MinorityInterest"], is_annual_flow=False)
            mezzanine_equity, _ = get_latest_10k_value([
                "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterest",
                "RedeemableNoncontrollingInterestEquityCarryingAmount",
                "TemporaryEquityCarryingAmount"
            ], is_annual_flow=False)
            liab_and_equity, _ = get_latest_10k_value(["LiabilitiesAndStockholdersEquity"], is_annual_flow=False)

            # If liabilities tag is not reported standalone, derive accurately: Liabilities = Assets - Equity
            if liabilities is None and assets is not None and equity is not None:
                liabilities = assets - equity

            math_balanced = False
            delta = 0.0
            if assets is not None and liabilities is not None and equity is not None:
                delta = abs(assets - (liabilities + equity))
                if delta <= 1000.0:
                    math_balanced = True
                else:
                    # Account for noncontrolling minority interest and mezzanine temporary equity
                    min_int = minority_interest or 0.0
                    mezz = mezzanine_equity or 0.0
                    delta_with_nci = abs(assets - (liabilities + equity + min_int + mezz))
                    if delta_with_nci <= 1000.0:
                        delta = delta_with_nci
                        math_balanced = True
                    elif liab_and_equity is not None and abs(assets - liab_and_equity) <= 1000.0:
                        delta = abs(assets - liab_and_equity)
                        math_balanced = True

            return {
                "ticker": ticker.upper().strip(),
                "cik": cik,
                "company_name": data.get("entityName", ""),
                "fiscal_year": fy,
                "source": "SEC_EDGAR_XBRL_FACTS",
                "financials": {
                    "total_revenue": revenue,
                    "gross_profit": gross_profit,
                    "operating_income": operating_income,
                    "net_income": net_income,
                    "rd_expense": rd_expense,
                    "total_assets": assets,
                    "total_liabilities": liabilities,
                    "shareholders_equity": equity,
                    "cash_and_equivalents": cash,
                    "total_debt": total_debt
                },
                "math_verified": math_balanced,
                "accounting_delta": delta
            }
        finally:
            if should_close:
                client.close()


def main():
    ticker = sys.argv[1] if len(sys.argv) > 1 else "NVDA"
    print(f"[*] Querying SEC EDGAR for latest 10-K of ticker: {ticker.upper()} ...")
    client = EdgarClient()
    saved_path = client.fetch_and_save_10k(ticker)
    print(f"[+] Successfully downloaded and cleaned filing to: {saved_path}")


if __name__ == "__main__":
    main()
