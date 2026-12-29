"""Comprehensive unit and API integration tests for the Aavas BSA Analyser backend."""

import io
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
SAMPLES = ROOT / "sample_data"
sys.path.insert(0, str(BACKEND))

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.parsers.detector import parse_bank_statement
from app.services.normalizer import normalize_transactions
from app.services.validator import validate_transactions
from app.services.categorizer import categorize_transactions
from app.analytics.financial_analyzer import analyze_statement
from app.ai.llm_analyzer import generate_llm_interpretation
from app.reports import generate_pdf_report, generate_excel_report
from app.utils.formatters import parse_indian_amount, parse_indian_date


# =========================================================
# 1. Parsing & Formatting Tests
# =========================================================
def test_indian_amount_and_date_parsing():
    assert parse_indian_amount("1,23,456.78") == 123456.78
    assert parse_indian_amount("₹45,000.00 Cr") == 45000.0
    assert parse_indian_amount("(5,250.50)") == -5250.5
    assert parse_indian_amount("2,500.00 Dr") == -2500.0
    assert parse_indian_amount("-") is None

    assert parse_indian_date("05/01/2026").isoformat() == "2026-01-05"
    assert parse_indian_date("15-Apr-2026").isoformat() == "2026-04-15"
    assert parse_indian_date("2026-06-30").isoformat() == "2026-06-30"
    assert parse_indian_date("BAD_DATE") is None


def test_csv_extraction_hdfc():
    parsed = parse_bank_statement(str(SAMPLES / "hdfc_salaried_6months.csv"), "hdfc_salaried_6months.csv")
    assert parsed.file_type == "csv"
    assert len(parsed.transactions) == 65
    assert parsed.metadata.get("ifsc_code") == "HDFC0001234"
    assert parsed.opening_balance == 45000.0
    assert parsed.closing_balance == 132723.30


def test_excel_extraction_icici():
    parsed = parse_bank_statement(str(SAMPLES / "icici_business_statement.xlsx"), "icici_business_statement.xlsx")
    assert parsed.file_type == "xlsx"
    assert len(parsed.transactions) == 24
    assert parsed.metadata.get("ifsc_code") == "ICIC0000012"
    assert parsed.opening_balance == 120000.0


def test_pdf_extraction_sbi():
    parsed = parse_bank_statement(str(SAMPLES / "sbi_digital_statement.pdf"), "sbi_digital_statement.pdf")
    assert parsed.file_type == "pdf"
    assert len(parsed.transactions) == 15
    assert parsed.metadata.get("ifsc_code") == "SBIN0001423"


def test_failed_extraction_empty_csv(tmp_path):
    bad_file = tmp_path / "empty.csv"
    bad_file.write_text("col1,col2\nfoo,bar\n", encoding="utf-8")
    parsed = parse_bank_statement(str(bad_file), "empty.csv")
    assert parsed.transactions == []
    assert len(parsed.notes) > 0


# =========================================================
# 2. Normalisation, Validation, Reconciliation & Duplicates
# =========================================================
def test_validation_reconciliation_and_edge_cases():
    parsed = parse_bank_statement(str(SAMPLES / "edge_case_discrepancy.csv"), "edge_case_discrepancy.csv")
    norm = normalize_transactions(parsed.transactions)
    validated, summary = validate_transactions(norm)

    assert summary["duplicate_count"] == 1
    assert summary["invalid_date_count"] == 1
    assert summary["reconciliation_status"] == "DISCREPANCIES_FOUND"
    assert len(summary["discrepancies"]) >= 1
    assert summary["transactions_requiring_review"] >= 2


def test_hdfc_full_reconciliation():
    parsed = parse_bank_statement(str(SAMPLES / "hdfc_salaried_6months.csv"), "hdfc_salaried_6months.csv")
    norm = normalize_transactions(parsed.transactions)
    validated, summary = validate_transactions(
        norm, opening_balance=parsed.opening_balance, closing_balance=parsed.closing_balance
    )
    assert summary["reconciliation_status"] == "RECONCILED"
    assert summary["reconciliation_rate_pct"] == 100.0
    assert summary["closing_balance_match"] is True


# =========================================================
# 3. Categorisation, EMI, Return Deduplication & Analytics
# =========================================================
def test_financial_analysis_hdfc():
    parsed = parse_bank_statement(str(SAMPLES / "hdfc_salaried_6months.csv"), "hdfc_salaried_6months.csv")
    norm = normalize_transactions(parsed.transactions)
    validated, val_summary = validate_transactions(norm, parsed.opening_balance, parsed.closing_balance)
    cat_txns = categorize_transactions(validated, holder_name="Rajesh Sharma")

    report = analyze_statement(cat_txns, validation_summary=val_summary)
    ov = report["overview"]

    # Net cash flow identity
    assert round(ov["total_credits"] - ov["total_debits"], 2) == ov["net_cash_flow"]
    assert len(report["monthly_cash_flow"]) == 6

    # Internal self-transfer excluded from genuine income
    assert report["income_analysis"]["internal_transfers_excluded"] == 20000.0

    # EMIs detected (HDFC Home Loan, Bajaj Finance PL, Chola Vehicle Loan)
    assert report["emi_analysis"]["confirmed_count"] >= 3
    assert report["emi_analysis"]["confirmed_monthly_emi"] >= 40000.0

    # NACH return + return charge within 1 day must NOT be double-counted
    ret = report["return_analysis"]
    assert ret["failed_payment_count"] == 1
    assert ret["return_charge_count"] == 1
    assert ret["linked_charges_deduplicated"] == 1
    assert ret["distinct_return_instances"] == 1


# =========================================================
# 4. LLM Response Validation & Fallback
# =========================================================
def test_llm_schema_validation_success():
    mock_analysis = {
        "overview": {"transaction_count": 10, "total_credits": 50000, "total_debits": 20000, "net_cash_flow": 30000},
        "coverage": {},
        "monthly_cash_flow": [],
        "income_analysis": {},
        "expenditure_analysis": {},
        "emi_analysis": {},
        "return_analysis": {},
        "validation_summary": {},
        "risk_indicators": [],
    }
    valid_llm_json = json.dumps({
        "financial_summary": "Total credits were 50000 and debits were 20000.",
        "income_observations": [{"observation": "Salary credit observed.", "evidence": "NEFT salary", "confidence": "High"}],
        "expenditure_observations": [],
        "emi_observations": [],
        "banking_behaviour_observations": [],
        "payment_failures": [],
        "risk_indicators": [],
        "manual_review_required": ["Verify payslips."],
        "overall_assessment": "Loan approved automatically",  # Must be sanitized!
    })
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"message": {"content": valid_llm_json}}
    mock_resp.raise_for_status.return_value = None

    with patch("app.ai.llm_analyzer.requests.post", return_value=mock_resp):
        obs, status, model = generate_llm_interpretation(mock_analysis, ollama_enabled=True, model="test-model")
    assert status == "AVAILABLE"
    assert model == "test-model"
    assert "analyst review" in obs["overall_assessment"].lower()


def test_llm_graceful_fallback_on_invalid_json():
    mock_analysis = {"overview": {"transaction_count": 5, "total_credits": 1000, "total_debits": 500, "net_cash_flow": 500}}
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"message": {"content": "NOT VALID JSON AT ALL"}}
    mock_resp.raise_for_status.return_value = None

    with patch("app.ai.llm_analyzer.requests.post", return_value=mock_resp):
        obs, status, _ = generate_llm_interpretation(mock_analysis, ollama_enabled=True, model="test-model")
    assert status == "ERROR"
    assert "Deterministic analysis" in obs["financial_summary"]


# =========================================================
# 5. Report Generation (PDF & Excel)
# =========================================================
def test_pdf_and_excel_report_generation():
    parsed = parse_bank_statement(str(SAMPLES / "hdfc_salaried_6months.csv"), "hdfc_salaried_6months.csv")
    norm = normalize_transactions(parsed.transactions)
    validated, val_summary = validate_transactions(norm, parsed.opening_balance, parsed.closing_balance)
    cat_txns = categorize_transactions(validated, holder_name="Rajesh Sharma")
    analysis = analyze_statement(cat_txns, validation_summary=val_summary)
    analysis["llm_observations"] = {"financial_summary": "Test summary.", "overall_assessment": "Requires analyst review"}
    analysis["llm_status"] = "SKIPPED"

    stmt_meta = {
        "customer_reference": "CUST-TEST-001",
        "customer_name": "Rajesh Sharma",
        "bank_name": "HDFC Bank",
        "account_type": "SAVINGS",
        "masked_account_number": "XXXXXXXXXX7891",
        "ifsc_code": "HDFC0001234",
        "processing_status": "COMPLETED",
        "file_type": "csv",
    }

    pdf_buf = generate_pdf_report(stmt_meta, analysis, cat_txns)
    assert pdf_buf.getvalue().startswith(b"%PDF")
    assert len(pdf_buf.getvalue()) > 2000

    xlsx_buf = generate_excel_report(stmt_meta, analysis, cat_txns)
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_buf.getvalue()))
    assert set(wb.sheetnames) == {
        "Summary", "Monthly Analysis", "Transactions", "Income",
        "Expenses", "EMI Analysis", "Payment Returns", "Validation",
    }


# =========================================================
# 6. Full Flask REST API End-to-End Integration Test
# =========================================================
@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.test_client() as c:
        yield c


def test_api_end_to_end_flow(client):
    # Reject invalid login
    bad_login = client.post("/api/auth/login", json={"username": "analyst", "password": "wrong"})
    assert bad_login.status_code == 401

    # Protected route requires token
    assert client.get("/api/dashboard/stats").status_code == 401

    # Valid login
    login = client.post("/api/auth/login", json={"username": "analyst", "password": TestConfig.DEFAULT_ANALYST_PASSWORD})
    assert login.status_code == 200
    token = login.get_json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload CSV statement
    with open(SAMPLES / "hdfc_salaried_6months.csv", "rb") as f:
        up = client.post(
            "/api/statements/upload",
            data={
                "customer_reference": "CUST-API-100",
                "customer_name": "Rajesh Sharma",
                "application_reference": "APP-HL-2026-01",
                "bank_name": "HDFC Bank",
                "account_type": "SAVINGS",
                "file": (f, "hdfc_salaried_6months.csv"),
            },
            headers=headers,
            content_type="multipart/form-data",
        )
    assert up.status_code == 201
    stmt_id = up.get_json()["statement"]["id"]

    # Process synchronously (run_llm=False for fast deterministic test)
    proc = client.post(
        f"/api/statements/{stmt_id}/process",
        json={"sync": True, "run_llm": False},
        headers=headers,
    )
    assert proc.status_code == 200
    assert proc.get_json()["statement"]["processing_status"] == "COMPLETED"

    # Fetch transactions & edit one
    tx_res = client.get(f"/api/statements/{stmt_id}/transactions", headers=headers)
    assert tx_res.status_code == 200
    tx_items = tx_res.get_json()["items"]
    assert len(tx_items) > 0
    first_tx_id = tx_items[0]["id"]

    upd = client.put(
        f"/api/transactions/{first_tx_id}",
        json={"category": "SALARY", "edit_notes": "Verified with payslip"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.get_json()["transaction"]["is_edited"] is True
    assert upd.get_json()["transaction"]["original_values"] is not None

    # Re-run analysis
    re_res = client.post(f"/api/statements/{stmt_id}/analyse", json={"run_llm": False}, headers=headers)
    assert re_res.status_code == 200
    assert re_res.get_json()["analysis_result"]["total_credits"] > 0

    # Download PDF & Excel reports
    pdf_dl = client.get(f"/api/statements/{stmt_id}/report/pdf", headers=headers)
    assert pdf_dl.status_code == 200
    assert pdf_dl.data.startswith(b"%PDF")

    xlsx_dl = client.get(f"/api/statements/{stmt_id}/report/excel", headers=headers)
    assert xlsx_dl.status_code == 200
    assert len(xlsx_dl.data) > 2000

    # Dashboard stats updated
    stats = client.get("/api/dashboard/stats", headers=headers).get_json()
    assert stats["total_statements"] == 1
    assert stats["total_transactions"] == 65
