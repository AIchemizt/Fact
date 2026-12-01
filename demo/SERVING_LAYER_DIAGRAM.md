# Visual Architecture: The Serving Layer (FastAPI & FastMCP)

A complete architectural guide to how `src/api/app.py`, `routes.py`, `templates/index.html`, and `src/mcp/server.py` serve verified financial intelligence to both human executives and autonomous AI agents.

---

## 1. High-Level Mission: Dual-Channel Distribution

Once Station 5 commits mathematically verified financial records to SQLite, FACT splits into two downstream delivery channels:

```mermaid
flowchart TD
    DB[("SQLite Database<br/>(fact.db)")]
    
    subgraph Channel1["Branch A: Downstream for Humans (Web REST API)"]
        direction TB
        API["FastAPI REST Server<br/>(src/api/app.py & routes.py)"]
        UI["Executive Minimalist Dashboard<br/>(localhost:8000)"]
        API --> UI
    end
    
    subgraph Channel2["Branch B: Downstream for AI Agents (Model Context Protocol)"]
        direction TB
        MCP["FastMCP Tool Server<br/>(src/mcp/server.py)"]
        Agents["Claude Desktop / Cursor AI Agents<br/>(Autonomous Reasoning)"]
        MCP --> Agents
    end
    
    DB --> API
    DB --> MCP
    
    style DB fill:#7c3aed,stroke:#a78bfa,stroke-width:2px,color:#fff
    style Channel1 fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style Channel2 fill:#0f172a,stroke:#34d399,stroke-width:1.5px,color:#fff
    style API fill:#0284c7,stroke:#38bdf8,color:#fff
    style UI fill:#0369a1,stroke:#38bdf8,color:#fff
    style MCP fill:#059669,stroke:#34d399,color:#fff
    style Agents fill:#047857,stroke:#34d399,color:#fff
```

---

## 2. Branch A: FastAPI & The Executive Web UI (`src/api/`)

The RESTful serving layer provides clean JSON contracts for web consumers and powers a zero-clutter, dark-mode financial intelligence dashboard.

```mermaid
flowchart TD
    User["1. Financial Analyst<br/>(Web Browser)"] -->|"Visits http://localhost:8000"| UI["2. Executive Minimalist Web UI<br/>(src/api/templates/index.html)"]
    UI -->|"Calls GET /api/v1/companies/{ticker}/summary"| API["3. FastAPI Application Router<br/>(src/api/routes.py)"]
    API -->|"Queries & Fetches Verified Records"| DB[("4. SQLite Database<br/>(data/fact.db)")]
    
    style User fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style UI fill:#0284c7,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style API fill:#1e293b,stroke:#94a3b8,stroke-width:1.5px,color:#fff
    style DB fill:#7c3aed,stroke:#a78bfa,stroke-width:2px,color:#fff
```

### The 4 Core REST Endpoints (`/api/v1`):

| HTTP Method & Path | Architectural Role | What it Returns |
| :--- | :--- | :--- |
| **`GET /health`** | **System Vitals Check** | Confirms server online status, active LLM engine (DeepSeek Flash), and SQLite database connectivity. |
| **`POST /api/v1/extract`** | **Pipeline Execution Trigger** | Accepts a ticker and 10-K text, executes the 5-node LangGraph consensus pipeline, and returns the full audited report. |
| **`GET /api/v1/companies`** | **Corporate Directory** | Lists all indexed corporate tickers in SQLite with historical record counts. |
| **`GET /api/v1/companies/{ticker}/summary`** | **Verified Snapshot & Auto-Ingest** | Delivers latest audited income statement, balance sheet, verbatim proof receipts, and Item 1A risk radar. If the ticker is missing, dynamically auto-scrapes SEC EDGAR on-the-fly. |

### Key API Capabilities:
1. **Zero-Flicker Dashboard (`GET /`):** Dark-mode financial dashboard serving audited balance sheets, KPI metric cards, and Item 1A risk radars.
2. **On-Demand Auto-Ingestion:** When an analyst queries a ticker not yet indexed in SQLite (e.g. `/api/v1/companies/NVDA/summary`), the endpoint dynamically invokes `EdgarClient` to scrape sec.gov, triggers the 5-node LangGraph pipeline, commits the verified state, and returns the audited result in one continuous request.
3. **CORS & OpenAPI Standard:** Fully compliant with standard OpenAPI/Swagger specifications accessible at `/docs`.

---

## 3. Branch B: FastMCP Agentic Tool Server (`src/mcp/server.py`)

The **Model Context Protocol (MCP)** is the open standard developed by Anthropic to bridge local verified enterprise data directly into LLM agent interfaces like **Claude Desktop** and **Cursor**.

```mermaid
flowchart TD
    User["1. User in Claude Desktop / Cursor<br/>'What was Apple's 2024 revenue<br/>and can you prove it?'"]
    Agent["2. AI Agent Core<br/>(Claude 3.5 Sonnet Brain)"]
    MCP["3. FastMCP Tool Server<br/>(src/mcp/server.py)"]
    SQL[("4. SQLite Database<br/>(data/fact.db)")]
    Answer["5. Zero-Hallucination Answer<br/>(Verbatim Quote + Proof Stamp)"]
    
    User --> Agent
    Agent -->|"Calls tool via stdio"| MCP
    MCP -->|"Reads verified records"| SQL
    SQL --> Answer
    
    style User fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style Agent fill:#0284c7,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style MCP fill:#059669,stroke:#34d399,stroke-width:1.5px,color:#fff
    style SQL fill:#7c3aed,stroke:#a78bfa,stroke-width:2px,color:#fff
    style Answer fill:#047857,stroke:#34d399,stroke-width:2px,color:#fff
```

### The 3 Live FastMCP Tools:

| FastMCP Tool | Input Arguments | What it Returns to Claude / Cursor | Zero-Hallucination Guarantee |
| :--- | :--- | :--- | :--- |
| **`get_company_financials`** | `ticker: str` | Audited financial statement (Revenue, Net Income, Assets, Liabilities, Equity) + Consensus Score. | Returns explicit math status: `PASSED (Zero Hallucination)` only if the accounting equation balanced. |
| **`get_risk_radar`** | `ticker: str` | Top Item 1A corporate disclosures categorized by severity (`HIGH`, `MEDIUM`) with exact source quotes. | Quotes are bound directly to official SEC risk disclosure paragraphs. |
| **`verify_claim_citation`** | `ticker: str`, `quote: str` | Evaluates whether a claim or numerical quote appears verbatim in the audited SEC filing. | Uses Python substring normalization; returns `✔ VERIFIED` or `⚠ UNVERIFIED`. |

---

## 4. Dual-Channel Serving Comparison

```mermaid
flowchart LR
    subgraph Human["Human Experience (Branch A)"]
        H1["Visual Dark-Mode Dashboard"]
        H2["Point & Click Ticker Switching"]
        H3["Green Badges & Collapsible Proof Modals"]
    end
    
    subgraph Agent["AI Agent Experience (Branch B)"]
        A1["Autonomous Tool Selection"]
        A2["Direct stdio JSON-RPC Communication"]
        A3["Ground-Truth Citations for Agentic Synthesis"]
    end
    
    style Human fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style Agent fill:#0f172a,stroke:#34d399,stroke-width:1.5px,color:#fff
```

---

## 5. Interview IQ Visual Decision Tree

```mermaid
flowchart TD
    subgraph Q1["IQ 1: Why FastMCP instead of standard REST endpoints for AI agents?"]
        A1["Answer: REST APIs require custom agent function-calling wrappers and manual schema updates.<br/>MCP is the native, standardized protocol adopted by Anthropic and Cursor, allowing agents<br/>to auto-discover tools and schemas via stdio without HTTP latency or token overhead."]
    end

    subgraph Q2["IQ 2: How does the serving layer prevent stale or missing financial data?"]
        A2["Answer: Lazy on-demand ingestion. If a requested ticker does not exist in SQLite,<br/>the summary endpoint triggers EdgarClient and LangGraph on-the-fly, returning verified records in real time."]
    end

    subgraph Q3["IQ 3: Why decouple the Web UI from the Extraction Engine?"]
        A3["Answer: Separation of concerns. The extraction engine is computationally intensive and synchronous,<br/>while the serving layer is non-blocking (FastAPI + Uvicorn), allowing sub-millisecond query caching<br/>without re-running expensive LLM passes on historical filings."]
    end

    Q1 --> Q2 --> Q3

    style Q1 fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style Q2 fill:#0f172a,stroke:#f59e0b,stroke-width:1.5px,color:#fff
    style Q3 fill:#0f172a,stroke:#ec4899,stroke-width:1.5px,color:#fff
    style A1 fill:#065f46,stroke:#34d399,color:#fff
    style A2 fill:#065f46,stroke:#34d399,color:#fff
    style A3 fill:#065f46,stroke:#34d399,color:#fff
```

---

*Authored for the FACT Financial Intelligence System repository.*
