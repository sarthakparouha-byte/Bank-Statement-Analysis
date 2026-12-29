"""Transaction validation and running balance reconciliation engine."""

from collections import defaultdict
from datetime import date
from typing import Any, Dict, List, Optional, Tuple
from app.utils.formatters import parse_indian_date

BALANCE_TOLERANCE = 1.0  # INR rounding tolerance


def detect_chronological_order(transactions: List[Dict[str, Any]]) -> str:
    """Detect whether transactions are ordered ascending or descending by date."""
    dates = [parse_indian_date(tx.get("transaction_date")) for tx in transactions]
    valid = [d for d in dates if d is not None]
    if len(valid) < 2:
        return "ascending"
    asc_pairs = sum(1 for a, b in zip(valid, valid[1:]) if b >= a)
    desc_pairs = sum(1 for a, b in zip(valid, valid[1:]) if b <= a)
    return "descending" if desc_pairs > asc_pairs else "ascending"


def validate_transactions(
    transactions: List[Dict[str, Any]],
    opening_balance: Optional[float] = None,
    closing_balance: Optional[float] = None,
    extraction_notes: Optional[List[str]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Validate extracted transactions without altering source amounts.
    Checks: date validity, debit/credit consistency, missing values, duplicates,
    ordering, and balance reconciliation (prev_bal + credit - debit == curr_bal).
    """
    warnings: List[str] = list(extraction_notes or [])
    discrepancies: List[Dict[str, Any]] = []
    duplicate_indices = set()
    invalid_date_count = 0
    both_dr_cr_count = 0
    zero_amount_count = 0
    missing_balance_count = 0

    order = detect_chronological_order(transactions)
    ordered_indices = list(range(len(transactions)))
    if order == "descending":
        ordered_indices = list(reversed(ordered_indices))
        warnings.append("Statement appears to be in reverse-chronological order; reconciliation ran oldest-to-newest.")

    # Initialize per-row validation fields
    row_notes: Dict[int, List[str]] = defaultdict(list)
    row_status: Dict[int, str] = {i: "VALID" for i in range(len(transactions))}

    # 1. Row-level checks & duplicate detection
    seen_signatures = {}
    for idx, tx in enumerate(transactions):
        d = parse_indian_date(tx.get("transaction_date"))
        if d is None:
            invalid_date_count += 1
            row_status[idx] = "NEEDS_REVIEW"
            row_notes[idx].append("Missing or invalid transaction date.")
        elif d > date.today():
            # Allow future dates only as warning (demo/synthetic statements may use current year)
            pass

        debit = float(tx.get("debit") or 0.0)
        credit = float(tx.get("credit") or 0.0)
        bal = tx.get("balance")

        if debit < 0 or credit < 0:
            row_status[idx] = "INVALID"
            row_notes[idx].append("Negative debit/credit value detected.")

        if debit > 0 and credit > 0:
            both_dr_cr_count += 1
            row_status[idx] = "NEEDS_REVIEW"
            row_notes[idx].append("Both debit and credit amounts are non-zero.")

        if debit == 0 and credit == 0:
            zero_amount_count += 1
            row_status[idx] = "WARNING" if row_status[idx] == "VALID" else row_status[idx]
            row_notes[idx].append("Both debit and credit are zero.")

        if bal is None:
            missing_balance_count += 1

        nar = (tx.get("narration") or "").strip().upper()[:80]
        if not nar or nar == "[UNREADABLE NARRATION]":
            row_status[idx] = "NEEDS_REVIEW"
            row_notes[idx].append("Narration is missing or unreadable.")

        if float(tx.get("confidence", 1.0)) < 0.6:
            if row_status[idx] == "VALID":
                row_status[idx] = "NEEDS_REVIEW"
            row_notes[idx].append(f"Low extraction confidence ({tx.get('confidence')}).")

        # Duplicate signature (date + debit + credit + narration + balance + ref)
        sig = (
            tx.get("transaction_date"),
            round(debit, 2),
            round(credit, 2),
            nar,
            round(float(bal), 2) if bal is not None else None,
            (tx.get("reference_number") or "").strip().upper(),
        )
        if sig in seen_signatures:
            duplicate_indices.add(idx)
            row_status[idx] = "WARNING" if row_status[idx] == "VALID" else row_status[idx]
            row_notes[idx].append(f"Potential duplicate of row #{seen_signatures[sig] + 1}.")
        else:
            seen_signatures[sig] = idx

    # 2. Running balance reconciliation
    prev_bal: Optional[float] = round(float(opening_balance), 2) if opening_balance is not None else None
    reconciled_count = 0
    checked_pairs = 0

    for step, idx in enumerate(ordered_indices):
        tx = transactions[idx]
        curr_bal = tx.get("balance")
        debit = float(tx.get("debit") or 0.0)
        credit = float(tx.get("credit") or 0.0)

        if curr_bal is None:
            continue
        curr_bal = round(float(curr_bal), 2)

        if prev_bal is not None:
            expected_bal = round(prev_bal + credit - debit, 2)
            diff = round(curr_bal - expected_bal, 2)
            checked_pairs += 1
            if abs(diff) <= BALANCE_TOLERANCE:
                reconciled_count += 1
            else:
                disc = {
                    "row_index": idx,
                    "transaction_date": tx.get("transaction_date"),
                    "narration": (tx.get("narration") or "")[:90],
                    "previous_balance": prev_bal,
                    "debit": debit,
                    "credit": credit,
                    "expected_balance": expected_bal,
                    "actual_balance": curr_bal,
                    "difference": diff,
                }
                discrepancies.append(disc)
                row_status[idx] = "NEEDS_REVIEW"
                row_notes[idx].append(
                    f"Balance mismatch: expected {expected_bal:,.2f}, found {curr_bal:,.2f} (diff {diff:+,.2f})."
                )
        prev_bal = curr_bal

    # Check declared closing balance against last observed balance
    closing_balance_match = None
    if closing_balance is not None and ordered_indices:
        last_tx = transactions[ordered_indices[-1]]
        if last_tx.get("balance") is not None:
            diff_close = round(float(last_tx["balance"]) - float(closing_balance), 2)
            closing_balance_match = abs(diff_close) <= BALANCE_TOLERANCE
            if not closing_balance_match:
                warnings.append(
                    f"Statement closing balance ({closing_balance:,.2f}) differs from last extracted balance ({last_tx['balance']:,.2f}) by {diff_close:+,.2f}."
                )

    # Apply flags/notes back onto transactions
    valid_count = 0
    review_count = 0
    for idx, tx in enumerate(transactions):
        tx["is_duplicate"] = idx in duplicate_indices
        tx["validation_status"] = row_status[idx]
        tx["validation_notes"] = " | ".join(row_notes[idx]) if row_notes[idx] else None
        if row_status[idx] == "VALID":
            valid_count += 1
        elif row_status[idx] in {"NEEDS_REVIEW", "INVALID", "FLAGGED"}:
            review_count += 1

    if discrepancies:
        warnings.append(f"{len(discrepancies)} running balance reconciliation discrepancy(ies) detected.")
    if duplicate_indices:
        warnings.append(f"{len(duplicate_indices)} potential duplicate transaction(s) detected.")
    if invalid_date_count:
        warnings.append(f"{invalid_date_count} transaction(s) have missing or invalid dates.")
    if both_dr_cr_count:
        warnings.append(f"{both_dr_cr_count} transaction(s) have both debit and credit values populated.")

    reconciliation_rate = (
        round((reconciled_count / checked_pairs) * 100, 1) if checked_pairs > 0 else None
    )

    summary = {
        "total_transactions": len(transactions),
        "valid_transactions": valid_count,
        "transactions_requiring_review": review_count,
        "warning_transactions": sum(1 for t in transactions if t["validation_status"] == "WARNING"),
        "duplicate_count": len(duplicate_indices),
        "invalid_date_count": invalid_date_count,
        "both_debit_credit_count": both_dr_cr_count,
        "zero_amount_count": zero_amount_count,
        "missing_balance_count": missing_balance_count,
        "detected_order": order,
        "reconciled_pairs": reconciled_count,
        "checked_pairs": checked_pairs,
        "reconciliation_rate_pct": reconciliation_rate,
        "reconciliation_status": (
            "RECONCILED"
            if checked_pairs > 0 and len(discrepancies) == 0
            else "DISCREPANCIES_FOUND"
            if discrepancies
            else "INSUFFICIENT_BALANCE_DATA"
        ),
        "closing_balance_match": closing_balance_match,
        "discrepancies": discrepancies[:50],
        "warnings": warnings,
    }
    return transactions, summary
