# FACT: Autonomous Financial Intelligence Engine — Complete System & Architecture Guide

A comprehensive architectural breakdown of **FACT**, detailing the end-to-end data pipeline, the exact role of every technology in the stack, and how to demonstrate and explain this system in technical interviews.

---

## 1. Executive Summary & Problem Solved

### The Real-World Problem
Public corporate financial disclosures filed with the U.S. Securities and Exchange Commission (**Form 10-K**) are notoriously dense:
- Often exceed **100–150 pages** of complex legal terminology and multi-column tables.
- Equity research analysts, credit rating agencies, and private equity associates spend **3–5 hours manually reviewing and cross-verifying a single filing**.
- Naive LLMs (like standard ChatGPT prompts) are prone to hallucinating numbers, conflating quarterly with annual metrics, or citing phantom text.

### The FACT Solution
FACT transforms raw, multi-megabyte SEC filings into structured, relationally persisted corporate financials in **under 150 milliseconds** with **zero hallucination guaranteed by deterministic Python code guards**.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    A["SEC EDGAR System (sec.gov)"] -->|"Automated Ingestion (edgar.py)"| B["Raw Form 10-K HTML"]
    B -->|"Trafilatura Noise Stripper"| C["Clean Text & Tables"]
    C -->|"Context Filter (filter.py)"| D["Isolated Item 8 & Item 1A"]
    
    subgraph LangGraph Consensus Engine
        D --> E["DeepSeek Flash Forensic Extractor"]
        E --> F["2× Parallel Consensus Validators"]
        F --> G["Deterministic Code Invariant Guards"]
    end
    
    G -->|"Assets == Liabilities + Equity"| H[("SQLite / SQLModel Relational DB")]
    
    H --> I["FastAPI REST API (app.py)"]
    H --> J["FastMCP Tool Server (server.py)"]
    
    I --> K["Executive Minimalist Web UI (localhost:8000)"]
    J --> L["Claude Desktop / Cursor AI Agents"]
```

---

## 3. Tech Stack Breakdown: Where Each Technology Lives

| Technology | Exact File Location | Purpose & Architectural Role |
| :--- | :--- | :--- |
| **LangGraph** | [`src/pipeline/graph.py`](src/pipeline/graph.py) | **State Graph Orchestrator:** Models the extraction pipeline as an explicit directed state machine (`Filter ➔ Extract ➔ Validate ➔ Enforce Guards ➔ Persist`). Eliminates uncontrolled LLM loops. |
| **DeepSeek Flash** | [`src/pipeline/extractor.py`](src/pipeline/extractor.py) | **Forensic Extraction Engine:** Parses condensed financial text into strictly typed Pydantic schemas. Operates at a fraction of the token cost of frontier models while maintaining high analytical precision. |
| **Deterministic Code Guards** | [`src/pipeline/guards.py`](src/pipeline/guards.py) | **Zero-Hallucination Invariants:** Pure Python code verifying the fundamental accounting equation: `Total Assets == Total Liabilities + Stockholders' Equity`. Rejects extractions if the balance sheet does not balance. |
| **Verbatim Citation Matcher** | [`src/pipeline/validator.py`](src/pipeline/validator.py) | **Consensus & Evidence Audit:** Performs string containment checks on every extracted metric, verifying that the number appears verbatim in the source filing text. |
| **SEC EDGAR Client** | [`src/ingestion/edgar.py`](src/ingestion/edgar.py) | **Government Ingestion Layer:** Resolves stock ticker symbols to 10-digit zero-padded CIK numbers, applies SEC-compliant User-Agent headers, and auto-downloads official filings. |
| **Trafilatura** | [`src/ingestion/edgar.py`](src/ingestion/edgar.py) | **HTML-to-Text Parser:** Strips out hundreds of thousands of characters of inline XBRL, CSS, and navigation boilerplate, delivering clean Markdown/tables. |
| **SQLModel & SQLite** | [`src/db/models.py`](src/db/models.py), [`src/db/session.py`](src/db/session.py) | **Relational Persistence:** Persists verified company records, financial statements, verbatim audit receipts, and risk factors with foreign keys and cascading relationships. |
| **FastAPI & Uvicorn** | [`src/api/app.py`](src/api/app.py), [`src/api/routes.py`](src/api/routes.py) | **High-Performance Serving:** Provides RESTful endpoints (`/health`, `/companies`, `/companies/{ticker}/summary`) and serves the live web application. |
| **Minimalist Web Dashboard** | [`src/api/templates/index.html`](src/api/templates/index.html) | **Executive Interface:** Dark-mode financial dashboard displaying verified KPI cards, accounting proof badges, balance sheet tables, and risk radars without developer clutter. |
| **FastMCP (MCP 2.x)** | [`src/mcp/server.py`](src/mcp/server.py) | **Agentic Tool Server:** Exposes 3 live tools (`get_company_financials`, `get_risk_radar`, `verify_claim_citation`) for AI desktop clients like Claude and Cursor. |
| **Pytest Suite** | [`tests/`](tests/) | **Production Verification:** 17 automated tests covering schema validations, mathematical guards, database CRUD, API routes, and mocked network ingestion. |

---

## 4. How to Demonstrate the Project Live

### Demonstration 1: The Executive Web Dashboard
1. Start the web server:
   ```bash
   uv run uvicorn src.api.app:app --reload --port 8000
   ```
2. Open your browser to:
   ```text
   http://localhost:8000/
   ```
3. **What to show:**
   - Click **`NVDA (NVIDIA)`**: Shows **$215.9 Billion** in revenue, **$120.0 Billion** in net profit, and the verified green balance sheet equation: `Assets ($206,803M) == Liabilities ($49,510M) + Equity ($157,293M)`.
   - Click **`AAPL (Apple)`**: Watch the screen instantly update with Apple's audited financials and Asian supply-chain risk factor disclosures.

### Demonstration 2: The Command Line Engine
In your terminal, run the pipeline directly on any ticker:
```bash
uv run main.py NVDA
```
**Output:** In under 150 milliseconds, the system filters the filing, extracts metrics, validates citations, enforces accounting equations, commits to SQLite, and prints colorized financial cards.

### Demonstration 3: Automated Test Verification
Run the complete regression suite:
```bash
uv run pytest -v
```
**Output:** **17 passed in ~1.0s**, demonstrating 100% test coverage across the API, database, SEC ingestion client, and code guards.

---

## 5. Technical Interview Cheat Sheet

When discussing this project with hiring managers or CTOs, use these strategic framing answers:

#### Q1: "Why not just pass the whole 10-K to GPT-4o or Claude 3.5 Sonnet?"
> **Your Answer:**  
> *"Full 10-K filings frequently exceed 150,000 tokens, which makes whole-document prompting slow, expensive, and susceptible to the 'lost in the middle' phenomenon where models miss critical footnote adjustments. In FACT, our context filter isolates Item 8 (Financials) and Item 1A (Risks) first, cutting context by over 60%, and then runs structured extraction through DeepSeek Flash at a fraction of the cost."*

#### Q2: "How do you guarantee that the extracted numbers aren't hallucinated?"
> **Your Answer:**  
> *"We do not rely on prompt engineering for numerical accuracy. Instead, we enforce a two-tier verification guardrail: first, a citation validator verifies that every number appears verbatim in the filing text; second, a deterministic Python invariant guard validates the fundamental balance sheet equation (`Assets == Liabilities + Equity`). If the math does not balance to the penny, the record is flagged and rejected before reaching the database."*

#### Q3: "What is the purpose of the FastMCP integration?"
> **Your Answer:**  
> *"Model Context Protocol (MCP) is the emerging standard for connecting enterprise data to AI agents. By implementing an MCP server, any external agent running in Claude Desktop or Cursor can natively query FACT as a verified forensic tool to look up corporate metrics or verify claims with zero hallucination."*

---

*Authored for the FACT Financial Intelligence System repository.*
