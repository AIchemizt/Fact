import json
import logging
import time
from pathlib import Path
import httpx
from src.ingestion.edgar import EdgarClient
from src.pipeline.filter import isolate_10k_sections

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("stage_batch_4")

TICKERS = [
    # Squad 1: Semis & Analog Chips
    "LRCX", "KLAC", "AMAT", "TER", "ENTG", "MCHP", "ON", "MPWR", "SWKS", "QRVO",
    # Squad 2: Fintech, Ratings & Private Equity
    "CME", "ICE", "MCO", "SPGI", "MSCI", "BLK", "APO", "ARES", "PANW", "CRWD",
    # Squad 3: Cloud SaaS & Gaming
    "FTNT", "NET", "SNOW", "DDOG", "ZS", "MDB", "TEAM", "EA", "TTWO", "ROKU",
    # Squad 4: Medical Devices & Tech
    "DXCM", "RMD", "PODD", "ALGN", "HOLX", "IDXX", "MTD", "WAT", "STE", "SPOT",
    # Squad 5: Industrial Supply & Logistics
    "FAST", "GWW", "XYL", "WSO", "URI", "BALL", "PKG", "IP", "CHRW", "EXPD"
]

OUT_DIR = Path("data/staged_50")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def main():
    ed = EdgarClient()
    manifest = []
    success_count = 0
    fail_count = 0
    start_time = time.time()

    with httpx.Client(timeout=35.0) as client:
        for idx, ticker in enumerate(TICKERS, 1):
            logger.info(f"[{idx}/50] Processing {ticker} ...")
            try:
                # 1. Resolve CIK & 10-K metadata
                cik = ed.resolve_cik(ticker, client=client)
                meta = ed.get_latest_10k_metadata(cik, client=client)
                doc_url = meta["document_url"]
                comp_name = meta["company_name"]
                filing_date = meta["filing_date"]

                # 2. Download filing HTML & convert via HTML10KParser (including incorporated Exhibit 13 if needed)
                clean_text = ed.download_filing_and_exhibits(meta, client=client)
                raw_chars = len(clean_text)

                # 3. Filter sections
                sections = isolate_10k_sections(clean_text)
                item_1a = sections.get("item_1a_risks", "")
                item_8 = sections.get("item_8_financials", "")
                condensed = sections.get("condensed_context", "")

                staged_chars = len(condensed)
                red_pct = round((1.0 - (staged_chars / max(raw_chars, 1))) * 100, 2)

                # 4. Fetch official SEC XBRL company facts
                xbrl = ed.fetch_company_facts(ticker, client=client)
                xbrl_fin = xbrl.get("financials", {})
                math_ok = xbrl.get("math_verified", False)

                # 5. Write unique files
                filtered_file = OUT_DIR / f"{ticker}_filtered.txt"
                staged_file = OUT_DIR / f"{ticker}_staged.json"

                filtered_file.write_text(condensed, encoding="utf-8")

                staged_data = {
                    "ticker": ticker,
                    "company_name": comp_name,
                    "filing_date": filing_date,
                    "document_url": doc_url,
                    "raw_total_chars": raw_chars,
                    "staged_chars": staged_chars,
                    "reduction_percent": red_pct,
                    "item_1a_length": len(item_1a),
                    "item_8_length": len(item_8),
                    "xbrl_financials": xbrl_fin,
                    "math_verified": math_ok,
                    "accounting_delta": xbrl.get("accounting_delta", 0.0),
                    "item_1a_risks": item_1a,
                    "item_8_financials": item_8
                }
                staged_file.write_text(json.dumps(staged_data, indent=2), encoding="utf-8")

                manifest_entry = {
                    "ticker": ticker,
                    "company_name": comp_name,
                    "readable_path": str(filtered_file),
                    "json_path": str(staged_file),
                    "item_8_chars": len(item_8),
                    "item_1a_chars": len(item_1a),
                    "reduction_percent": red_pct,
                    "math_verified": math_ok,
                    "assets": xbrl_fin.get("total_assets")
                }
                manifest.append(manifest_entry)
                success_count += 1
                logger.info(f" -> {ticker} OK: {len(item_1a)} chars Item 1A, {len(item_8)} chars Item 8, Math: {math_ok}")

            except Exception as e:
                fail_count += 1
                logger.error(f" -> {ticker} FAILED: {str(e)}")
                manifest.append({
                    "ticker": ticker,
                    "error": str(e)
                })

            # Polite pacing for SEC EDGAR rate limit (max 10 req/sec)
            time.sleep(0.15)

    manifest_path = OUT_DIR / "MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    elapsed = round(time.time() - start_time, 1)
    logger.info(f"Done! {success_count}/50 succeeded, {fail_count} failed in {elapsed}s.")

if __name__ == "__main__":
    main()
