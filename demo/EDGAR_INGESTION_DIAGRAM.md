# Visual Architecture: Automated Ingestion (`edgar.py`)

A 90% visual flowchart guide to how `src/ingestion/edgar.py` fetches, cleans, and saves SEC Form 10-K filings.

---

## 1. High-Level Mission: Input ➔ Output

```mermaid
flowchart LR
    In["User Input: 'NVDA'"] --> E["edgar.py Engine"]
    E --> Out["Clean File: data/sample_10k/nvda_2026_10k.txt"]
    
    style In fill:#0284c7,stroke:#38bdf8,stroke-width:2px,color:#fff
    style E fill:#059669,stroke:#34d399,stroke-width:2px,color:#fff
    style Out fill:#7c3aed,stroke:#a78bfa,stroke-width:2px,color:#fff
```

---

## 2. The 4 Internal Gears Inside `edgar.py`

```mermaid
flowchart TD
    subgraph Gear1["GEAR 1: Ticker-to-CIK Resolution"]
        A["Stock Ticker: NVDA"] --> B{"Is in Local Cache?"}
        B -->|Yes| C["Return CIK: 0001045810"]
        B -->|No| D["Query sec.gov/files/company_tickers.json"]
        D --> E["Search Dictionary & Pad to 10 Digits"]
        E --> C
    end

    subgraph Gear2["GEAR 2: SEC Compliance Handshake"]
        C --> F["Build HTTP Headers"]
        F --> G["Attach User-Agent: FactEngine contact@fact.dev"]
        G --> H["Prevents SEC HTTP 403 Firewall Block"]
    end

    subgraph Gear3["GEAR 3: Submissions Metadata Filter"]
        H --> I["Query data.sec.gov Submissions API"]
        I --> J["Read Recent Filings Array"]
        J --> K{"Is Form == 10-K?"}
        K -->|Skip| L["Ignore 10-Q, 8-K, Proxies"]
        K -->|Match| M["Extract Accession Number & Primary Document"]
        M --> N["Construct Final Document URL"]
    end

    subgraph Gear4["GEAR 4: Download & Noise Stripper"]
        N --> O["Download Raw 10-K Webpage - 2.0 MB HTML"]
        O --> P["Trafilatura Parser Engine"]
        P --> Q["Strip CSS, Scripts, XBRL & HTML Tags"]
        Q --> R["Preserve Clean Text & Tabular Financials - 374 KB"]
        R --> S["Write Clean File to data/sample_10k/"]
    end

    style Gear1 fill:#0f172a,stroke:#38bdf8,stroke-width:2px,color:#fff
    style Gear2 fill:#0f172a,stroke:#34d399,stroke-width:2px,color:#fff
    style Gear3 fill:#0f172a,stroke:#f59e0b,stroke-width:2px,color:#fff
    style Gear4 fill:#0f172a,stroke:#ec4899,stroke-width:2px,color:#fff
```

---

## 3. Data Transformation Visual

```mermaid
flowchart LR
    A["Raw SEC Webpage<br/>• 2,000,000 bytes<br/>• 1,300+ HTML tags<br/>• Inline XBRL & CSS"] -->|"Trafilatura Noise Stripping"| B["Clean Ingested Text<br/>• 374,000 bytes<br/>• 81% Noise Removed<br/>• Clean Tables Intact"]
    
    style A fill:#881337,stroke:#f43f5e,stroke-width:2px,color:#fff
    style B fill:#064e3b,stroke:#10b981,stroke-width:2px,color:#fff
```

---

## 4. Interview IQ Visual Decision Tree

```mermaid
flowchart TD
    Q1["IQ: How do you bypass SEC IP blocking?"] --> A1["Answer: We supply strict RFC-compliant User-Agent headers with contact info."]
    Q2["IQ: How do you identify companies across ticker changes?"] --> A2["Answer: We resolve tickers to permanent 10-digit zero-padded SEC CIKs."]
    Q3["IQ: Why not send raw HTML to the LLM?"] --> A3["Answer: Raw HTML wastes 80%+ tokens on tags; Trafilatura extracts pure tables."]

    style Q1 fill:#1e293b,stroke:#94a3b8,color:#fff
    style Q2 fill:#1e293b,stroke:#94a3b8,color:#fff
    style Q3 fill:#1e293b,stroke:#94a3b8,color:#fff
    style A1 fill:#065f46,stroke:#34d399,color:#fff
    style A2 fill:#065f46,stroke:#34d399,color:#fff
    style A3 fill:#065f46,stroke:#34d399,color:#fff
```
