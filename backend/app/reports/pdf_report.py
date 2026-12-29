"""Professional internal BSA PDF report generator using ReportLab."""

from datetime import datetime
from io import BytesIO
from typing import Any, Dict, List
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)
from app.utils.formatters import format_inr

NAVY = colors.HexColor("#0F294A")
BLUE = colors.HexColor("#1D4ED8")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
TEXT = colors.HexColor("#1E293B")
MUTED = colors.HexColor("#64748B")
WARN_BG = colors.HexColor("#FEF3C7")
DANGER_TEXT = colors.HexColor("#B91C1C")
SUCCESS_TEXT = colors.HexColor("#047857")


def _build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("BSATitle", parent=base["Heading1"], fontSize=18, textColor=colors.white, spaceAfter=2, leading=22),
        "subtitle": ParagraphStyle("BSASub", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#CBD5E1"), leading=12),
        "h2": ParagraphStyle("BSAH2", parent=base["Heading2"], fontSize=11.5, textColor=NAVY, spaceBefore=12, spaceAfter=5, leading=14),
        "body": ParagraphStyle("BSABody", parent=base["Normal"], fontSize=8.5, textColor=TEXT, leading=12),
        "small": ParagraphStyle("BSASmall", parent=base["Normal"], fontSize=7.5, textColor=MUTED, leading=10),
        "cell": ParagraphStyle("BSACell", parent=base["Normal"], fontSize=7.5, textColor=TEXT, leading=9.5),
        "cell_bold": ParagraphStyle("BSACellB", parent=base["Normal"], fontSize=7.5, textColor=NAVY, fontName="Helvetica-Bold", leading=9.5),
    }


def _styled_table(data: List[List[Any]], col_widths=None, header_bg=NAVY, font_size=7.5):
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), header_bg),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), font_size),
        ("FONTSIZE", (0, 1), (-1, -1), font_size),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    tbl.setStyle(TableStyle(style))
    return tbl


def generate_pdf_report(statement: Dict[str, Any], analysis: Dict[str, Any], transactions: List[Dict[str, Any]]) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"BSA Report - {statement.get('customer_reference', 'Statement')}",
    )
    st = _build_styles()
    story = []
    usable_w = A4[0] - 28 * mm

    # Header banner
    banner_data = [
        [
            Paragraph("AAVAS FINANCIERS LIMITED — BANK STATEMENT ANALYSIS REPORT", st["title"]),
        ],
        [
            Paragraph(
                f"Internal Credit Analytics Report &nbsp;|&nbsp; Confidential &nbsp;|&nbsp; Generated: "
                f"{datetime.now().strftime('%d %b %Y, %H:%M IST')}",
                st["subtitle"],
            )
        ],
    ]
    banner = Table(banner_data, colWidths=[usable_w])
    banner.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), NAVY),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (0, 0), 10),
            ("BOTTOMPADDING", (0, 1), (0, 1), 10),
            ("LINEBELOW", (0, 1), (0, 1), 3, BLUE),
        ])
    )
    story.append(banner)
    story.append(Spacer(1, 8))

    # 1 & 2. Customer & Account Information
    story.append(Paragraph("1. Application, Customer & Bank Account Information", st["h2"]))
    info_rows = [
        [
            Paragraph("<b>Customer Reference:</b> " + str(statement.get("customer_reference") or "N/A"), st["cell"]),
            Paragraph("<b>Application Ref:</b> " + str(statement.get("application_reference") or "N/A"), st["cell"]),
        ],
        [
            Paragraph("<b>Customer / Holder:</b> " + str(statement.get("account_holder_name") or statement.get("customer_name") or "N/A"), st["cell"]),
            Paragraph("<b>Bank Name:</b> " + str(statement.get("bank_name") or "N/A"), st["cell"]),
        ],
        [
            Paragraph("<b>Masked Account No:</b> " + str(statement.get("masked_account_number") or "Not extracted"), st["cell"]),
            Paragraph("<b>Account Type / IFSC:</b> " + f"{statement.get('account_type', 'N/A')} / {statement.get('ifsc_code') or 'N/A'}", st["cell"]),
        ],
        [
            Paragraph("<b>Statement Period:</b> " + f"{statement.get('statement_start_date') or 'N/A'} to {statement.get('statement_end_date') or 'N/A'}", st["cell"]),
            Paragraph("<b>Processing Status:</b> " + f"{statement.get('processing_status', 'N/A')} ({'OCR Used' if statement.get('is_ocr_used') else statement.get('file_type', '').upper()})", st["cell"]),
        ],
    ]
    info_tbl = Table(info_rows, colWidths=[usable_w / 2, usable_w / 2])
    info_tbl.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_tbl)

    # 3. Document Validation Summary
    val = analysis.get("validation_summary") or statement.get("validation_summary") or {}
    story.append(Paragraph("2. Document Validation & Reconciliation Summary", st["h2"]))
    val_rows = [
        ["Total Transactions", "Valid", "Needs Review", "Duplicates", "Reconciliation Status", "Reconciled %"],
        [
            str(val.get("total_transactions", len(transactions))),
            str(val.get("valid_transactions", 0)),
            str(val.get("transactions_requiring_review", 0)),
            str(val.get("duplicate_count", 0)),
            str(val.get("reconciliation_status", "N/A")),
            f"{val['reconciliation_rate_pct']}%" if val.get("reconciliation_rate_pct") is not None else "N/A",
        ],
    ]
    story.append(_styled_table(val_rows, col_widths=[usable_w * 0.16, usable_w * 0.10, usable_w * 0.14, usable_w * 0.12, usable_w * 0.30, usable_w * 0.18], header_bg=BLUE))
    for w in (val.get("warnings") or [])[:5]:
        story.append(Paragraph(f"• {w}", st["small"]))

    # 4. Financial Overview
    ov = analysis.get("overview", {})
    story.append(Paragraph("3. Financial Overview (Deterministic Calculations)", st["h2"]))
    ov_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Credits", format_inr(ov.get("total_credits")), "Total Debits", format_inr(ov.get("total_debits"))],
        ["Net Cash Flow", format_inr(ov.get("net_cash_flow")), "Avg Monthly Credits", format_inr(ov.get("average_monthly_credits"))],
        ["Avg Monthly Debits", format_inr(ov.get("average_monthly_debits")), "Avg Monthly Closing Bal", format_inr(ov.get("average_monthly_closing_balance"))],
        ["Minimum Balance", format_inr(ov.get("min_balance")), "Maximum Balance", format_inr(ov.get("max_balance"))],
        ["Identified Monthly EMI", format_inr(ov.get("total_emi_obligations")), "Cash Withdrawals (%)", f"{format_inr(ov.get('total_cash_withdrawals'))} ({ov.get('cash_withdrawal_ratio_pct', 0):.1f}%)"],
        ["Payment Returns", str(ov.get("total_return_instances", 0)), "Income Regularity Score", f"{ov['income_regularity_score']:.0f}/100" if ov.get("income_regularity_score") is not None else "N/A"],
    ]
    story.append(_styled_table(ov_rows, col_widths=[usable_w * 0.25, usable_w * 0.25, usable_w * 0.25, usable_w * 0.25]))
    cov = analysis.get("coverage", {})
    if cov.get("methodology"):
        story.append(Paragraph(f"Methodology: {cov['methodology']}", st["small"]))

    # 5. Monthly Cash Flow
    monthly = analysis.get("monthly_cash_flow", [])
    if monthly:
        story.append(Paragraph("4. Monthly Cash Flow Analysis", st["h2"]))
        m_rows = [["Month", "Opening Bal", "Total Credits", "Total Debits", "Closing Bal", "Net Cash Flow", "Txns"]]
        for m in monthly:
            m_label = m["label"] + (" *" if m.get("is_partial_month") else "")
            m_rows.append([
                m_label,
                format_inr(m.get("opening_balance")),
                format_inr(m.get("total_credits")),
                format_inr(m.get("total_debits")),
                format_inr(m.get("closing_balance")),
                format_inr(m.get("net_cash_flow")),
                str(m.get("transaction_count", 0)),
            ])
        story.append(_styled_table(m_rows, col_widths=[usable_w * 0.14, usable_w * 0.15, usable_w * 0.15, usable_w * 0.15, usable_w * 0.15, usable_w * 0.18, usable_w * 0.08]))
        if any(m.get("is_partial_month") for m in monthly):
            story.append(Paragraph("* Partial month coverage detected.", st["small"]))

    # 6. Income Analysis
    inc = analysis.get("income_analysis", {})
    story.append(Paragraph("5. Income Analysis & Recurring Credit Sources", st["h2"]))
    story.append(Paragraph(
        f"Genuine Income: <b>{format_inr(inc.get('genuine_income_total'))}</b> &nbsp;|&nbsp; "
        f"Internal Transfers Excluded: <b>{format_inr(inc.get('internal_transfers_excluded'))}</b> &nbsp;|&nbsp; "
        f"Cash Deposits: <b>{format_inr(inc.get('cash_deposits_total'))}</b> &nbsp;|&nbsp; "
        f"Unclassified Credits: <b>{format_inr(inc.get('unclassified_credits_total'))}</b>",
        st["body"],
    ))
    story.append(Spacer(1, 3))
    rec_sources = inc.get("recurring_sources", [])
    if rec_sources:
        r_rows = [["Source / Counterparty", "Category", "Avg Amount", "Frequency", "Obs.", "First - Last", "Conf."]]
        for s in rec_sources[:12]:
            r_rows.append([
                Paragraph(str(s["source"])[:35], st["cell"]),
                s["category"].replace("_", " "),
                format_inr(s["average_amount"]),
                s["frequency"],
                str(s["occurrence_count"]),
                f"{s['first_observed_date'] or '-'} to {s['last_observed_date'] or '-'}",
                s["confidence"],
            ])
        story.append(_styled_table(r_rows, col_widths=[usable_w * 0.24, usable_w * 0.17, usable_w * 0.14, usable_w * 0.11, usable_w * 0.06, usable_w * 0.20, usable_w * 0.08]))
    else:
        story.append(Paragraph("Insufficient evidence to identify recurring external income sources.", st["small"]))

    # 7. Expenditure Analysis
    exp = analysis.get("expenditure_analysis", {})
    story.append(Paragraph("6. Expenditure Category Breakdown", st["h2"]))
    exp_rows = [["Category", "Total Amount", "Count", "Share (%)"]]
    for item in exp.get("category_breakdown", [])[:15]:
        exp_rows.append([item["category"].replace("_", " "), format_inr(item["total_amount"]), str(item["count"]), f"{item['share_pct']:.1f}%"])
    if len(exp_rows) > 1:
        story.append(_styled_table(exp_rows, col_widths=[usable_w * 0.42, usable_w * 0.26, usable_w * 0.14, usable_w * 0.18]))

    # 8. EMI & Obligations
    emi = analysis.get("emi_analysis", {})
    story.append(Paragraph("7. EMI & Existing Financial Obligations", st["h2"]))
    obligations = emi.get("obligations", [])
    if obligations:
        e_rows = [["Institution / Counterparty", "Status", "Monthly Amt", "Frequency", "Obs.", "Last Date", "Conf."]]
        for o in obligations[:15]:
            status_lbl = "Confirmed" if o["status"] == "CONFIRMED_LOAN_OBLIGATION" else "Potential"
            e_rows.append([
                Paragraph(str(o["institution"])[:35], st["cell"]),
                status_lbl,
                format_inr(o["monthly_amount"]),
                o["payment_frequency"],
                str(o["observed_payments"]),
                o["last_payment_date"] or "-",
                o["confidence"],
            ])
        story.append(_styled_table(e_rows, col_widths=[usable_w * 0.27, usable_w * 0.12, usable_w * 0.15, usable_w * 0.13, usable_w * 0.07, usable_w * 0.16, usable_w * 0.10]))
    else:
        story.append(Paragraph("No recurring EMI or loan obligations detected in this statement.", st["body"]))

    # 9. Payment Returns
    ret = analysis.get("return_analysis", {})
    story.append(Paragraph("8. Cheque Bounces, ECS/NACH Returns & Payment Failures", st["h2"]))
    events = ret.get("events", [])
    if events:
        story.append(Paragraph(
            f"Distinct Return Instances: <b>{ret.get('distinct_return_instances', 0)}</b> "
            f"(Failed Payments: {ret.get('failed_payment_count', 0)}, Return Charges: {ret.get('return_charge_count', 0)}, "
            f"Linked Charges Deduplicated: {ret.get('linked_charges_deduplicated', 0)})",
            st["body"],
        ))
        story.append(Spacer(1, 3))
        b_rows = [["Date", "Amount", "Type", "Charge?", "Narration"]]
        for ev in events[:20]:
            b_rows.append([
                ev["date"] or "-",
                format_inr(ev["amount"]),
                ev["failure_type"],
                "Yes" if ev["is_charge"] else "No",
                Paragraph(str(ev["narration"])[:90], st["cell"]),
            ])
        story.append(_styled_table(b_rows, col_widths=[usable_w * 0.13, usable_w * 0.14, usable_w * 0.18, usable_w * 0.09, usable_w * 0.46], header_bg=DANGER_TEXT))
    else:
        story.append(Paragraph("No cheque bounces, ECS/NACH returns, or payment failure records detected.", st["body"]))

    # 10 & 11. Risk Indicators & AI Observations
    story.append(Paragraph("9. Risk Indicators (For Analyst Investigation)", st["h2"]))
    risks = analysis.get("risk_indicators", [])
    if risks:
        rk_rows = [["Severity", "Indicator", "Explanation & Evidence"]]
        for rk in risks:
            rk_rows.append([rk["severity"], Paragraph(f"<b>{rk['title']}</b>", st["cell"]), Paragraph(rk["explanation"], st["cell"])])
        story.append(_styled_table(rk_rows, col_widths=[usable_w * 0.12, usable_w * 0.28, usable_w * 0.60]))
    else:
        story.append(Paragraph("No major rule-based risk indicators triggered.", st["body"]))

    llm_obs = analysis.get("llm_observations") or {}
    story.append(Paragraph(f"10. AI-Assisted Financial Observations (Status: {analysis.get('llm_status', 'UNAVAILABLE')})", st["h2"]))
    story.append(Paragraph(str(llm_obs.get("financial_summary") or "AI observations not available."), st["body"]))
    if llm_obs.get("overall_assessment"):
        story.append(Spacer(1, 3))
        story.append(Paragraph(f"<b>Analyst Conclusion:</b> {llm_obs['overall_assessment']}", st["body"]))

    manual_items = llm_obs.get("manual_review_required") or []
    if manual_items:
        story.append(Paragraph("11. Manual Verification Requirements", st["h2"]))
        for item in manual_items:
            story.append(Paragraph(f"• {item}", st["body"]))

    # 12. Supporting Transactions Sample
    story.append(Paragraph("12. Transaction-Level Supporting Evidence (Up to 60 rows)", st["h2"]))
    tx_rows = [["Date", "Narration", "Category", "Debit", "Credit", "Balance", "Status"]]
    for tx in transactions[:60]:
        tx_rows.append([
            tx.get("transaction_date") or "-",
            Paragraph(str(tx.get("narration") or "")[:65], st["cell"]),
            str(tx.get("category") or "").replace("_", " "),
            format_inr(tx.get("debit")) if tx.get("debit") else "-",
            format_inr(tx.get("credit")) if tx.get("credit") else "-",
            format_inr(tx.get("balance")) if tx.get("balance") is not None else "-",
            tx.get("validation_status", "VALID"),
        ])
    story.append(_styled_table(tx_rows, col_widths=[usable_w * 0.11, usable_w * 0.30, usable_w * 0.14, usable_w * 0.11, usable_w * 0.11, usable_w * 0.13, usable_w * 0.10], font_size=6.5))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=BORDER))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Disclaimer: This report is generated internally to assist authorised Aavas Financiers credit analysts. "
        "It does not constitute an automated loan approval or rejection decision. All AI-generated observations "
        "are subordinate to deterministic calculations and verified source bank documents.",
        st["small"],
    ))

    doc.build(story)
    buffer.seek(0)
    return buffer
