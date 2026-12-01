"""Model Context Protocol (MCP) Server for fact: Financial Intelligence Engine.

Enables Claude Desktop, Cursor, and any MCP-compliant AI client to query
verified 10-K financial metrics, risk factors, and proof receipts directly.
"""

from mcp.server.mcpserver import MCPServer
from sqlmodel import Session, select
from src.db.session import engine, init_db
from src.db.models import Company, FinancialRecord, AuditReceipt, RiskRecord
from src.pipeline.guards import verify_citation_verbatim

# Initialize MCP Server instance
mcp = MCPServer("fact-financial-intelligence")


@mcp.tool()
def get_company_financials(ticker: str) -> str:
    """Fetch the latest verified financial statement vitals for a stock ticker.
    
    Args:
        ticker: The stock ticker symbol (e.g. AAPL, NVDA, MSFT).
    """
    init_db()
    with Session(engine) as session:
        company = session.exec(select(Company).where(Company.ticker == ticker.upper())).first()
        if not company:
            return f"Error: No company found for ticker '{ticker.upper()}'."

        fin = session.exec(
            select(FinancialRecord)
            .where(FinancialRecord.company_id == company.id)
            .order_by(FinancialRecord.fiscal_year.desc())
        ).first()

        if not fin:
            return f"Error: No financial records indexed for '{ticker.upper()}'."

        status = "PASSED (Zero Hallucination)" if fin.math_verified else "WARNING: Discrepancy"

        return (
            f"### Verified Financial Statement: {company.name} ({company.ticker})\n"
            f"- **Fiscal Year:** {fin.fiscal_year}\n"
            f"- **Total Revenue:** ${fin.total_revenue:,.2f}M\n"
            f"- **Gross Profit:** ${fin.gross_profit:,.2f}M\n"
            f"- **Operating Income:** ${fin.operating_income:,.2f}M\n"
            f"- **Net Income:** ${fin.net_income:,.2f}M\n"
            f"- **R&D Expense:** ${fin.rd_expense:,.2f}M\n"
            f"- **Cash & Equivalents:** ${fin.cash_and_equivalents:,.2f}M\n"
            f"- **Total Assets:** ${fin.total_assets:,.2f}M\n"
            f"- **Total Liabilities:** ${fin.total_liabilities:,.2f}M\n"
            f"- **Shareholder Equity:** ${fin.stockholder_equity:,.2f}M\n"
            f"- **Accounting Equation Status:** {status}\n"
            f"- **Consensus Score:** {fin.consensus_score * 100:.0f}%\n"
        )


@mcp.tool()
def get_risk_radar(ticker: str) -> str:
    """Fetch the top Item 1A corporate risk disclosures for a stock ticker.
    
    Args:
        ticker: The stock ticker symbol (e.g. AAPL, NVDA).
    """
    init_db()
    with Session(engine) as session:
        company = session.exec(select(Company).where(Company.ticker == ticker.upper())).first()
        if not company:
            return f"Error: No company found for ticker '{ticker.upper()}'."

        risks = session.exec(
            select(RiskRecord).where(RiskRecord.company_id == company.id)
        ).all()

        if not risks:
            return f"No risk factors indexed for '{ticker.upper()}'."

        lines = [f"### Risk Radar: {company.name} ({company.ticker})\n"]
        for r in risks:
            lines.append(f"• **[{r.category}] {r.title}** ({r.severity})")
            lines.append(f"  _{r.summary}_\n")
            lines.append(f"  Quote: \"{r.source_quote}\"\n")

        return "\n".join(lines)


@mcp.tool()
def verify_claim_citation(ticker: str, quote: str) -> str:
    """Verify whether a specific claim or quote exists verbatim in the official SEC 10-K filing.
    
    Args:
        ticker: The stock ticker symbol.
        quote: The exact sentence or dollar figure claim to verify.
    """
    init_db()
    with Session(engine) as session:
        company = session.exec(select(Company).where(Company.ticker == ticker.upper())).first()
        if not company:
            return f"Error: No company indexed for ticker '{ticker.upper()}'."

        receipts = session.exec(
            select(AuditReceipt)
            .join(FinancialRecord)
            .where(FinancialRecord.company_id == company.id)
        ).all()

        # Check if quote matches any verified audit receipt
        for r in receipts:
            # Direct verbatim match
            if verify_citation_verbatim(quote, r.source_quote):
                return (
                    f"✔ VERIFIED: Citation confirmed in {r.source_section}.\n"
                    f"Official Quote: \"{r.source_quote}\"\n"
                    f"Recorded Value: ${r.raw_value:,.2f} {r.unit}"
                )
            # Or claim contains both the verified concept quote AND the official reported number
            if r.source_quote and verify_citation_verbatim(r.source_quote, quote):
                val_int = int(r.raw_value) if r.raw_value is not None else -1
                val_str = f"{val_int:,}"
                val_plain = str(val_int)
                if val_str in quote or val_plain in quote:
                    return (
                        f"✔ VERIFIED: Citation confirmed in {r.source_section}.\n"
                        f"Official Quote: \"{r.source_quote}\"\n"
                        f"Recorded Value: ${r.raw_value:,.2f} {r.unit}"
                    )

        return f"⚠ UNVERIFIED: No matching verbatim citation found for ticker {ticker.upper()}."


if __name__ == "__main__":
    # Run standalone stdio server for Claude Desktop / Cursor
    mcp.run()
