"""Main CLI entrypoint for fact: Autonomous Financial Intelligence Engine.

Run:
    uv run main.py
"""

import sys
import time
from pathlib import Path
from src.db.session import init_db
from src.pipeline.graph import pipeline_app

# ANSI Terminal Colors
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
RESET = "\033[0m"


def run_demo(ticker: str = "AAPL", company_name: str = ""):
    clean_ticker = ticker.upper().strip()
    if not company_name:
        company_name = "Apple Inc." if clean_ticker == "AAPL" else f"{clean_ticker} CORP"

    print(f"\n{BOLD}{MAGENTA}======================================================================{RESET}")
    print(f"{BOLD}{MAGENTA} 🔍 FACT: DETERMINISTIC FINANCIAL INTELLIGENCE ENGINE{RESET}")
    print(f"{BOLD}{CYAN} Model: DeepSeek Flash (Zero-Hallucination Consensus Architecture){RESET}")
    print(f"{BOLD}{MAGENTA}======================================================================\n{RESET}")

    # 1. Initialize Database
    print(f"{CYAN}▶ [1/5] Initializing Relational State (SQLite / SQLModel)...{RESET}")
    init_db()
    print(f"  {GREEN}✔ Database online: data/fact.db{RESET}")

    # 2. Ingest Source
    print(f"\n{CYAN}▶ [2/5] Ingesting SEC Form 10-K Disclosures for {clean_ticker} ({company_name})...{RESET}")
    sample_dir = Path("data/sample_10k")
    sample_dir.mkdir(parents=True, exist_ok=True)

    matching = list(sample_dir.glob(f"{clean_ticker.lower()}*_10k.txt"))
    if matching:
        target_file = matching[0]
        print(f"  {GREEN}✔ Found local filing: {target_file.name}{RESET}")
    elif clean_ticker == "AAPL" and (sample_dir / "apple_2024_10k_sample.txt").exists():
        target_file = sample_dir / "apple_2024_10k_sample.txt"
        print(f"  {GREEN}✔ Using audited Apple sample: {target_file.name}{RESET}")
    else:
        print(f"  {YELLOW}Fetching latest Form 10-K for {clean_ticker} directly from SEC EDGAR...{RESET}")
        from src.ingestion.edgar import EdgarClient
        client = EdgarClient()
        target_file = client.fetch_and_save_10k(clean_ticker, output_dir=sample_dir)
        print(f"  {GREEN}✔ Downloaded official SEC filing to: {target_file.name}{RESET}")

    raw_text = target_file.read_text(encoding="utf-8")
    print(f"  {GREEN}✔ Ingested {len(raw_text):,} bytes of official SEC text{RESET}")

    # 3. Execute LangGraph Pipeline
    print(f"\n{CYAN}▶ [3/5] Executing LangGraph Consensus State Graph...{RESET}")
    print(f"  {BOLD}├─ Node: Context Filter{RESET} (isolating Item 8 financials & Item 1A risks)")
    print(f"  {BOLD}├─ Node: DeepSeek Extraction{RESET} (parsing structured Pydantic metrics)")
    print(f"  {BOLD}├─ Node: 2× Parallel Consensus Validators{RESET} (verifying citations against source)")
    print(f"  {BOLD}├─ Node: Invariant Guards{RESET} (enforcing fundamental accounting equation)")
    print(f"  {BOLD}└─ Node: Database Persist{RESET} (committing records to SQL)")

    start_time = time.time()
    state = pipeline_app.invoke({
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
    })
    elapsed = (time.time() - start_time) * 1000

    # 4. Display Results
    stmt = state["financials"]
    print(f"\n{BOLD}{GREEN}======================================================================{RESET}")
    print(f"{BOLD}{GREEN} ✨ EXTRACTION & VERIFICATION COMPLETE ({elapsed:.1f}ms){RESET}")
    print(f"{BOLD}{GREEN}======================================================================{RESET}")

    print(f"\n{BOLD}📊 FINANCIAL VITALS (FY{stmt.fiscal_year}):{RESET}")
    print(f"  • Total Revenue:          {GREEN}${stmt.total_revenue:,.2f}M{RESET}")
    print(f"  • Gross Profit:           ${stmt.gross_profit:,.2f}M")
    print(f"  • Operating Income:       ${stmt.operating_income:,.2f}M")
    print(f"  • Net Income:             {GREEN}${stmt.net_income:,.2f}M{RESET}")
    print(f"  • R&D Expense:            ${stmt.rd_expense:,.2f}M")
    print(f"  • Cash & Equivalents:     ${stmt.cash_and_equivalents:,.2f}M")
    print(f"  • Total Assets:           ${stmt.total_assets:,.2f}M")
    print(f"  • Total Liabilities:      ${stmt.total_liabilities:,.2f}M")
    print(f"  • Shareholder Equity:     ${stmt.stockholder_equity:,.2f}M")

    print(f"\n{BOLD}🛡️ DETERMINISTIC CODE GUARDS:{RESET}")
    if state["math_verified"]:
        print(f"  {GREEN}✔ Accounting Equation PASSED:{RESET} Assets (${stmt.total_assets:,.1f}M) == Liabilities (${stmt.total_liabilities:,.1f}M) + Equity (${stmt.stockholder_equity:,.1f}M)")
    else:
        print(f"  {YELLOW}⚠ Accounting Equation VIOLATED{RESET}")

    print(f"\n{BOLD}📜 ZERO-TRUST PROOF RECEIPTS ({len(state['proof_receipts'])} verified):{RESET}")
    for receipt in state["proof_receipts"]:
        status = f"{GREEN}VERIFIED{RESET}" if receipt.is_verified else f"{YELLOW}UNVERIFIED{RESET}"
        print(f"  • [{status}] {receipt.metric_name}: {receipt.source_quote} ({receipt.source_section})")

    print(f"\n{BOLD}🚨 RISK RADAR (Section 1A):{RESET}")
    for risk in state["risk_radar"]:
        print(f"  • [{YELLOW}{risk.category.value}{RESET}] {BOLD}{risk.title}{RESET}")
        print(f"    \"{risk.summary}\"")

    print(f"\n{BOLD}{CYAN}💾 Committed to SQLite: data/fact.db{RESET}")
    print(f"{BOLD}{CYAN}🚀 Ready for API serving via FastAPI (Step 4){RESET}\n")


if __name__ == "__main__":
    ticker_arg = sys.argv[1] if len(sys.argv) > 1 else "NVDA"
    name_arg = sys.argv[2] if len(sys.argv) > 2 else ""
    run_demo(ticker=ticker_arg, company_name=name_arg)
