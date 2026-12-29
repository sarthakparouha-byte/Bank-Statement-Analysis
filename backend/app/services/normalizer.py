"""Transaction cleaning, standardization, and counterparty extraction."""

import re
from typing import Any, Dict, List, Optional
from app.parsers.base import extract_reference_from_narration
from app.utils.formatters import clean_narration, parse_indian_amount, parse_indian_date

COUNTERPARTY_NOISE = re.compile(
    r"\b(NEFT|RTGS|IMPS|UPI|ACH|NACH|ECS|POS|ATM|CLG|TRF|TRANSFER|BY|TO|CR|DR|"
    r"PAYMENT|PAY|DEBIT|CREDIT|IND|INDIA|LTD|LIMITED|PVT|PRIVATE|BANK|IN|MMT|MOB)\b",
    re.IGNORECASE,
)


def extract_counterparty(narration: str) -> Optional[str]:
    """Extract a readable probable counterparty name from Indian bank narrations."""
    if not narration:
        return None
    text = clean_narration(narration)

    # UPI format: UPI/DR/123456/MERCHANT NAME/BANK/...
    upi_parts = [p.strip() for p in re.split(r"[/\-]", text) if p.strip()]
    if text.upper().startswith("UPI") and len(upi_parts) >= 3:
        for part in upi_parts[1:]:
            if re.match(r"^[A-Za-z][A-Za-z0-9\s\.&]{2,35}$", part) and part.upper() not in {"DR", "CR", "PAY", "UPI", "NA", "OKHDFCBANK", "OKICICI", "OKSBI", "OKAXIS", "YBL", "IBL", "AXL"}:
                if "@" not in part and not re.match(r"^(HDFC|ICIC|SBIN|UTIB|KKBK|YESB|BARB|PUNB|IDFB|CNRB)", part.upper()):
                    return part.title()[:80]

    # NEFT/RTGS/IMPS structured slash-separated narration
    if re.search(r"^(NEFT|RTGS|IMPS|ACH|NACH|ECS)", text, re.IGNORECASE) and "/" in text:
        parts = [p.strip() for p in text.split("/") if p.strip()]
        for part in parts:
            if re.match(r"^[A-Za-z][A-Za-z\s\.&]{3,45}$", part):
                cleaned_p = COUNTERPARTY_NOISE.sub("", part).strip(" -.,/")
                if len(cleaned_p) >= 3:
                    return re.sub(r"\s{2,}", " ", cleaned_p).title()[:80]

    # Fallback: strip noise tokens and reference codes
    stripped = re.sub(r"\b[A-Z0-9]{9,}\b", "", text)
    stripped = re.sub(r"[/|:]+", " ", stripped)
    stripped = COUNTERPARTY_NOISE.sub(" ", stripped)
    stripped = re.sub(r"\b\d+\b", " ", stripped)
    stripped = re.sub(r"\s{2,}", " ", stripped).strip(" -.,")
    if 3 <= len(stripped) <= 60:
        return stripped.title()[:80]
    return None


def normalize_transactions(raw_transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Standardize extracted transactions into clean, typed dictionaries."""
    normalized: List[Dict[str, Any]] = []

    for idx, tx in enumerate(raw_transactions):
        orig_nar = str(tx.get("original_narration") or tx.get("narration") or "").strip()
        narration = clean_narration(orig_nar)

        tx_date = parse_indian_date(tx.get("transaction_date"))
        val_date = parse_indian_date(tx.get("value_date"))

        debit = parse_indian_amount(tx.get("debit"))
        credit = parse_indian_amount(tx.get("credit"))
        balance = parse_indian_amount(tx.get("balance"))

        debit = round(abs(debit), 2) if debit is not None else 0.0
        credit = round(abs(credit), 2) if credit is not None else 0.0

        # Handle case where both are negative/zero inconsistently
        if credit > 0 and debit > 0:
            # Keep both so validator can flag for review (do not silently erase)
            tx_type = "CREDIT" if credit >= debit else "DEBIT"
        elif credit > 0:
            tx_type = "CREDIT"
        else:
            tx_type = "DEBIT"

        ref = tx.get("reference_number")
        if not ref:
            ref = extract_reference_from_narration(narration)
        if ref:
            ref = clean_narration(str(ref))[:150]

        confidence = float(tx.get("confidence", 0.8) or 0.8)
        confidence = max(0.0, min(1.0, round(confidence, 2)))

        counterparty = tx.get("counterparty") or extract_counterparty(narration)

        normalized.append(
            {
                "transaction_date": tx_date.isoformat() if tx_date else None,
                "value_date": val_date.isoformat() if val_date else None,
                "narration": narration or "[UNREADABLE NARRATION]",
                "original_narration": orig_nar or "[UNREADABLE NARRATION]",
                "reference_number": ref,
                "debit": debit,
                "credit": credit,
                "balance": round(balance, 2) if balance is not None else None,
                "transaction_type": tx_type,
                "category": tx.get("category") or "UNCLASSIFIED",
                "sub_category": tx.get("sub_category"),
                "counterparty": counterparty,
                "confidence": confidence,
                "source_page": int(tx.get("source_page") or 1),
                "row_index": idx,
            }
        )

    return normalized
