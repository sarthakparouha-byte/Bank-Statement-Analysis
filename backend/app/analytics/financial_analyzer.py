"""Deterministic financial calculation engine for Bank Statement Analysis (BSA).

All metrics are computed strictly using Pandas/NumPy formulas — the LLM never
calculates or overrides these figures.

Key Formulas:
- Net Cash Flow = Total Credits - Total Debits
- Cash Withdrawal Ratio (%) = (Cash Withdrawals / Total Debits) * 100
- Average Monthly Credits = Sum of credits over complete/observed months / Observed month count
  (partial-month coverage is explicitly documented in methodology notes)
- Balance Volatility (CV) = Std Dev of Balance / |Mean Balance|
- Average Daily Balance (ADB) = Mean of end-of-day balances across calendar days
  (computed only when sufficient dated balance observations exist)
"""

from collections import defaultdict
from datetime import date, timedelta
import re
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
from app.services.categorizer import detect_return_failure
from app.utils.formatters import parse_indian_date

INCOME_CATEGORIES = {"SALARY", "BUSINESS_INCOME", "RENTAL_INCOME", "PENSION", "OTHER_REGULAR_INCOME"}
EMI_CATEGORIES = {"HOME_LOAN_EMI", "PERSONAL_LOAN_EMI", "VEHICLE_LOAN_EMI", "OTHER_LOAN_EMI"}
LOAN_KEYWORDS_RE = re.compile(
    r"\b(EMI|ECS|NACH|ACH|LOAN|HDFC\s*LOAN|ICICI\s*LOAN|SBI\s*LOAN|AXIS\s*LOAN|"
    r"BAJAJ\s*FIN|TATA\s*CAP|AAVAS|LIC\s*HFL|PNB\s*HOUSING|HOME\s*LOAN|"
    r"PERSONAL\s*LOAN|CAR\s*LOAN|VEHICLE\s*LOAN|AUTO\s*LOAN|NBFC|FINCORP|HOUSING\s*FIN)\b",
    re.IGNORECASE,
)


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _month_label(ym: str) -> str:
    y, m = ym.split("-")
    names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{names[int(m)]} {y}"


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def _tx_ref_obj(tx: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": tx.get("id"),
        "date": tx.get("transaction_date"),
        "narration": (tx.get("narration") or "")[:120],
        "reference_number": tx.get("reference_number"),
        "debit": round(float(tx.get("debit") or 0.0), 2),
        "credit": round(float(tx.get("credit") or 0.0), 2),
        "balance": round(float(tx["balance"]), 2) if tx.get("balance") is not None else None,
        "category": tx.get("category"),
    }


def _safe_float(val, default=0.0) -> float:
    try:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return default
        return round(float(val), 2)
    except (TypeError, ValueError):
        return default


def _compute_monthly_breakdown(df: pd.DataFrame, statement_start: Optional[date], statement_end: Optional[date]):
    """Build monthly cash flow records and report partial-month coverage."""
    dated = df[df["dt"].notna()].copy()
    if dated.empty:
        return [], {"observed_months": 0, "complete_months": 0, "partial_months": [], "methodology": "No dated transactions available."}

    dated["ym"] = dated["dt"].apply(_month_key)
    months_sorted = sorted(dated["ym"].unique())
    monthly_records = []
    partial_months = []

    for ym in months_sorted:
        year, month = int(ym[:4]), int(ym[5:7])
        dim = _days_in_month(year, month)
        m_df = dated[dated["ym"] == ym]
        m_credits = float(m_df["credit"].sum())
        m_debits = float(m_df["debit"].sum())
        m_net = m_credits - m_debits

        # Coverage check
        first_tx_day = min(m_df["dt"]).day
        last_tx_day = max(m_df["dt"]).day
        cov_start = statement_start if (statement_start and statement_start.year == year and statement_start.month == month) else date(year, month, first_tx_day)
        cov_end = statement_end if (statement_end and statement_end.year == year and statement_end.month == month) else date(year, month, last_tx_day)
        covered_days = max(1, (cov_end - cov_start).days + 1)
        is_partial = (ym == months_sorted[0] and cov_start.day > 5) or (ym == months_sorted[-1] and cov_end.day < dim - 4)
        if is_partial:
            partial_months.append(ym)

        # Opening & closing balances for month
        bal_rows = m_df[m_df["balance"].notna()]
        if not bal_rows.empty:
            first_row = bal_rows.iloc[0]
            opening_bal = float(first_row["balance"]) - float(first_row["credit"]) + float(first_row["debit"])
            closing_bal = float(bal_rows.iloc[-1]["balance"])
            avg_bal = float(bal_rows["balance"].mean())
            min_bal = float(bal_rows["balance"].min())
            max_bal = float(bal_rows["balance"].max())
        else:
            opening_bal = closing_bal = avg_bal = min_bal = max_bal = None

        genuine_income = float(m_df[m_df["category"].isin(INCOME_CATEGORIES)]["credit"].sum())
        internal_in = float(m_df[m_df["category"] == "INTERNAL_TRANSFER"]["credit"].sum())

        monthly_records.append(
            {
                "month": ym,
                "label": _month_label(ym),
                "opening_balance": _safe_float(opening_bal, None),
                "total_credits": round(m_credits, 2),
                "total_debits": round(m_debits, 2),
                "closing_balance": _safe_float(closing_bal, None),
                "net_cash_flow": round(m_net, 2),
                "genuine_income": round(genuine_income, 2),
                "internal_transfers_in": round(internal_in, 2),
                "avg_balance": _safe_float(avg_bal, None),
                "min_balance": _safe_float(min_bal, None),
                "max_balance": _safe_float(max_bal, None),
                "transaction_count": int(len(m_df)),
                "covered_days": covered_days,
                "days_in_month": dim,
                "is_partial_month": is_partial,
            }
        )

    complete_count = len(monthly_records) - len(partial_months)
    methodology = (
        f"Computed across {len(monthly_records)} observed month(s) "
        f"({complete_count} full, {len(partial_months)} partial). "
    )
    if complete_count >= 1 and partial_months:
        methodology += "Monthly averages exclude partial edge months to avoid understating run-rate cash flows."
    else:
        methodology += "Monthly averages reflect the observed month span."

    return monthly_records, {
        "observed_months": len(monthly_records),
        "complete_months": complete_count,
        "partial_months": partial_months,
        "methodology": methodology,
    }


def _compute_income_analysis(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Group credits by category and detect recurring external income streams."""
    credits = [t for t in transactions if float(t.get("credit") or 0.0) > 0]
    category_totals: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"amount": 0.0, "count": 0, "transactions": []})

    for tx in credits:
        cat = tx.get("category") or "UNCLASSIFIED_CREDIT"
        amt = float(tx.get("credit") or 0.0)
        category_totals[cat]["amount"] += amt
        category_totals[cat]["count"] += 1
        if len(category_totals[cat]["transactions"]) < 15:
            category_totals[cat]["transactions"].append(_tx_ref_obj(tx))

    breakdown = [
        {
            "category": cat,
            "total_amount": round(info["amount"], 2),
            "count": info["count"],
            "is_genuine_income": cat in INCOME_CATEGORIES,
            "is_internal_transfer": cat == "INTERNAL_TRANSFER",
        }
        for cat, info in sorted(category_totals.items(), key=lambda x: x[1]["amount"], reverse=True)
    ]

    # Detect recurring income streams (exclude INTERNAL_TRANSFER, REFUND, CASH_DEPOSIT)
    groups = defaultdict(list)
    for tx in credits:
        cat = tx.get("category") or "UNCLASSIFIED_CREDIT"
        if cat in {"INTERNAL_TRANSFER", "REFUND"}:
            continue
        cp = (tx.get("counterparty") or "").strip().upper()
        key_name = cp if len(cp) >= 3 else (tx.get("narration") or "")[:30].upper()
        if not key_name:
            continue
        groups[(cat, key_name)].append(tx)

    recurring_sources = []
    for (cat, cp_key), items in groups.items():
        if len(items) < 2 and cat != "SALARY":
            continue
        dates = sorted([d for d in (parse_indian_date(i.get("transaction_date")) for i in items) if d])
        amounts = [float(i.get("credit") or 0.0) for i in items]
        avg_amt = float(np.mean(amounts))
        std_amt = float(np.std(amounts)) if len(amounts) > 1 else 0.0
        cv = (std_amt / avg_amt) if avg_amt > 0 else 1.0

        # Infer frequency from average gap between occurrences
        freq = "Irregular"
        if len(dates) >= 2:
            gaps = [(b - a).days for a, b in zip(dates, dates[1:]) if (b - a).days > 0]
            if gaps:
                avg_gap = float(np.mean(gaps))
                if 24 <= avg_gap <= 36:
                    freq = "Monthly"
                elif 12 <= avg_gap <= 18:
                    freq = "Fortnightly"
                elif 5 <= avg_gap <= 9:
                    freq = "Weekly"
                elif 80 <= avg_gap <= 100:
                    freq = "Quarterly"
                else:
                    freq = "Irregular"
        elif cat == "SALARY":
            freq = "Single Observation"

        months = {(d.year, d.month) for d in dates}
        if cat == "SALARY" and len(items) >= 2 and cv <= 0.15:
            conf = "High"
        elif freq == "Monthly" and cv <= 0.25 and len(months) >= 2:
            conf = "High"
        elif len(items) >= 2 and cv <= 0.35:
            conf = "Medium"
        else:
            conf = "Low"

        recurring_sources.append(
            {
                "source": cp_key.title(),
                "category": cat,
                "average_amount": round(avg_amt, 2),
                "total_amount": round(sum(amounts), 2),
                "occurrence_count": len(items),
                "frequency": freq,
                "first_observed_date": dates[0].isoformat() if dates else None,
                "last_observed_date": dates[-1].isoformat() if dates else None,
                "amount_cv": round(cv, 3),
                "confidence": conf,
                "supporting_transactions": [_tx_ref_obj(i) for i in items[:12]],
            }
        )

    recurring_sources.sort(key=lambda x: x["total_amount"], reverse=True)

    genuine_total = sum(float(t.get("credit") or 0.0) for t in credits if t.get("category") in INCOME_CATEGORIES)
    internal_total = sum(float(t.get("credit") or 0.0) for t in credits if t.get("category") == "INTERNAL_TRANSFER")
    cash_dep_total = sum(float(t.get("credit") or 0.0) for t in credits if t.get("category") == "CASH_DEPOSIT")
    unclassified_total = sum(float(t.get("credit") or 0.0) for t in credits if t.get("category") == "UNCLASSIFIED_CREDIT")

    # Income concentration: largest single source share of total external credits
    ext_credits = [t for t in credits if t.get("category") not in {"INTERNAL_TRANSFER", "REFUND"}]
    ext_total = sum(float(t.get("credit") or 0.0) for t in ext_credits)
    source_totals = defaultdict(float)
    for t in ext_credits:
        s = (t.get("counterparty") or (t.get("narration") or "Unknown")[:25]).strip().title()
        source_totals[s] += float(t.get("credit") or 0.0)
    top_source_share = 0.0
    top_source_name = None
    if ext_total > 0 and source_totals:
        top_source_name, top_amt = max(source_totals.items(), key=lambda x: x[1])
        top_source_share = round((top_amt / ext_total) * 100, 1)

    # Income regularity score (0-100) based on monthly genuine income CV
    return {
        "total_credits": round(sum(float(t.get("credit") or 0.0) for t in credits), 2),
        "genuine_income_total": round(genuine_total, 2),
        "internal_transfers_excluded": round(internal_total, 2),
        "cash_deposits_total": round(cash_dep_total, 2),
        "unclassified_credits_total": round(unclassified_total, 2),
        "category_breakdown": breakdown,
        "recurring_sources": recurring_sources,
        "top_source_name": top_source_name,
        "top_source_concentration_pct": top_source_share,
    }


def _compute_expenditure_analysis(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    debits = [t for t in transactions if float(t.get("debit") or 0.0) > 0]
    total_debits = sum(float(t.get("debit") or 0.0) for t in debits)
    cat_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"amount": 0.0, "count": 0})

    for tx in debits:
        cat = tx.get("category") or "OTHER_EXPENSE"
        amt = float(tx.get("debit") or 0.0)
        cat_map[cat]["amount"] += amt
        cat_map[cat]["count"] += 1

    breakdown = [
        {
            "category": cat,
            "total_amount": round(info["amount"], 2),
            "count": info["count"],
            "share_pct": round((info["amount"] / total_debits) * 100, 1) if total_debits > 0 else 0.0,
        }
        for cat, info in sorted(cat_map.items(), key=lambda x: x[1]["amount"], reverse=True)
    ]

    cash_total = cat_map["CASH_WITHDRAWAL"]["amount"]
    cash_ratio = round((cash_total / total_debits) * 100, 2) if total_debits > 0 else 0.0

    return {
        "total_debits": round(total_debits, 2),
        "cash_withdrawal_total": round(cash_total, 2),
        "cash_withdrawal_ratio_pct": cash_ratio,
        "category_breakdown": breakdown,
    }


def _compute_emi_analysis(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Identify confirmed loan EMIs and potential recurring EMI-like obligations."""
    NON_LOAN_CATEGORIES = {
        "RETURN_FAILURE",
        "INTERNAL_TRANSFER",
        "CASH_WITHDRAWAL",
        "BANK_CHARGES",
        "INVESTMENTS",
        "RENT",
        "UTILITIES",
        "INSURANCE",
        "EDUCATION",
        "CREDIT_CARD_PAYMENT",
    }
    debits = [
        t for t in transactions
        if float(t.get("debit") or 0.0) > 0 and t.get("category") not in NON_LOAN_CATEGORIES
    ]
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for tx in debits:
        nar = (tx.get("narration") or "").upper()
        cat = tx.get("category") or ""
        cp = (tx.get("counterparty") or "").strip().upper()
        is_emi_cat = cat in EMI_CATEGORIES
        has_kw = bool(LOAN_KEYWORDS_RE.search(nar))
        amt = float(tx.get("debit") or 0.0)

        # Group by counterparty (or truncated narration) for recurring pattern detection
        if is_emi_cat or has_kw or amt >= 1500:
            key = cp if len(cp) >= 3 else re.sub(r"\d+", "", nar)[:28].strip()
            if key:
                groups[key].append(tx)

    obligations = []
    confirmed_monthly_total = 0.0
    potential_monthly_total = 0.0

    for key, items in groups.items():
        has_emi_cat = any(i.get("category") in EMI_CATEGORIES for i in items)
        has_kw = any(LOAN_KEYWORDS_RE.search(i.get("narration") or "") for i in items)
        dates = sorted([d for d in (parse_indian_date(i.get("transaction_date")) for i in items) if d])
        amounts = [float(i.get("debit") or 0.0) for i in items]
        avg_amt = float(np.mean(amounts))
        std_amt = float(np.std(amounts)) if len(amounts) > 1 else 0.0
        cv = (std_amt / avg_amt) if avg_amt > 0 else 1.0
        months = {(d.year, d.month) for d in dates}

        # Check day-of-month clustering (typical EMIs hit within +/- 4 days each month)
        days_of_month = [d.day for d in dates]
        dom_spread = (max(days_of_month) - min(days_of_month)) if len(days_of_month) >= 2 else 0
        is_recurring_monthly = len(months) >= 2 and cv <= 0.12 and (dom_spread <= 6 or dom_spread >= 24)

        if not (has_emi_cat or has_kw or is_recurring_monthly):
            continue

        # Skip pure rent/utilities/insurance/SIP unless explicitly tagged as EMI
        if not has_emi_cat and not has_kw:
            non_loan_cats = {"RENT", "UTILITIES", "INSURANCE", "INVESTMENTS", "EDUCATION", "CREDIT_CARD_PAYMENT"}
            if any(i.get("category") in non_loan_cats for i in items):
                continue

        # Infer frequency
        freq = "Single Payment"
        if len(dates) >= 2:
            gaps = [(b - a).days for a, b in zip(dates, dates[1:]) if (b - a).days > 0]
            if gaps:
                avg_gap = float(np.mean(gaps))
                if 24 <= avg_gap <= 36:
                    freq = "Monthly"
                elif 12 <= avg_gap <= 18:
                    freq = "Fortnightly"
                elif 80 <= avg_gap <= 100:
                    freq = "Quarterly"
                else:
                    freq = "Irregular"

        # Distinguish confirmed loan obligation vs potential EMI-like payment
        if has_emi_cat and (len(months) >= 2 or cv <= 0.08):
            status = "CONFIRMED_LOAN_OBLIGATION"
            confidence = "High" if len(months) >= 2 and cv <= 0.08 else "Medium"
            confirmed_monthly_total += avg_amt
        elif has_kw and len(months) >= 2 and cv <= 0.15:
            status = "CONFIRMED_LOAN_OBLIGATION"
            confidence = "High"
            confirmed_monthly_total += avg_amt
        elif has_emi_cat or has_kw:
            status = "POTENTIAL_EMI"
            confidence = "Medium"
            potential_monthly_total += avg_amt
        else:
            status = "POTENTIAL_EMI"
            confidence = "Low"
            potential_monthly_total += avg_amt

        obligations.append(
            {
                "institution": key.title(),
                "status": status,
                "category": items[0].get("category"),
                "monthly_amount": round(avg_amt, 2),
                "total_observed_paid": round(sum(amounts), 2),
                "payment_frequency": freq,
                "observed_payments": len(items),
                "last_payment_date": dates[-1].isoformat() if dates else None,
                "amount_consistency_cv": round(cv, 3),
                "confidence": confidence,
                "supporting_transactions": [_tx_ref_obj(i) for i in items[:12]],
            }
        )

    obligations.sort(key=lambda x: (0 if x["status"] == "CONFIRMED_LOAN_OBLIGATION" else 1, -x["monthly_amount"]))

    return {
        "confirmed_monthly_emi": round(confirmed_monthly_total, 2),
        "potential_monthly_emi": round(potential_monthly_total, 2),
        "total_identified_emi": round(confirmed_monthly_total + potential_monthly_total, 2),
        "confirmed_count": sum(1 for o in obligations if o["status"] == "CONFIRMED_LOAN_OBLIGATION"),
        "potential_count": sum(1 for o in obligations if o["status"] == "POTENTIAL_EMI"),
        "obligations": obligations,
    }


def _compute_return_analysis(transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Detect bounces/ECS/NACH returns without double-counting associated return charges."""
    failure_events = []
    charge_events = []

    for tx in transactions:
        cat = tx.get("category") or ""
        nar = tx.get("narration") or ""
        label = detect_return_failure(nar)
        if not label and cat != "RETURN_FAILURE":
            continue

        is_charge = (
            cat == "BANK_CHARGES"
            or bool(re.search(r"(CH(?:A?R)?G(?:ES)?|FEE|PENAL)", nar, re.IGNORECASE))
        )
        amt = float(tx.get("debit") or 0.0) or float(tx.get("credit") or 0.0)
        entry = {
            "date": tx.get("transaction_date"),
            "amount": round(amt, 2),
            "narration": nar[:180],
            "failure_type": label or tx.get("sub_category") or "Payment Return",
            "is_charge": is_charge,
            "confidence": "High" if label else "Medium",
            "supporting_transaction": _tx_ref_obj(tx),
        }
        if is_charge:
            charge_events.append(entry)
        else:
            failure_events.append(entry)

    # Deduplicate charges that correspond to a same-day/adjacent-day failure event so we don't double-count
    linked_charge_count = 0
    standalone_charges = []
    failure_dates = [parse_indian_date(e["date"]) for e in failure_events if e["date"]]
    for chg in charge_events:
        cd = parse_indian_date(chg["date"])
        matched = False
        if cd:
            for fd in failure_dates:
                if abs((cd - fd).days) <= 3:
                    matched = True
                    break
        if matched:
            linked_charge_count += 1
        else:
            standalone_charges.append(chg)

    all_display = failure_events + charge_events
    all_display.sort(key=lambda x: x["date"] or "")

    distinct_return_instances = len(failure_events) + len(standalone_charges)

    return {
        "distinct_return_instances": distinct_return_instances,
        "failed_payment_count": len(failure_events),
        "return_charge_count": len(charge_events),
        "linked_charges_deduplicated": linked_charge_count,
        "total_return_charges_amount": round(sum(c["amount"] for c in charge_events), 2),
        "events": all_display,
    }


def _compute_balance_and_behaviour(df: pd.DataFrame, transactions: List[Dict[str, Any]], emi_info: Dict[str, Any]) -> Dict[str, Any]:
    bal_df = df[df["balance"].notna()].copy()
    if bal_df.empty:
        return {
            "average_daily_balance": None,
            "adb_methodology": "Insufficient balance column data to compute average daily balance.",
            "min_balance": None,
            "max_balance": None,
            "balance_volatility_cv": None,
            "low_balance_occurrences": [],
            "insufficient_for_emi_periods": [],
            "significant_withdrawals": [],
            "unusually_large_credits": [],
            "frequent_cash_deposits": [],
            "high_value_transfers": [],
        }

    balances = bal_df["balance"].astype(float)
    min_bal = float(balances.min())
    max_bal = float(balances.max())
    mean_bal = float(balances.mean())
    std_bal = float(balances.std()) if len(balances) > 1 else 0.0
    cv = round(std_bal / abs(mean_bal), 3) if abs(mean_bal) > 1e-6 else None

    # Average Daily Balance (only if we have dated balance observations across >= 2 distinct dates)
    dated_bal = bal_df[bal_df["dt"].notna()].copy()
    adb = None
    adb_methodology = "Insufficient dated balance records for daily interpolation."
    if len(dated_bal) >= 2 and dated_bal["dt"].nunique() >= 2:
        eod = dated_bal.groupby("dt")["balance"].last().sort_index()
        full_range = pd.date_range(start=eod.index.min(), end=eod.index.max(), freq="D")
        eod_series = eod.copy()
        eod_series.index = pd.to_datetime(eod_series.index)
        daily_bal = eod_series.reindex(full_range).ffill()
        adb = round(float(daily_bal.mean()), 2)
        adb_methodology = f"End-of-day balance forward-filled across {len(daily_bal)} calendar days ({eod.index.min()} to {eod.index.max()})."

    # Low balance occurrences (balance < 5000 INR)
    LOW_BAL_THRESHOLD = 5000.0
    low_bal_rows = []
    for _, row in bal_df[bal_df["balance"] < LOW_BAL_THRESHOLD].head(25).iterrows():
        low_bal_rows.append(
            {
                "date": row["transaction_date"],
                "balance": round(float(row["balance"]), 2),
                "narration": (row["narration"] or "")[:100],
            }
        )

    # Periods where balance was insufficient to cover largest monthly EMI
    max_emi = max((o["monthly_amount"] for o in emi_info.get("obligations", [])), default=0.0)
    insuff_emi = []
    if max_emi > 0:
        for _, row in bal_df[bal_df["balance"] < max_emi].head(15).iterrows():
            insuff_emi.append(
                {
                    "date": row["transaction_date"],
                    "balance": round(float(row["balance"]), 2),
                    "required_emi_benchmark": round(max_emi, 2),
                    "narration": (row["narration"] or "")[:100],
                }
            )

    # Outlier detection (significant withdrawals & unusually large credits)
    debits = df[df["debit"] > 0]["debit"].astype(float)
    credits = df[df["credit"] > 0]["credit"].astype(float)
    dr_thresh = max(25000.0, float(debits.mean() + 2 * debits.std())) if len(debits) >= 3 else 50000.0
    cr_thresh = max(50000.0, float(credits.mean() + 2 * credits.std())) if len(credits) >= 3 else 100000.0

    sig_withdrawals = [_tx_ref_obj(t) for t in transactions if float(t.get("debit") or 0) >= dr_thresh][:15]
    large_credits = [_tx_ref_obj(t) for t in transactions if float(t.get("credit") or 0) >= cr_thresh][:15]
    cash_deposits = [_tx_ref_obj(t) for t in transactions if t.get("category") == "CASH_DEPOSIT"][:20]
    high_transfers = [
        _tx_ref_obj(t)
        for t in transactions
        if t.get("category") == "INTERNAL_TRANSFER" and max(float(t.get("debit") or 0), float(t.get("credit") or 0)) >= 25000
    ][:15]

    return {
        "average_daily_balance": adb,
        "adb_methodology": adb_methodology,
        "min_balance": round(min_bal, 2),
        "max_balance": round(max_bal, 2),
        "mean_transaction_balance": round(mean_bal, 2),
        "balance_volatility_cv": cv,
        "low_balance_threshold": LOW_BAL_THRESHOLD,
        "low_balance_count": int((bal_df["balance"] < LOW_BAL_THRESHOLD).sum()),
        "low_balance_occurrences": low_bal_rows,
        "insufficient_for_emi_count": int((bal_df["balance"] < max_emi).sum()) if max_emi > 0 else 0,
        "insufficient_for_emi_periods": insuff_emi,
        "significant_withdrawals": sig_withdrawals,
        "unusually_large_credits": large_credits,
        "frequent_cash_deposits": cash_deposits,
        "high_value_transfers": high_transfers,
    }


def _compute_risk_indicators(
    monthly: List[Dict[str, Any]],
    income_info: Dict[str, Any],
    exp_info: Dict[str, Any],
    emi_info: Dict[str, Any],
    return_info: Dict[str, Any],
    behaviour: Dict[str, Any],
    income_regularity_score: Optional[float],
) -> List[Dict[str, Any]]:
    """Generate explainable, evidence-linked indicators for analyst review (never auto-reject)."""
    indicators = []

    if return_info["distinct_return_instances"] > 0:
        sev = "High" if return_info["distinct_return_instances"] >= 3 else "Medium"
        indicators.append(
            {
                "code": "PAYMENT_RETURNS",
                "title": "Payment Failures / Returns Observed",
                "severity": sev,
                "explanation": (
                    f"{return_info['distinct_return_instances']} distinct cheque/ECS/NACH return instance(s) "
                    f"detected ({return_info['failed_payment_count']} failed payment(s), "
                    f"{return_info['return_charge_count']} return charge debit(s)). Verify reasons with customer."
                ),
                "evidence_refs": [e["supporting_transaction"] for e in return_info["events"][:5]],
            }
        )

    if emi_info["confirmed_count"] >= 3:
        indicators.append(
            {
                "code": "MULTIPLE_EMIS",
                "title": "Multiple Recurring EMI Obligations",
                "severity": "Medium",
                "explanation": (
                    f"{emi_info['confirmed_count']} confirmed loan obligations totalling ~Rs. "
                    f"{emi_info['confirmed_monthly_emi']:,.2f}/month detected. Cross-check against credit bureau report."
                ),
                "evidence_refs": [o["supporting_transactions"][0] for o in emi_info["obligations"][:5] if o["supporting_transactions"]],
            }
        )

    if exp_info["cash_withdrawal_ratio_pct"] >= 30.0:
        indicators.append(
            {
                "code": "HIGH_CASH_WITHDRAWALS",
                "title": "Elevated Cash Withdrawal Ratio",
                "severity": "High" if exp_info["cash_withdrawal_ratio_pct"] >= 50.0 else "Medium",
                "explanation": (
                    f"Cash withdrawals account for {exp_info['cash_withdrawal_ratio_pct']:.1f}% of total debits "
                    f"(Rs. {exp_info['cash_withdrawal_total']:,.2f}). Analyst may verify end-use of cash."
                ),
                "evidence_refs": [],
            }
        )

    if income_regularity_score is not None and income_regularity_score < 55.0 and len(monthly) >= 2:
        indicators.append(
            {
                "code": "IRREGULAR_INCOME",
                "title": "Irregular Monthly Income Pattern",
                "severity": "Medium",
                "explanation": (
                    f"Genuine income regularity score is {income_regularity_score:.0f}/100 across "
                    f"{len(monthly)} observed months. Verify income seasonality or business cyclicality."
                ),
                "evidence_refs": [],
            }
        )

    if behaviour.get("low_balance_count", 0) >= 3:
        indicators.append(
            {
                "code": "FREQUENT_LOW_BALANCE",
                "title": "Frequent Low-Balance Occurrences",
                "severity": "Medium",
                "explanation": (
                    f"Account balance dipped below Rs. {behaviour['low_balance_threshold']:,.0f} on "
                    f"{behaviour['low_balance_count']} transaction observation(s). Review liquidity cushion."
                ),
                "evidence_refs": [],
            }
        )

    if behaviour.get("unusually_large_credits"):
        indicators.append(
            {
                "code": "LARGE_CREDITS",
                "title": "Unusually Large Credits Detected",
                "severity": "Low",
                "explanation": (
                    f"{len(behaviour['unusually_large_credits'])} credit(s) significantly exceed typical deposit size. "
                    "Confirm source of funds (e.g., bonus, asset sale, loan disbursement, or self-transfer)."
                ),
                "evidence_refs": behaviour["unusually_large_credits"][:4],
            }
        )

    neg_months = [m["label"] for m in monthly if m["net_cash_flow"] < 0]
    if len(neg_months) >= max(2, len(monthly) // 2) and len(monthly) >= 2:
        indicators.append(
            {
                "code": "INCONSISTENT_CASH_FLOW",
                "title": "Negative Net Cash Flow Months",
                "severity": "Medium",
                "explanation": f"Outflows exceeded inflows in {len(neg_months)} of {len(monthly)} observed month(s): {', '.join(neg_months)}.",
                "evidence_refs": [],
            }
        )

    if income_info["top_source_concentration_pct"] >= 80.0 and income_info["top_source_name"]:
        indicators.append(
            {
                "code": "INCOME_CONCENTRATION",
                "title": "High Incoming Fund Concentration",
                "severity": "Low",
                "explanation": (
                    f"{income_info['top_source_concentration_pct']:.1f}% of external credits originate from "
                    f"'{income_info['top_source_name']}'. Normal for salaried applicants; verify stability if business-linked."
                ),
                "evidence_refs": [],
            }
        )

    if behaviour.get("insufficient_for_emi_count", 0) > 0:
        indicators.append(
            {
                "code": "EMI_LIQUIDITY_STRESS",
                "title": "Balance Below Largest Monthly EMI Benchmark",
                "severity": "Medium",
                "explanation": (
                    f"Balance fell below the largest observed recurring EMI amount on "
                    f"{behaviour['insufficient_for_emi_count']} observation(s)."
                ),
                "evidence_refs": [],
            }
        )

    return indicators


def analyze_statement(
    transactions: List[Dict[str, Any]],
    statement_start_date: Optional[date] = None,
    statement_end_date: Optional[date] = None,
    validation_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run full deterministic Bank Statement Analysis and return a JSON-serializable report dict."""
    if not transactions:
        return {
            "overview": {
                "total_credits": 0.0,
                "total_debits": 0.0,
                "net_cash_flow": 0.0,
                "average_monthly_credits": 0.0,
                "average_monthly_debits": 0.0,
                "average_monthly_closing_balance": None,
                "min_balance": None,
                "max_balance": None,
                "total_emi_obligations": 0.0,
                "total_cash_withdrawals": 0.0,
                "cash_withdrawal_ratio_pct": 0.0,
                "total_return_instances": 0,
                "income_regularity_score": None,
                "transaction_count": 0,
            },
            "coverage": {"observed_months": 0, "complete_months": 0, "partial_months": [], "methodology": "No transactions extracted."},
            "monthly_cash_flow": [],
            "income_analysis": {"total_credits": 0.0, "genuine_income_total": 0.0, "internal_transfers_excluded": 0.0, "cash_deposits_total": 0.0, "unclassified_credits_total": 0.0, "category_breakdown": [], "recurring_sources": [], "top_source_name": None, "top_source_concentration_pct": 0.0},
            "expenditure_analysis": {"total_debits": 0.0, "cash_withdrawal_total": 0.0, "cash_withdrawal_ratio_pct": 0.0, "category_breakdown": []},
            "emi_analysis": {"confirmed_monthly_emi": 0.0, "potential_monthly_emi": 0.0, "total_identified_emi": 0.0, "confirmed_count": 0, "potential_count": 0, "obligations": []},
            "return_analysis": {"distinct_return_instances": 0, "failed_payment_count": 0, "return_charge_count": 0, "linked_charges_deduplicated": 0, "total_return_charges_amount": 0.0, "events": []},
            "balance_behaviour": {},
            "risk_indicators": [],
            "validation_summary": validation_summary or {},
            "formulas": {},
        }

    df = pd.DataFrame(transactions)
    df["debit"] = pd.to_numeric(df["debit"], errors="coerce").fillna(0.0)
    df["credit"] = pd.to_numeric(df["credit"], errors="coerce").fillna(0.0)
    df["balance"] = pd.to_numeric(df["balance"], errors="coerce")
    df["dt"] = df["transaction_date"].apply(parse_indian_date)

    # Sort chronologically for monthly & balance calculations
    df_sorted = df.sort_values(by=["dt", "row_index"], ascending=[True, True], na_position="last").reset_index(drop=True)

    total_credits = round(float(df_sorted["credit"].sum()), 2)
    total_debits = round(float(df_sorted["debit"].sum()), 2)
    net_cash_flow = round(total_credits - total_debits, 2)

    monthly_records, coverage = _compute_monthly_breakdown(df_sorted, statement_start_date, statement_end_date)

    # Compute monthly averages responsibly (exclude partial months if >=1 full month exists)
    avg_basis = [m for m in monthly_records if not m["is_partial_month"]]
    if not avg_basis:
        avg_basis = monthly_records

    avg_monthly_credits = round(float(np.mean([m["total_credits"] for m in avg_basis])), 2) if avg_basis else 0.0
    avg_monthly_debits = round(float(np.mean([m["total_debits"] for m in avg_basis])), 2) if avg_basis else 0.0
    closing_bals = [m["closing_balance"] for m in avg_basis if m["closing_balance"] is not None]
    avg_closing_balance = round(float(np.mean(closing_bals)), 2) if closing_bals else None

    # Income regularity score (0..100) using monthly genuine income consistency
    monthly_genuine = [m["genuine_income"] for m in avg_basis]
    income_regularity_score = None
    if len(monthly_genuine) >= 2 and np.mean(monthly_genuine) > 0:
        cv_inc = float(np.std(monthly_genuine) / np.mean(monthly_genuine))
        income_regularity_score = round(max(0.0, min(100.0, (1.0 - min(cv_inc, 1.0)) * 100)), 1)
    elif len(monthly_genuine) == 1 and monthly_genuine[0] > 0:
        income_regularity_score = 70.0  # Single month insufficient to confirm multi-month stability

    income_info = _compute_income_analysis(transactions)
    exp_info = _compute_expenditure_analysis(transactions)
    emi_info = _compute_emi_analysis(transactions)
    return_info = _compute_return_analysis(transactions)
    behaviour = _compute_balance_and_behaviour(df_sorted, transactions, emi_info)
    risk_indicators = _compute_risk_indicators(
        monthly_records, income_info, exp_info, emi_info, return_info, behaviour, income_regularity_score
    )

    overview = {
        "total_credits": total_credits,
        "total_debits": total_debits,
        "net_cash_flow": net_cash_flow,
        "average_monthly_credits": avg_monthly_credits,
        "average_monthly_debits": avg_monthly_debits,
        "average_monthly_closing_balance": avg_closing_balance,
        "average_daily_balance": behaviour.get("average_daily_balance"),
        "min_balance": behaviour.get("min_balance"),
        "max_balance": behaviour.get("max_balance"),
        "total_emi_obligations": emi_info["total_identified_emi"],
        "confirmed_monthly_emi": emi_info["confirmed_monthly_emi"],
        "total_cash_withdrawals": exp_info["cash_withdrawal_total"],
        "cash_withdrawal_ratio_pct": exp_info["cash_withdrawal_ratio_pct"],
        "total_return_instances": return_info["distinct_return_instances"],
        "income_regularity_score": income_regularity_score,
        "transaction_count": len(transactions),
    }

    return {
        "overview": overview,
        "coverage": coverage,
        "monthly_cash_flow": monthly_records,
        "income_analysis": income_info,
        "expenditure_analysis": exp_info,
        "emi_analysis": emi_info,
        "return_analysis": return_info,
        "balance_behaviour": behaviour,
        "risk_indicators": risk_indicators,
        "validation_summary": validation_summary or {},
        "formulas": {
            "net_cash_flow": "Total Credits - Total Debits",
            "cash_withdrawal_ratio_pct": "(Cash Withdrawals / Total Debits) * 100",
            "average_monthly_credits": "Mean of monthly credits across full observed months (fallback to all observed months if only partial months exist)",
            "average_daily_balance": "Mean of end-of-day balances forward-filled across observed date span",
            "income_regularity_score": "max(0, min(100, (1 - min(CV_monthly_genuine_income, 1)) * 100))",
        },
    }
