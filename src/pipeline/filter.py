"""Context filter & noise stripper for SEC Form 10-K filings.

Isolates Item 8 (Financial Statements) and Item 1A (Risk Factors),
stripping out 80%+ of legal boilerplate, proxy statements, and exhibits
to optimize token usage and slash processing costs.

Incorporates structural heuristics inspired by battle-tested SEC parsers:
- Table of Contents (TOC) link/length suppression to avoid premature cutoffs
- Flexible multi-spacing and non-breaking space normalization
- Line-start & table-row heading boundaries to ignore casual prose mentions
- Dual-anchor tabular financial statement isolation
- Part boundary and heading-level fallbacks
"""

import re
from typing import Dict, List, Optional


def _extract_item_section(
    raw_text: str,
    item_header_pattern: str,
    terminator_pattern: str,
    min_length: int = 1500
) -> str:
    """Extract a substantial SEC Item section while bypassing short Table of Contents mentions."""
    start_matches = list(re.finditer(item_header_pattern, raw_text, re.IGNORECASE))
    for sm in start_matches:
        start_pos = sm.start()
        term_match = re.search(terminator_pattern, raw_text[start_pos + 50:], re.IGNORECASE)
        if term_match:
            end_pos = start_pos + 50 + term_match.start()
            candidate = raw_text[start_pos:end_pos].strip()
        else:
            candidate = raw_text[start_pos:start_pos + 45000].strip()

        # TOC heuristic: Table of Contents entries are typically < 800 characters before the next item
        if len(candidate) >= min_length:
            return candidate

    return ""


def isolate_10k_sections(raw_text: str) -> Dict[str, str]:
    """Parse raw SEC 10-K text and isolate high-value sections.
    
    Returns a dictionary with:
      - 'item_8_financials': The financial statement tables and notes
      - 'item_1a_risks': The risk factor disclosures
      - 'condensed_context': Combined clean text for extraction
    """
    if not raw_text:
        return {"item_8_financials": "", "item_1a_risks": "", "condensed_context": ""}

    # 1. Extract Item 1A (Risk Factors)
    # Requires line-start/row-start and substantive heading to ignore casual sentences (e.g. "see Item 1A")
    item_1a_pattern = r'(?:[\r\n\|\.]|^)\s*ITEM\s*1A[\.\:\-\s\u2013\u2014—–]+(?:[A-Za-z\s,–\-\(\)\u2013\u2014—]*?)RISK\s+FACTORS'
    item_1a_terminator = r'(?:[\r\n\|]|^)\s*(?:ITEM\s*1B\b|ITEM\s*1C\b|ITEM\s*2\b|PART\s*II\b)'
    item_1a_text = _extract_item_section(raw_text, item_1a_pattern, item_1a_terminator, min_length=4000)

    # Fallback for companies omitting formal "ITEM 1A" prefix (e.g. McDonald's, Exxon, modern SEC Reg S-K groupings)
    if not item_1a_text:
        rf_pattern = r'(?:[\r\n\|]|^)\s*(?:Risks?\s+Related\s+to\b|Economic\s+and\s+Strategic\s+Risks\b|Strategic\s+Risks\b|Risk\s+Factors\s*[\n\r]+|The\s+following\s+discussion\s+of\s+[\"“]Risk\s+Factors[\"”]|Set\s+forth\s+below\s+and\s+elsewhere\s+in\s+this\s+report\s+and\s+in\s+other\s+documents\s+we\s+file\s+with\s+the\s+SEC\s+are\s+descriptions\s+of\s+the\s+risks|The\s+risks\s+described\s+below\s+could|Please\s+carefully\s+consider\s+the\s+following\s+discussion\s+of\s+significant\s+factors|[A-Za-z0-9\’\']+\s+financial\s+and\s+operating\s+results\s+are\s+subject\s+to\s+a\s+variety\s+of\s+risks)'
        rf_terminator = r'(?:[\r\n\|]|^)\s*(?:ITEM\s*1B\b|ITEM\s*1C\b|ITEM\s*2\b|PART\s*II\b|\n\s*Cybersecurity\b|\n\s*Properties\b)'
        item_1a_text = _extract_item_section(raw_text, rf_pattern, rf_terminator, min_length=1500)

    if not item_1a_text:
        # Broad fallback for any "Risk Factors" heading with substantial content
        broad_rf = list(re.finditer(r'(?:[\r\n\|]|^)\s*Risk\s+Factors\b', raw_text, re.IGNORECASE))
        for m in broad_rf:
            pos = m.start()
            line_snip = raw_text[pos:pos + 120].split('\n')[0]
            if re.search(r'\|\s*\d+\s*\||\.{4,}|\bpage\b', line_snip, re.IGNORECASE):
                continue
            snippet = raw_text[pos:pos + 35000].strip()
            if len(snippet) > 4000 and ("risks" in snippet.lower() or "adversely affect" in snippet.lower()):
                item_1a_text = snippet
                break

    # 2. Extract Item 8 (Financial Statements)
    # Requires substantive heading and rejects casual conversational cross-references in paragraphs
    item_8_pattern = r'(?:[\r\n\|]|^)\s*ITEM\s*8[\.\:\-\s\u2013\u2014—–]+(?:[A-Za-z\s,–\-\(\)\u2013\u2014—]*?)FINANCIAL\s+STATEMENTS'
    item_8_terminator = r'(?:\bITEM\s*9\b|\bPART\s*III\b|\bSIGNATURES\b)'
    item_8_text = _extract_item_section(raw_text, item_8_pattern, item_8_terminator, min_length=2000)

    # Anchor 1: Locate the actual balance sheet and statements of operations tables
    # Verifies that Item 8 actually contains markdown table pipes and both asset and liability/equity keywords.
    # If Item 8 already has substantial extracted content (> 40k chars), do not overwrite it with a clamped window.
    needs_anchor_1 = (
        len(item_8_text) < 1500
        or (len(item_8_text) <= 40000 and "|" not in item_8_text)
        or (len(item_8_text) <= 40000 and not any(k in item_8_text[:25000].lower() for k in ["total assets", "current assets", "balance sheet", "financial position"]))
        or (len(item_8_text) <= 40000 and not any(k in item_8_text[:25000].lower() for k in ["total liabilities", "liabilities and", "total equity", "total stockholders", "shareholders' equity", "deposits"]))
    )
    if needs_anchor_1:
        bal_pattern = r'(?:[\r\n\|]|^)\s*(?:Consolidated\s+Balance\s+Sheets?|CONSOLIDATED\s+BALANCE\s+SHEETS?|Consolidated\s+Statements?\s+of\s+Financial\s+Position|Consolidated\s+Statements?\s+of\s+Financial\s+Condition|Consolidated\s+Statements?\s+of\s+Condition|Statement\s+of\s+Financial\s+Position)(?:[^\r\n\|]*?(?:\(in|\(\$|[\r\n\|]|$))'
        matches = list(re.finditer(bal_pattern, raw_text, re.IGNORECASE))
        for m in matches:
            pos = m.start()
            header_line = raw_text[pos:pos + 120]
            if any(w in header_line.lower() for w in ['analysis', 'discussion', 'changes', 'fair value', 'netting', 'derivative']):
                continue
            snippet = raw_text[pos:pos + 4000]
            lower_snip = snippet.lower()
            if '|' in snippet[:600]:
                has_asset = any(k in lower_snip for k in ['total assets', 'current assets', 'cash and cash equivalents', 'cash and equivalents'])
                has_liab_or_eq = any(k in lower_snip for k in ['total liabilities', 'liabilities and', 'total equity', 'total stockholders', "shareholders' equity", 'deposits'])
                if has_asset and has_liab_or_eq:
                    # Look backwards for section heading or limit lookback to 2000 characters to prevent exhibit list bleed
                    pre_window = raw_text[max(0, pos - 10000):pos]
                    hd_match = list(re.finditer(r'(?:ITEM\s*8|FINANCIAL\s+STATEMENTS)', pre_window, re.IGNORECASE))
                    if hd_match:
                        start = max(0, pos - 10000 + hd_match[-1].start())
                    else:
                        start = max(0, pos - 2000)
                    end = min(len(raw_text), pos + 45000)
                    item_8_text = raw_text[start:end].strip()
                    break

    # Anchor 2 Fallback: If revenue, sales, or earnings was not captured in the Anchor 1 window,
    # search explicitly for the Income / Operations Statement table anywhere across the document and append it.
    if "revenue" not in item_8_text.lower() and "sales" not in item_8_text.lower() and "earnings" not in item_8_text.lower():
        inc_regex = re.compile(
            r'(Consolidated\s+Statements?\s+of\s+(Operations|Income|Earnings)|'
            r'CONSOLIDATED\s+STATEMENTS?\s+OF\s+(OPERATIONS|INCOME|EARNINGS)|'
            r'Statements?\s+of\s+(Operations|Income|Earnings))',
            re.IGNORECASE
        )
        inc_matches = [m.start() for m in inc_regex.finditer(raw_text)]
        for pos in inc_matches:
            snippet = raw_text[pos:pos + 4000]
            if '|' in snippet[:500] and ('revenue' in snippet.lower() or 'sales' in snippet.lower() or 'net income' in snippet.lower() or 'earnings' in snippet.lower()):
                end = min(len(raw_text), pos + 15000)
                income_table = raw_text[pos:end].strip()
                item_8_text = f"{item_8_text}\n\n=== ANCHOR 2: CONSOLIDATED REVENUE / INCOME STATEMENT ===\n{income_table}"
                break

    # Put Financial Statements FIRST so they are never truncated by lengthy risk disclosures
    if not item_8_text and not item_1a_text:
        condensed = raw_text.strip()
    else:
        condensed = f"=== SECTION: ITEM 8. FINANCIAL STATEMENTS ===\n{item_8_text}\n\n=== SECTION: ITEM 1A. RISK FACTORS ===\n{item_1a_text[:20000]}"

    return {
        "item_8_financials": item_8_text,
        "item_1a_risks": item_1a_text,
        "condensed_context": condensed
    }
