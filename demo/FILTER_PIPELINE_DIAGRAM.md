# Visual Architecture: Context Filter (`filter.py`)

A 90% visual flowchart guide to how `src/pipeline/filter.py` slices out high-value financial tables, bypasses legal noise, and guards against edge-case filings.

---

## 1. High-Level Mission: Input ➔ Output

```mermaid
flowchart LR
    In["Clean 10-K Text<br/>• 374 KB (100+ Pages)<br/>• Legal Boilerplate, Disclaimers, Bios"] --> F["filter.py Engine<br/>isolate_10k_sections()"]
    F --> Out["Condensed Context<br/>• ~65 KB (~20 Pages)<br/>• Item 8 Financials + Item 1A Risks"]
    
    style In fill:#0284c7,stroke:#38bdf8,stroke-width:2px,color:#fff
    style F fill:#059669,stroke:#34d399,stroke-width:2px,color:#fff
    style Out fill:#7c3aed,stroke:#a78bfa,stroke-width:2px,color:#fff
```

---

## 2. The 3 Internal Gears Inside `filter.py`

```mermaid
flowchart TD
    subgraph Gear1["GEAR 1: Item 1A Risk Factors Isolation"]
        A["Input: Clean Ingested Text"] --> B["Regex Match: ITEM 1A.? RISK FACTORS"]
        B --> C["Capture until ITEM 1B, ITEM 2, or PART II"]
        C --> D["Extracted: item_1a_risks"]
    end

    subgraph Gear2["GEAR 2: Item 8 Financial Statements Isolation"]
        A --> E["Regex Match: ITEM 8.? FINANCIAL STATEMENTS"]
        E --> F["Capture until ITEM 9, PART III, or SIGNATURES"]
        F --> G{"Is Length < 1,500 Chars?"}
        G -->|No: Tables Present| H["Extracted: item_8_financials"]
    end

    subgraph Gear3["GEAR 3: NVIDIA 1-Liner Edge-Case Fallback"]
        G -->|Yes: Cross-Reference Trap| I["Alert: NVDA-Style Part IV Reference Detected"]
        I --> J["Regex Scan: Locate 'Consolidated Balance Sheets'"]
        J --> K{"Does Snippet Contain 'Total assets'?"}
        K -->|Match Found| L["Dynamically Window 35,000 Chars Around Financial Tables"]
        L --> H
    end

    subgraph Gear4["GEAR 4: Packaging & Condensed Assembly"]
        D --> M["Combine Sections with Explicit Delimiters"]
        H --> M
        M --> N["Dictionary Output: condensed_context"]
    end

    style Gear1 fill:#0f172a,stroke:#38bdf8,stroke-width:2px,color:#fff
    style Gear2 fill:#0f172a,stroke:#34d399,stroke-width:2px,color:#fff
    style Gear3 fill:#0f172a,stroke:#f59e0b,stroke-width:2px,color:#fff
    style Gear4 fill:#0f172a,stroke:#ec4899,stroke-width:2px,color:#fff
```

---

## 3. Data Transformation & Token Economics

```mermaid
flowchart LR
    A["Whole Filing Input<br/>• 374,000 Bytes<br/>• ~95,000 Tokens<br/>• 80%+ Legal Boilerplate<br/>• High Hallucination Risk"] -->|"filter.py Compression"| B["Filtered Financial Context<br/>• ~65,000 Bytes<br/>• ~16,000 Tokens<br/>• 83% Token Cost Slashed<br/>• 100% Signal-to-Noise"]
    
    style A fill:#881337,stroke:#f43f5e,stroke-width:2px,color:#fff
    style B fill:#064e3b,stroke:#10b981,stroke-width:2px,color:#fff
```

---

## 4. The NVIDIA "1-Liner Trap" Visualized

```mermaid
flowchart TD
    subgraph Problem["The Failure Mode: Naive Regex"]
        N1["Item 8 Header in NVDA Filing"] --> N2["NVIDIA Text: 'The information required by this item is set forth in Part IV...'"]
        N2 --> N3["Naive Regex Output: 1 Sentence (120 Chars)"]
        N3 --> N4["Downstream LLM Fails: No Balance Sheet Found!"]
    end

    subgraph Solution["The FACT Engineering Solution"]
        S1["Check: len(item_8_text) < 1500 chars"] --> S2["Trigger Semantic Table Anchor"]
        S2 --> S3["Search: 'Consolidated Balance Sheets' + 'Total assets'"]
        S3 --> S4["Capture Anchor Window: [pos - 10,000 : pos + 25,000]"]
        S4 --> S5["Result: Balance Sheet, Income Statement & Cash Flows Captured!"]
    end

    style Problem fill:#450a0a,stroke:#ef4444,stroke-width:2px,color:#fff
    style Solution fill:#064e3b,stroke:#10b981,stroke-width:2px,color:#fff
```

---

## 5. Interview IQ Visual Decision Tree

```mermaid
flowchart TD
    subgraph T1["Decision 1: Token Economics vs 1M Context"]
        Q1["IQ: Modern LLMs have 1M token contexts. Why filter at all?"] --> A1["Answer: Cost, latency, and context degradation.<br/>Feeding 100 pages increases latency by 10x and risks 'lost in the middle' hallucination."]
    end

    subgraph T2["Decision 2: Non-Standard Layouts (The NVDA Trap)"]
        Q2["IQ: How do you handle non-standard SEC filing layouts?"] --> A2["Answer: Multi-tier extraction: Primary regex for standard Item 8,<br/>backed by semantic table anchors ('Total assets') for Part IV cross-references."]
    end

    subgraph T3["Decision 3: LangGraph Pipeline Integration"]
        Q3["IQ: Where does filter.py fit into the LangGraph state machine?"] --> A3["Answer: It executes as Node 1 (filter_node),<br/>transforming raw_text into condensed_text before any LLM inference begins."]
    end

    T1 --> T2 --> T3

    style T1 fill:#0f172a,stroke:#38bdf8,stroke-width:1.5px,color:#fff
    style T2 fill:#0f172a,stroke:#34d399,stroke-width:1.5px,color:#fff
    style T3 fill:#0f172a,stroke:#f59e0b,stroke-width:1.5px,color:#fff
    style Q1 fill:#1e293b,stroke:#94a3b8,color:#fff
    style Q2 fill:#1e293b,stroke:#94a3b8,color:#fff
    style Q3 fill:#1e293b,stroke:#94a3b8,color:#fff
    style A1 fill:#065f46,stroke:#34d399,color:#fff
    style A2 fill:#065f46,stroke:#34d399,color:#fff
    style A3 fill:#065f46,stroke:#34d399,color:#fff
```
