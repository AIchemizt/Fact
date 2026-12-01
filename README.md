# 🔍 FACT: Autonomous Financial Extraction & Vector RAG Engine

[![Live Demo](https://img.shields.io/badge/Live_Demo-Vercel-000000.svg?logo=vercel)](https://fact-five.vercel.app/dashboard)
[![CI Pipeline](https://github.com/AIchemizt/Fact/actions/workflows/ci.yml/badge.svg)](https://github.com/AIchemizt/Fact/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.159+-009688.svg)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-Stateful_Agents-orange.svg)](https://langchain-ai.github.io/langgraph/)
[![Supabase](https://img.shields.io/badge/Supabase-PostgreSQL_%2B_pgvector-3ECF8E.svg)](https://supabase.com)
[![MCP](https://img.shields.io/badge/MCP-2.x_Compliant-black.svg)](https://modelcontextprotocol.io)

> **Live Demo:** [**fact-five.vercel.app/dashboard**](https://fact-five.vercel.app/dashboard) · [**Risk Radar (Semantic Search)**](https://fact-five.vercel.app/radar)  
> **Production-grade AI extraction & RAG engine that parses 150+ page SEC Form 10-K filings into Supabase PostgreSQL with mathematical receipts, verbatim citations, and `pgvector` semantic risk search.**

---

## 🌟 The Core Problem Solved

Standard LLM pipelines fail on financial reports: they hallucinate numbers, confuse fiscal years, drop context across 200 pages, and provide zero provenance.

**`fact`** treats LLMs as probabilistic components surrounded by **deterministic software guardrails**:
1. **Multi-Agent Consensus Voting:** 2× parallel DeepSeek validators must reach agreement before any number is trusted.
2. **Deterministic Code Guards:** Python verifies the fundamental accounting equation (`Assets == Liabilities + Equity`) and operational margins in code—not prompts.
3. **Verbatim Citation Verification:** Every extracted dollar figure is verified as an exact word-for-word substring from the official SEC filing text.
4. **99% Cost Reduction:** Powered 100% by **DeepSeek Flash (`deepseek-flash`)**, extracting full corporate annual reports for **under $0.01 per company**.

---

## 🏛️ System Architecture

```mermaid
graph TD
    User["Client / Webhook / Claude MCP"] --> API["FastAPI REST API /docs"]
    User --> MCP["FastMCP Server (Claude / Cursor)"]
    
    API --> LG["LangGraph Orchestrator (Stateful Graph)"]
    
    subgraph "The 3-Stage DeepSeek Consensus Engine"
        LG --> Node1["Stage 1: Context Filter (DeepSeek Flash)"]
        Node1 -->|Strips 80% Boilerplate| Node2["Stage 2: Structured Extractor (DeepSeek Flash)"]
        Node2 -->|Pydantic V2 Schema| Node3["Stage 3: 2× Parallel Consensus Validators"]
        Node3 -->|Verbatim Substring Proof| Node4["Deterministic Code Guards (Python Math Check)"]
    end
    
    Node4 --> DB[("Supabase PostgreSQL + pgvector + fact-vault")]
    DB --> Output["Vercel UI (24/7 Read) + Risk Radar + Proof Receipts"]
```

### 🌐 2-Lane Hybrid Cloud Architecture
- **Lane 1 (24/7 Cloud Read UI):** Static frontend (`public/` + `vercel.json`) hosted on **Vercel** querying Supabase REST, `pg_trgm` fuzzy search, and `match_risks` (`pgvector`) RPC directly.
- **Lane 2 (Live AI Compute Node):** Run `./start_engine.sh` to launch local FastAPI + **Cloudflare Tunnel (`cloudflared`)**, auto-registering the live HTTPS URL in Supabase `engine_status` for zero-config discovery.

---

## 📊 Live Outputs: Zero-Trust Proof Receipts

When running on Apple Inc. (`AAPL` FY2024 Form 10-K), `fact` delivers mathematically verified receipts:

```text
======================================================================
 🔍 FACT: DETERMINISTIC FINANCIAL INTELLIGENCE ENGINE
 Model: DeepSeek Flash (Zero-Hallucination Consensus Architecture)
======================================================================

📊 FINANCIAL VITALS (FY2024):
  • Total Revenue:          $391,035.00M
  • Gross Profit:           $180,683.00M
  • Operating Income:       $123,216.00M
  • Net Income:             $93,736.00M
  • R&D Expense:            $31,370.00M
  • Cash & Equivalents:     $29,942.00M
  • Total Assets:           $364,980.00M
  • Total Liabilities:      $308,030.00M
  • Shareholder Equity:     $56,950.00M

🛡️ DETERMINISTIC CODE GUARDS:
  ✔ Accounting Equation PASSED: Assets ($364,980.0M) == Liabilities ($308,030.0M) + Equity ($56,950.0M)

📜 ZERO-TRUST PROOF RECEIPTS (3 verified):
  • [VERIFIED] total_revenue: Total net sales: $391,035 (Item 8 — Consolidated Statements of Operations)
  • [VERIFIED] rd_expense: Research and development: $31,370 (Item 8 — Consolidated Statements of Operations)
  • [VERIFIED] total_assets: Total assets: $364,980 (Item 8 — Consolidated Balance Sheets)

🚨 RISK RADAR (Section 1A):
  • [OPERATIONAL] Global Supply Chain Concentration in Asia
    "Substantially all manufacturing outsourced to partners in Asia including mainland China, Taiwan, and Vietnam."
  • [FINANCIAL] Macroeconomic & Global Consumer Uncertainty
    "Tighter credit, inflation, and geopolitical conflicts threaten consumer hardware upgrade cycles."
```

---

## ⚡ Quickstart

### 1. Install Dependencies (via Astral `uv`)
```bash
# Clone and enter directory
cd fact

# Install all dependencies into virtualenv
uv sync
```

### 2. Configure Environment
```bash
cp .env.example .env
# Add your DEEPSEEK_API_KEY (Optional for local sample test runs)
```

### 3. Run the Interactive CLI Demo
```bash
uv run main.py
```

### 4. Start the FastAPI Production Server
```bash
uv run uvicorn src.api.app:app --reload --port 8000
```
Open **`http://localhost:8000/docs`** to explore the interactive Swagger API documentation.

### 5. Start the Hybrid Cloud Tunnel (Optional)
```bash
./start_engine.sh
```
Starts FastAPI + Cloudflare Tunnel and auto-registers the live compute URL in Supabase.

### 6. Run the Automated Test Suite
```bash
uv run pytest -v
```

---

## 🔌 Model Context Protocol (MCP) Integration

Connect **Claude Desktop** or **Cursor** directly to `fact` by adding this to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "fact": {
      "command": "uv",
      "args": ["run", "python", "-m", "src.mcp.server"],
      "cwd": "/path/to/fact"
    }
  }
}
```

Now you can prompt Claude:
> *"What were Apple's verified 2024 R&D expenses and what does the official SEC filing quote say?"*

---

## 🐳 Docker Deployment

Launch the entire stack with a single command:
```bash
docker compose up --build
```

---

## 🛠️ The Production Tech Stack

| Layer | Technology | Architectural Purpose |
|:---|:---|:---|
| **Runtime & Tooling** | **Python 3.10+**, **`uv`** | Sub-second package resolutions & async concurrency. |
| **API & Schemas** | **FastAPI**, **Pydantic V2** | Async REST endpoints with strict Pydantic runtime typing. |
| **Orchestration** | **LangGraph** | Stateful agent graph with checkpointing and error isolation. |
| **Model Engine** | **DeepSeek Flash (`deepseek-flash`)** | High-speed structured extraction at <$0.01 per filing. |
| **Vector & Search** | **FastEmbed (`bge-small-en-v1.5`)**, **`pgvector`**, **`pg_trgm`** | Local 384-dim embeddings ($0 cost), cosine risk search & typo-tolerant lookup. |
| **Persistence & Vault** | **Supabase PostgreSQL**, **SQLModel**, **`fact-vault`** | 5 relational tables + Supabase Object Storage for archived 10-Ks. |
| **Hybrid Deployment** | **Vercel**, **Cloudflare Tunnel (`cloudflared`)** | 24/7 cloud read UI + zero-config local AI compute tunnel. |
| **Verification & QA** | **Consensus Voting**, **`pytest`** | Multi-validator threshold + code-level mathematical invariants. |
| **Agent Tooling** | **FastMCP (MCP 2.x)** | Model Context Protocol server for Claude Desktop / Cursor. |
| **Containerization** | **Docker**, **docker-compose** | 1-command portable deployment. |
| **CI/CD** | **GitHub Actions** | Automated pytest execution on every push. |

---

## 👤 Author

**Abhishek Chandel**  
AI Systems Builder & Pipeline Automation Specialist  
- GitHub: [@AIchemizt](https://github.com/AIchemizt)
- Email: `abhichandel0965@gmail.com`
- LinkedIn: [link-abhishek](https://linkedin.com/in/link-abhishek)
