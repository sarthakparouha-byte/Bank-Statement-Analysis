"""Multi-sheet Excel BSA report generator using OpenPyXL."""

from datetime import datetime
from io import BytesIO
from typing import Any, Dict, List
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

NAVY_FILL = PatternFill("solid", fgColor="0F294A")
BLUE_FILL = PatternFill("solid", fgColor="1D4ED8")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(bold=True, color="0F294A", size=13)
BOLD_FONT = Font(bold=True, size=10)
THIN = Side(border_style="thin", color="CBD5E1")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
INR_FORMAT = '#,##0.00'


def _style_header(ws, row_idx: int, col_count: int, fill=NAVY_FILL):
    for c in range(1, col_count + 1):
        cell = ws.cell(row=row_idx, column=c)
        cell.fill = fill
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[row_idx].height = 24


def _autofit(ws, max_width=52):
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        longest = 10
        for cell in col:
            val = "" if cell.value is None else str(cell.value)
            longest = max(longest, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = longest


def _apply_table_borders(ws, start_row: int, end_row: int, col_count: int, numeric_cols=None):
    numeric_cols = set(numeric_cols or [])
    for r in range(start_row, end_row + 1):
        fill = ZEBRA_FILL if (r - start_row) % 2 == 1 else None
        for c in range(1, col_count + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = BORDER
            if fill:
                cell.fill = fill
            if c in numeric_cols and isinstance(cell.value, (int, float)):
                cell.number_format = INR_FORMAT
                cell.alignment = Alignment(horizontal="right")
            else:
                cell.alignment = Alignment(vertical="center", wrap_text=True)


def generate_excel_report(statement: Dict[str, Any], analysis: Dict[str, Any], transactions: List[Dict[str, Any]]) -> BytesIO:
    wb = openpyxl.Workbook()

    # 1. Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum["A1"] = "AAVAS FINANCIERS LIMITED — BANK STATEMENT ANALYSIS REPORT"
    ws_sum["A1"].font = TITLE_FONT
    ws_sum["A2"] = f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M IST')}"
    ws_sum.merge_cells("A1:D1")
    ws_sum.merge_cells("A2:D2")

    rows = [
        ("Field", "Value", "Metric", "Value"),
        ("Customer Reference", statement.get("customer_reference"), "Total Credits (INR)", analysis.get("overview", {}).get("total_credits", 0)),
        ("Application Reference", statement.get("application_reference"), "Total Debits (INR)", analysis.get("overview", {}).get("total_debits", 0)),
        ("Account Holder", statement.get("account_holder_name") or statement.get("customer_name"), "Net Cash Flow (INR)", analysis.get("overview", {}).get("net_cash_flow", 0)),
        ("Bank Name", statement.get("bank_name"), "Avg Monthly Credits", analysis.get("overview", {}).get("average_monthly_credits", 0)),
        ("Masked Account No.", statement.get("masked_account_number"), "Avg Monthly Debits", analysis.get("overview", {}).get("average_monthly_debits", 0)),
        ("Account Type", statement.get("account_type"), "Avg Monthly Closing Bal", analysis.get("overview", {}).get("average_monthly_closing_balance")),
        ("IFSC Code", statement.get("ifsc_code"), "Min Balance", analysis.get("overview", {}).get("min_balance")),
        ("Statement Start", statement.get("statement_start_date"), "Max Balance", analysis.get("overview", {}).get("max_balance")),
        ("Statement End", statement.get("statement_end_date"), "Identified Monthly EMI", analysis.get("overview", {}).get("total_emi_obligations", 0)),
        ("Processing Status", statement.get("processing_status"), "Cash Withdrawals", analysis.get("overview", {}).get("total_cash_withdrawals", 0)),
        ("Transaction Count", len(transactions), "Cash Withdrawal Ratio (%)", analysis.get("overview", {}).get("cash_withdrawal_ratio_pct", 0)),
        ("OCR Used", "Yes" if statement.get("is_ocr_used") else "No", "Payment Returns", analysis.get("overview", {}).get("total_return_instances", 0)),
    ]
    start_r = 4
    for i, rdata in enumerate(rows):
        ws_sum.append(list(rdata))
    _style_header(ws_sum, start_r, 4, NAVY_FILL)
    _apply_table_borders(ws_sum, start_r + 1, start_r + len(rows) - 1, 4, numeric_cols=[4])

    llm_obs = analysis.get("llm_observations") or {}
    ws_sum.append([])
    obs_start = ws_sum.max_row + 1
    ws_sum.cell(obs_start, 1, "AI-Assisted Summary").font = BOLD_FONT
    ws_sum.cell(obs_start, 2, f"Status: {analysis.get('llm_status', 'UNAVAILABLE')} ({analysis.get('llm_model', '')})")
    ws_sum.cell(obs_start + 1, 1, llm_obs.get("financial_summary") or "Not available.")
    ws_sum.merge_cells(start_row=obs_start + 1, start_column=1, end_row=obs_start + 1, end_column=4)
    ws_sum.cell(obs_start + 1, 1).alignment = Alignment(wrap_text=True, vertical="top")
    ws_sum.row_dimensions[obs_start + 1].height = 48
    ws_sum.freeze_panes = "A5"
    _autofit(ws_sum)

    # 2. Monthly Analysis
    ws_m = wb.create_sheet("Monthly Analysis")
    headers = ["Month", "Opening Balance", "Total Credits", "Total Debits", "Closing Balance", "Net Cash Flow", "Genuine Income", "Internal Transfers In", "Txns", "Partial Month?"]
    ws_m.append(headers)
    _style_header(ws_m, 1, len(headers), BLUE_FILL)
    for m in analysis.get("monthly_cash_flow", []):
        ws_m.append([
            m.get("label"), m.get("opening_balance"), m.get("total_credits"), m.get("total_debits"),
            m.get("closing_balance"), m.get("net_cash_flow"), m.get("genuine_income"),
            m.get("internal_transfers_in"), m.get("transaction_count"),
            "Yes" if m.get("is_partial_month") else "No",
        ])
    if ws_m.max_row >= 2:
        _apply_table_borders(ws_m, 2, ws_m.max_row, len(headers), numeric_cols=[2, 3, 4, 5, 6, 7, 8])
    ws_m.freeze_panes = "A2"
    _autofit(ws_m)

    # 3. Transactions
    ws_t = wb.create_sheet("Transactions")
    t_headers = ["Date", "Value Date", "Narration", "Reference No", "Debit", "Credit", "Balance", "Type", "Category", "Sub-Category", "Counterparty", "Confidence", "Page", "Validation Status", "Edited?", "Flagged?"]
    ws_t.append(t_headers)
    _style_header(ws_t, 1, len(t_headers), NAVY_FILL)
    for tx in transactions:
        ws_t.append([
            tx.get("transaction_date"), tx.get("value_date"), tx.get("narration"), tx.get("reference_number"),
            tx.get("debit", 0), tx.get("credit", 0), tx.get("balance"), tx.get("transaction_type"),
            tx.get("category"), tx.get("sub_category"), tx.get("counterparty"), tx.get("confidence"),
            tx.get("source_page"), tx.get("validation_status"),
            "Yes" if tx.get("is_edited") else "No",
            "Yes" if tx.get("is_flagged") else "No",
        ])
    if ws_t.max_row >= 2:
        _apply_table_borders(ws_t, 2, ws_t.max_row, len(t_headers), numeric_cols=[5, 6, 7])
    ws_t.freeze_panes = "A2"
    _autofit(ws_t)

    # 4. Income
    ws_i = wb.create_sheet("Income")
    i_headers = ["Source / Counterparty", "Category", "Avg Amount", "Total Amount", "Occurrences", "Frequency", "First Date", "Last Date", "Confidence"]
    ws_i.append(i_headers)
    _style_header(ws_i, 1, len(i_headers), BLUE_FILL)
    for s in analysis.get("income_analysis", {}).get("recurring_sources", []):
        ws_i.append([
            s.get("source"), s.get("category"), s.get("average_amount"), s.get("total_amount"),
            s.get("occurrence_count"), s.get("frequency"), s.get("first_observed_date"),
            s.get("last_observed_date"), s.get("confidence"),
        ])
    if ws_i.max_row >= 2:
        _apply_table_borders(ws_i, 2, ws_i.max_row, len(i_headers), numeric_cols=[3, 4])
    ws_i.freeze_panes = "A2"
    _autofit(ws_i)

    # 5. Expenses
    ws_e = wb.create_sheet("Expenses")
    e_headers = ["Category", "Total Amount (INR)", "Transaction Count", "Share (%)"]
    ws_e.append(e_headers)
    _style_header(ws_e, 1, len(e_headers), NAVY_FILL)
    for item in analysis.get("expenditure_analysis", {}).get("category_breakdown", []):
        ws_e.append([item.get("category"), item.get("total_amount"), item.get("count"), item.get("share_pct")])
    if ws_e.max_row >= 2:
        _apply_table_borders(ws_e, 2, ws_e.max_row, len(e_headers), numeric_cols=[2, 4])
    ws_e.freeze_panes = "A2"
    _autofit(ws_e)

    # 6. EMI Analysis
    ws_emi = wb.create_sheet("EMI Analysis")
    emi_headers = ["Institution / Counterparty", "Status", "Category", "Monthly Amt (INR)", "Total Paid", "Frequency", "Observed Payments", "Last Payment Date", "Confidence"]
    ws_emi.append(emi_headers)
    _style_header(ws_emi, 1, len(emi_headers), BLUE_FILL)
    for o in analysis.get("emi_analysis", {}).get("obligations", []):
        ws_emi.append([
            o.get("institution"), o.get("status"), o.get("category"), o.get("monthly_amount"),
            o.get("total_observed_paid"), o.get("payment_frequency"), o.get("observed_payments"),
            o.get("last_payment_date"), o.get("confidence"),
        ])
    if ws_emi.max_row >= 2:
        _apply_table_borders(ws_emi, 2, ws_emi.max_row, len(emi_headers), numeric_cols=[4, 5])
    ws_emi.freeze_panes = "A2"
    _autofit(ws_emi)

    # 7. Payment Returns
    ws_r = wb.create_sheet("Payment Returns")
    r_headers = ["Date", "Amount (INR)", "Failure Type", "Is Return Charge?", "Confidence", "Narration"]
    ws_r.append(r_headers)
    _style_header(ws_r, 1, len(r_headers), PatternFill("solid", fgColor="B91C1C"))
    for ev in analysis.get("return_analysis", {}).get("events", []):
        ws_r.append([
            ev.get("date"), ev.get("amount"), ev.get("failure_type"),
            "Yes" if ev.get("is_charge") else "No", ev.get("confidence"), ev.get("narration"),
        ])
    if ws_r.max_row >= 2:
        _apply_table_borders(ws_r, 2, ws_r.max_row, len(r_headers), numeric_cols=[2])
    ws_r.freeze_panes = "A2"
    _autofit(ws_r)

    # 8. Validation
    ws_v = wb.create_sheet("Validation")
    val = analysis.get("validation_summary") or statement.get("validation_summary") or {}
    ws_v.append(["Validation Check", "Value"])
    _style_header(ws_v, 1, 2, NAVY_FILL)
    for k, v in [
        ("Total Transactions", val.get("total_transactions")),
        ("Valid Transactions", val.get("valid_transactions")),
        ("Transactions Requiring Review", val.get("transactions_requiring_review")),
        ("Duplicate Count", val.get("duplicate_count")),
        ("Invalid Date Count", val.get("invalid_date_count")),
        ("Reconciliation Status", val.get("reconciliation_status")),
        ("Reconciled Pairs", val.get("reconciled_pairs")),
        ("Checked Pairs", val.get("checked_pairs")),
        ("Reconciliation Rate (%)", val.get("reconciliation_rate_pct")),
        ("Closing Balance Match", val.get("closing_balance_match")),
    ]:
        ws_v.append([k, v])
    _apply_table_borders(ws_v, 2, ws_v.max_row, 2)

    ws_v.append([])
    ws_v.append(["Date", "Row Index", "Prev Balance", "Debit", "Credit", "Expected Bal", "Actual Bal", "Difference", "Narration"])
    disc_hdr = ws_v.max_row
    _style_header(ws_v, disc_hdr, 9, BLUE_FILL)
    for d in val.get("discrepancies", []):
        ws_v.append([
            d.get("transaction_date"), d.get("row_index"), d.get("previous_balance"), d.get("debit"),
            d.get("credit"), d.get("expected_balance"), d.get("actual_balance"), d.get("difference"), d.get("narration"),
        ])
    if ws_v.max_row > disc_hdr:
        _apply_table_borders(ws_v, disc_hdr + 1, ws_v.max_row, 9, numeric_cols=[3, 4, 5, 6, 7, 8])
    ws_v.freeze_panes = "A2"
    _autofit(ws_v)

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output
