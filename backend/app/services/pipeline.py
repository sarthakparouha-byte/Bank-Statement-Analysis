"""Orchestrates the end-to-end BSA processing pipeline with stage tracking."""

import json
import logging
import threading
from typing import Optional
from flask import Flask
from app.ai.llm_analyzer import generate_llm_interpretation
from app.analytics.financial_analyzer import analyze_statement
from app.extensions import db
from app.models import AnalysisResult, BankStatement, Transaction
from app.parsers.detector import parse_bank_statement
from app.services.categorizer import categorize_transactions
from app.services.normalizer import normalize_transactions
from app.services.validator import validate_transactions
from app.utils.formatters import parse_indian_date

logger = logging.getLogger(__name__)


def _update_stage(statement: BankStatement, status: str, stage: str, progress: int, error: Optional[str] = None):
    statement.processing_status = status
    statement.processing_stage = stage
    statement.processing_progress = progress
    if error is not None:
        statement.error_message = error
    db.session.commit()


def run_statement_pipeline(app: Flask, statement_id: int, run_llm: bool = True):
    """Execute full extraction -> cleaning -> validation -> categorisation -> analytics -> LLM pipeline."""
    with app.app_context():
        stmt = db.session.get(BankStatement, statement_id)
        if not stmt:
            return

        try:
            stmt.error_message = None
            _update_stage(stmt, "EXTRACTING", "Extracting text and detecting document layout", 20)

            parsed = parse_bank_statement(
                stmt.file_path,
                original_filename=stmt.original_filename,
                tesseract_cmd=app.config.get("TESSERACT_CMD", ""),
                ocr_dpi=app.config.get("OCR_DPI", 250),
            )
            stmt.file_type = parsed.file_type
            stmt.page_count = parsed.page_count
            stmt.is_ocr_used = parsed.is_ocr_used
            stmt.extraction_notes_json = json.dumps(parsed.notes)

            # Enrich account metadata if not manually supplied
            meta = parsed.metadata or {}
            if meta.get("ifsc_code") and not stmt.ifsc_code:
                stmt.ifsc_code = meta["ifsc_code"]
            if meta.get("masked_account_number") and not stmt.masked_account_number:
                stmt.masked_account_number = meta["masked_account_number"]
            if meta.get("account_holder_name") and not stmt.account_holder_name:
                stmt.account_holder_name = meta["account_holder_name"]
            if meta.get("bank_name") and (not stmt.bank_name or stmt.bank_name == "Unknown Bank"):
                stmt.bank_name = meta["bank_name"]
            if parsed.opening_balance is not None:
                stmt.opening_balance = parsed.opening_balance
            if parsed.closing_balance is not None:
                stmt.closing_balance = parsed.closing_balance

            _update_stage(stmt, "PARSING", "Reading and normalising transactions", 38)
            normalized = normalize_transactions(parsed.transactions)

            if not normalized:
                empty_summary = {
                    "total_transactions": 0,
                    "valid_transactions": 0,
                    "transactions_requiring_review": 0,
                    "warning_transactions": 0,
                    "duplicate_count": 0,
                    "reconciliation_status": "INSUFFICIENT_BALANCE_DATA",
                    "discrepancies": [],
                    "warnings": parsed.notes or ["No readable transactions could be extracted from this document."],
                }
                stmt.validation_summary_json = json.dumps(empty_summary)
                _update_stage(
                    stmt,
                    "NEEDS_REVIEW",
                    "No structured transactions extracted — manual review required",
                    100,
                    error="No transactions could be extracted reliably. Inspect document quality or upload a CSV/XLSX/digital PDF.",
                )
                return

            _update_stage(stmt, "VALIDATING", "Validating dates, duplicates and running balances", 55)
            validated, val_summary = validate_transactions(
                normalized,
                opening_balance=stmt.opening_balance,
                closing_balance=stmt.closing_balance,
                extraction_notes=parsed.notes,
            )

            _update_stage(stmt, "CATEGORISING", "Categorising income, expenses, EMIs and returns", 68)
            categorized = categorize_transactions(
                validated,
                holder_name=stmt.account_holder_name or (stmt.customer.customer_name if stmt.customer else None),
            )

            # Determine observed statement date bounds
            tx_dates = sorted([d for d in (parse_indian_date(t.get("transaction_date")) for t in categorized) if d])
            if tx_dates:
                stmt.statement_start_date = tx_dates[0]
                stmt.statement_end_date = tx_dates[-1]

            # Replace previously extracted transactions on fresh re-process
            Transaction.query.filter_by(statement_id=stmt.id).delete()
            tx_models = []
            for tx in categorized:
                model = Transaction(
                    statement_id=stmt.id,
                    transaction_date=parse_indian_date(tx.get("transaction_date")),
                    value_date=parse_indian_date(tx.get("value_date")),
                    narration=tx["narration"],
                    original_narration=tx["original_narration"],
                    reference_number=tx.get("reference_number"),
                    debit=tx["debit"],
                    credit=tx["credit"],
                    balance=tx.get("balance"),
                    transaction_type=tx["transaction_type"],
                    category=tx["category"],
                    sub_category=tx.get("sub_category"),
                    counterparty=tx.get("counterparty"),
                    confidence=tx["confidence"],
                    source_page=tx.get("source_page", 1),
                    row_index=tx.get("row_index", 0),
                    is_duplicate=bool(tx.get("is_duplicate", False)),
                    is_edited=False,
                    is_flagged=False,
                    original_values_json=json.dumps({
                        "transaction_date": tx.get("transaction_date"),
                        "narration": tx["original_narration"],
                        "reference_number": tx.get("reference_number"),
                        "debit": tx["debit"],
                        "credit": tx["credit"],
                        "balance": tx.get("balance"),
                        "category": tx["category"],
                    }),
                    validation_status=tx.get("validation_status", "VALID"),
                    validation_notes=tx.get("validation_notes"),
                )
                tx_models.append(model)
            db.session.add_all(tx_models)
            stmt.validation_summary_json = json.dumps(val_summary)
            db.session.commit()

            _run_analytics_and_llm(app, stmt, val_summary, run_llm=run_llm)

        except Exception as exc:
            db.session.rollback()
            logger.error("Pipeline error for statement %s: %s", statement_id, type(exc).__name__)
            stmt = db.session.get(BankStatement, statement_id)
            if stmt:
                _update_stage(
                    stmt,
                    "FAILED",
                    "Processing failed",
                    100,
                    error=f"Processing failed ({type(exc).__name__}). Verify the uploaded file format and try again.",
                )


def rerun_analysis_for_statement(app: Flask, statement_id: int, run_llm: bool = True) -> Optional[dict]:
    """Re-validate, re-categorize unedited rows, re-compute metrics and refresh AI observations."""
    with app.app_context():
        stmt = db.session.get(BankStatement, statement_id)
        if not stmt:
            return None

        tx_rows = Transaction.query.filter_by(statement_id=stmt.id).order_by(Transaction.row_index.asc()).all()
        if not tx_rows:
            return None

        tx_dicts = [t.to_dict() for t in tx_rows]
        _update_stage(stmt, "VALIDATING", "Re-validating updated transactions", 55)
        notes = json.loads(stmt.extraction_notes_json) if stmt.extraction_notes_json else []
        validated, val_summary = validate_transactions(
            tx_dicts,
            opening_balance=stmt.opening_balance,
            closing_balance=stmt.closing_balance,
            extraction_notes=notes,
        )

        # Preserve user manual flags/edits on validation_status
        for model, vdict in zip(tx_rows, validated):
            model.is_duplicate = vdict["is_duplicate"]
            if not model.is_flagged:
                model.validation_status = vdict["validation_status"]
            model.validation_notes = vdict["validation_notes"]

        stmt.validation_summary_json = json.dumps(val_summary)
        db.session.commit()

        result = _run_analytics_and_llm(app, stmt, val_summary, run_llm=run_llm)
        return result.to_dict() if result else None


def _run_analytics_and_llm(app: Flask, stmt: BankStatement, val_summary: dict, run_llm: bool = True) -> AnalysisResult:
    _update_stage(stmt, "ANALYSING", "Calculating financial indicators and cash flow", 80)

    tx_rows = Transaction.query.filter_by(statement_id=stmt.id).order_by(Transaction.row_index.asc()).all()
    tx_dicts = [t.to_dict() for t in tx_rows]

    analysis_dict = analyze_statement(
        tx_dicts,
        statement_start_date=stmt.statement_start_date,
        statement_end_date=stmt.statement_end_date,
        validation_summary=val_summary,
    )

    if run_llm:
        _update_stage(stmt, "AI_INTERPRETING", "Generating local AI observations via Ollama", 92)
        llm_obs, llm_status, llm_model = generate_llm_interpretation(
            analysis_dict,
            ollama_enabled=app.config.get("OLLAMA_ENABLED", True),
            base_url=app.config.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
            model=app.config.get("OLLAMA_MODEL", "llama3.1:8b"),
            timeout=app.config.get("OLLAMA_TIMEOUT_SECONDS", 60),
        )
    else:
        llm_obs, llm_status, llm_model = generate_llm_interpretation(
            analysis_dict,
            ollama_enabled=False,
            model=app.config.get("OLLAMA_MODEL", "llama3.1:8b"),
        )

    analysis_dict["llm_observations"] = llm_obs
    analysis_dict["llm_status"] = llm_status
    analysis_dict["llm_model"] = llm_model

    ov = analysis_dict["overview"]
    result = AnalysisResult(
        statement_id=stmt.id,
        total_credits=ov["total_credits"],
        total_debits=ov["total_debits"],
        net_cash_flow=ov["net_cash_flow"],
        average_monthly_credits=ov["average_monthly_credits"],
        average_monthly_debits=ov["average_monthly_debits"],
        average_balance=ov["average_monthly_closing_balance"],
        min_balance=ov["min_balance"],
        max_balance=ov["max_balance"],
        total_emi=ov["total_emi_obligations"],
        cash_withdrawal_total=ov["total_cash_withdrawals"],
        cash_withdrawal_ratio=ov["cash_withdrawal_ratio_pct"],
        bounce_count=ov["total_return_instances"],
        risk_indicator_count=len(analysis_dict.get("risk_indicators", [])),
        analysis_json=json.dumps(analysis_dict),
        llm_status=llm_status,
        llm_model=llm_model,
    )
    db.session.add(result)

    final_status = (
        "NEEDS_REVIEW"
        if val_summary.get("transactions_requiring_review", 0) > 0
        or val_summary.get("reconciliation_status") == "DISCREPANCIES_FOUND"
        else "COMPLETED"
    )
    final_stage = (
        "Analysis completed (review flagged transactions)"
        if final_status == "NEEDS_REVIEW"
        else "Analysis completed"
    )
    _update_stage(stmt, final_status, final_stage, 100)
    return result


def start_pipeline_async(app: Flask, statement_id: int, run_llm: bool = True):
    """Run statement pipeline in a daemon thread so HTTP requests stay responsive."""
    thread = threading.Thread(
        target=run_statement_pipeline,
        args=(app, statement_id, run_llm),
        daemon=True,
    )
    thread.start()
    return thread
