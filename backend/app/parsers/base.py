"""Base parser interface and shared table/row mapping utilities."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional, Tuple
from app.utils.formatters import (
    clean_narration,
    extract_dr_cr_flag,
    parse_indian_amount,
    parse_indian_date,
)

HEADER_ALIASES = {
    "date": [
        "txn date", "transaction date", "tran date", "trans date", "date",
        "posting date", "post date", "txndate", "txn dt", "book date",
    ],
    "value_date": ["value date", "val date", "value dt", "val dt", "effective date"],
    "narration": [
        "narration", "description", "particulars", "remarks", "details",
        "transaction details", "transaction description", "transaction particulars",
        "txn remarks", "comment", "memo", "narrative",
    ],
    "reference": [
        "chq./ref.no.", "chq/ref no", "chq/ref. no.", "ref no", "ref no.",
        "reference", "reference number", "cheque no", "chq no", "utr",
        "utr no", "txn id", "transaction id", "instrument id", "chq./ref no",
        "cheque/ref no", "ref./chq. no", "doc no", "chq. no.",
    ],
    "debit": [
        "withdrawal amt.", "withdrawal amt", "withdrawal", "debit", "debit amount",
        "debit amt", "dr amount", "dr amt", "amount withdrawn", "withdrawn",
        "debit(inr)", "debit (rs)", "withdrawal (dr)", "withdrawal (inr)",
        "outflow", "paid out", "withdrawal amount", "dr",
    ],
    "credit": [
        "deposit amt.", "deposit amt", "deposit", "credit", "credit amount",
        "credit amt", "cr amount", "cr amt", "amount deposited", "deposited",
        "credit(inr)", "credit (rs)", "deposit (cr)", "deposit (inr)",
        "inflow", "paid in", "deposit amount", "cr",
    ],
    "amount": ["amount", "txn amount", "transaction amount", "amt", "amount (inr)", "amount(rs)"],
    "type": ["type", "dr/cr", "cr/dr", "txn type", "transaction type", "indicator", "d/c", "c/d"],
    "balance": [
        "closing balance", "balance", "running balance", "bal", "available balance",
        "balance (inr)", "balance(rs)", "ledger balance", "closing bal", "bal (inr)",
    ],
}

SKIP_ROW_PATTERNS = re.compile(
    r"^(total|grand\s*total|closing\s*balance|opening\s*balance|brought\s*forward|b/f|"
    r"carried\s*forward|c/f|statement\s*summary|summary|page\s+\d+|end\s*of\s*statement|"
    r"generated\s*on|note:|disclaimer|---\s*end)",
    re.IGNORECASE,
)

OPENING_BALANCE_PATTERN = re.compile(
    r"(opening\s*balance|balance\s*brought\s*forward|b/f|open\s*bal)", re.IGNORECASE
)
CLOSING_BALANCE_PATTERN = re.compile(
    r"(closing\s*balance|balance\s*carried\s*forward|c/f|close\s*bal)", re.IGNORECASE
)


@dataclass
class ParsedStatement:
    transactions: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    file_type: str = "unknown"
    page_count: int = 1
    is_ocr_used: bool = False
    opening_balance: Optional[float] = None
    closing_balance: Optional[float] = None
    notes: List[str] = field(default_factory=list)


class BaseStatementParser(ABC):
    """Modular base class so bank-specific parsers can be plugged in easily."""

    parser_name: str = "generic"

    @abstractmethod
    def parse(self, file_path: str) -> ParsedStatement:
        raise NotImplementedError


def _normalize_header(cell: Any) -> str:
    if cell is None:
        return ""
    s = str(cell).replace("\n", " ").replace("\r", " ")
    s = re.sub(r"\s+", " ", s).strip().lower()
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def map_header_columns(row: List[Any]) -> Tuple[Dict[str, int], int]:
    """Map header cell labels to canonical fields; return (column_map, score)."""
    mapping: Dict[str, int] = {}
    used_indices = set()
    normalized = [_normalize_header(c) for c in row]

    # Exact matches first (prioritize specificity)
    priority_order = ["value_date", "date", "narration", "reference", "debit", "credit", "balance", "type", "amount"]
    for field_name in priority_order:
        aliases = HEADER_ALIASES[field_name]
        for idx, header in enumerate(normalized):
            if idx in used_indices or not header:
                continue
            if header in aliases:
                mapping[field_name] = idx
                used_indices.add(idx)
                break

    # Substring fallback matches
    for field_name in priority_order:
        if field_name in mapping:
            continue
        aliases = sorted(HEADER_ALIASES[field_name], key=len, reverse=True)
        for idx, header in enumerate(normalized):
            if idx in used_indices or not header:
                continue
            # Avoid mapping "balance" into "date" or "closing balance" into "narration"
            if field_name == "date" and "value" in header:
                continue
            if field_name == "type" and len(header) > 20:
                continue
            if any(alias in header for alias in aliases if len(alias) >= 3):
                mapping[field_name] = idx
                used_indices.add(idx)
                break

    score = 0
    if "date" in mapping:
        score += 3
    if "narration" in mapping:
        score += 3
    if "debit" in mapping and "credit" in mapping:
        score += 4
    elif "amount" in mapping:
        score += 3
    if "balance" in mapping:
        score += 2
    if "reference" in mapping:
        score += 1
    if "value_date" in mapping:
        score += 1
    return mapping, score


def extract_rows_from_table(
    rows: List[List[Any]],
    source_page: int = 1,
    initial_mapping: Optional[Dict[str, int]] = None,
    base_confidence: float = 0.92,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, int]], Optional[float], Optional[float], List[str]]:
    """Convert raw table rows into transaction dictionaries supporting multiline continuations."""
    txns: List[Dict[str, Any]] = []
    notes: List[str] = []
    mapping = initial_mapping
    start_idx = 0
    opening_bal = None
    closing_bal = None

    if not mapping:
        best_score = 0
        best_idx = -1
        best_map = None
        for idx, row in enumerate(rows[:25]):
            m, score = map_header_columns(row)
            if score > best_score:
                best_score = score
                best_idx = idx
                best_map = m
        if best_score >= 6 and best_map:
            mapping = best_map
            start_idx = best_idx + 1
        else:
            return txns, None, None, None, notes

    def get_cell(row: List[Any], key: str) -> Any:
        idx = mapping.get(key)
        if idx is None or idx >= len(row):
            return None
        return row[idx]

    for row in rows[start_idx:]:
        if not row:
            continue
        non_empty = [clean_narration(c) for c in row if c is not None and str(c).strip() != ""]
        if not non_empty:
            continue

        joined_row = " ".join(non_empty)

        # Skip repeated headers on subsequent pages
        _, header_score = map_header_columns(row)
        if header_score >= 7 and ("date" in joined_row.lower() and ("balance" in joined_row.lower() or "debit" in joined_row.lower() or "withdrawal" in joined_row.lower())):
            continue

        # Capture opening/closing balance summary lines
        if OPENING_BALANCE_PATTERN.search(joined_row) and len(txns) == 0:
            bal_candidate = parse_indian_amount(get_cell(row, "balance"))
            if bal_candidate is None:
                for val in reversed(non_empty):
                    amt = parse_indian_amount(val)
                    if amt is not None:
                        bal_candidate = amt
                        break
            if bal_candidate is not None:
                opening_bal = bal_candidate
            continue

        if CLOSING_BALANCE_PATTERN.search(joined_row):
            d_chk = parse_indian_amount(get_cell(row, "debit")) if "debit" in mapping else None
            c_chk = parse_indian_amount(get_cell(row, "credit")) if "credit" in mapping else None
            nar_chk = clean_narration(get_cell(row, "narration") or "")
            is_zero_flow = (d_chk in (None, 0.0)) and (c_chk in (None, 0.0))
            if (not parse_indian_date(get_cell(row, "date"))) or (is_zero_flow and CLOSING_BALANCE_PATTERN.search(nar_chk)):
                bal_candidate = parse_indian_amount(get_cell(row, "balance"))
                if bal_candidate is None:
                    for val in reversed(non_empty):
                        amt = parse_indian_amount(val)
                        if amt is not None:
                            bal_candidate = amt
                            break
                if bal_candidate is not None:
                    closing_bal = bal_candidate
                continue

        if SKIP_ROW_PATTERNS.match(joined_row.strip()) and not parse_indian_date(get_cell(row, "date")):
            continue

        raw_date = get_cell(row, "date")
        tx_date = parse_indian_date(raw_date)
        raw_val_date = get_cell(row, "value_date")
        val_date = parse_indian_date(raw_val_date)
        narration_cell = clean_narration(get_cell(row, "narration") or "")
        ref_cell = clean_narration(get_cell(row, "reference") or "") or None
        raw_balance = get_cell(row, "balance")
        balance = parse_indian_amount(raw_balance)

        debit_val = 0.0
        credit_val = 0.0

        if "debit" in mapping or "credit" in mapping:
            d_raw = parse_indian_amount(get_cell(row, "debit"))
            c_raw = parse_indian_amount(get_cell(row, "credit"))
            if d_raw is not None:
                debit_val = abs(d_raw)
            if c_raw is not None:
                credit_val = abs(c_raw)
        elif "amount" in mapping:
            amt_raw = get_cell(row, "amount")
            amt = parse_indian_amount(amt_raw)
            if amt is not None:
                type_flag = extract_dr_cr_flag(get_cell(row, "type")) or extract_dr_cr_flag(amt_raw)
                if type_flag == "DEBIT":
                    debit_val = abs(amt)
                elif type_flag == "CREDIT":
                    credit_val = abs(amt)
                elif amt < 0:
                    debit_val = abs(amt)
                else:
                    # Check narration hints only if no explicit sign/type
                    type_text = str(get_cell(row, "type") or "").upper()
                    if "CR" in type_text or "CREDIT" in type_text or "DEP" in type_text:
                        credit_val = abs(amt)
                    elif "DR" in type_text or "DEBIT" in type_text or "WITH" in type_text:
                        debit_val = abs(amt)
                    else:
                        debit_val = abs(amt)
                        notes.append(f"Ambiguous amount sign on page {source_page}; review debit/credit.")

        # Multiline continuation row (no date and no amounts)
        if tx_date is None and debit_val == 0.0 and credit_val == 0.0 and balance is None:
            if txns and narration_cell:
                txns[-1]["narration"] = clean_narration(f"{txns[-1]['narration']} {narration_cell}")
                txns[-1]["original_narration"] = txns[-1]["narration"]
            elif txns and len(non_empty) == 1 and len(non_empty[0]) > 2:
                txns[-1]["narration"] = clean_narration(f"{txns[-1]['narration']} {non_empty[0]}")
                txns[-1]["original_narration"] = txns[-1]["narration"]
            continue

        # Row with amounts/balance but unparsed date — keep for manual review rather than silently dropping
        conf = base_confidence
        if tx_date is None:
            if debit_val == 0.0 and credit_val == 0.0:
                continue
            conf = min(conf, 0.45)
            notes.append(f"Transaction row on page {source_page} had missing/unparseable date; flagged for review.")

        if debit_val == 0.0 and credit_val == 0.0 and balance is None:
            continue

        tx_type = "CREDIT" if credit_val > debit_val else "DEBIT"
        txns.append(
            {
                "transaction_date": tx_date.isoformat() if tx_date else None,
                "value_date": val_date.isoformat() if val_date else None,
                "narration": narration_cell or joined_row[:200],
                "original_narration": narration_cell or joined_row[:200],
                "reference_number": ref_cell,
                "debit": round(debit_val, 2),
                "credit": round(credit_val, 2),
                "balance": round(balance, 2) if balance is not None else None,
                "transaction_type": tx_type,
                "confidence": round(conf, 2),
                "source_page": source_page,
            }
        )

    return txns, mapping, opening_bal, closing_bal, notes


def extract_reference_from_narration(narration: str) -> Optional[str]:
    """Attempt to extract UTR/IMPS/NEFT/RTGS/CHQ reference from narration text."""
    if not narration:
        return None
    patterns = [
        r"\b(?:UTR|REF|RRN)[\s:/\-]*([A-Z0-9]{8,22})\b",
        r"\b(?:NEFT|RTGS|IMPS)[/\-\s]+([A-Z0-9]{8,22})\b",
        r"\bCHQ[\s\./\-]*(?:NO\.?)?[\s:/\-]*(\d{5,8})\b",
    ]
    for pat in patterns:
        m = re.search(pat, narration, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None
