"""SQLAlchemy ORM models designed for SQLite and easy PostgreSQL migration."""

from datetime import datetime, timezone
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(160), unique=True, nullable=True, index=True)
    full_name = db.Column(db.String(160), nullable=False, default="Analyst")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(40), nullable=False, default="analyst", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    audit_logs = db.relationship("AuditLog", back_populates="user", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    customer_reference = db.Column(db.String(120), unique=True, nullable=False, index=True)
    customer_name = db.Column(db.String(200), nullable=True)
    application_reference = db.Column(db.String(120), nullable=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    statements = db.relationship(
        "BankStatement",
        back_populates="customer",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "customer_reference": self.customer_reference,
            "customer_name": self.customer_name,
            "application_reference": self.application_reference,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class BankStatement(db.Model):
    __tablename__ = "bank_statements"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    bank_name = db.Column(db.String(160), nullable=False, default="Unknown Bank")
    account_holder_name = db.Column(db.String(200), nullable=True)
    account_type = db.Column(db.String(60), nullable=False, default="SAVINGS")
    masked_account_number = db.Column(db.String(64), nullable=True)
    ifsc_code = db.Column(db.String(20), nullable=True)

    statement_start_date = db.Column(db.Date, nullable=True, index=True)
    statement_end_date = db.Column(db.Date, nullable=True, index=True)
    expected_period = db.Column(db.String(120), nullable=True)

    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False, unique=True)
    file_path = db.Column(db.String(512), nullable=False)
    file_type = db.Column(db.String(32), nullable=False)  # pdf, scanned_pdf, csv, xlsx
    file_size = db.Column(db.Integer, nullable=False, default=0)
    page_count = db.Column(db.Integer, nullable=True)
    is_ocr_used = db.Column(db.Boolean, nullable=False, default=False)

    opening_balance = db.Column(db.Float, nullable=True)
    closing_balance = db.Column(db.Float, nullable=True)

    processing_status = db.Column(db.String(40), nullable=False, default="UPLOADED", index=True)
    processing_stage = db.Column(db.String(120), nullable=False, default="Uploaded document")
    processing_progress = db.Column(db.Integer, nullable=False, default=10)
    error_message = db.Column(db.Text, nullable=True)
    validation_summary_json = db.Column(db.Text, nullable=True)
    extraction_notes_json = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    customer = db.relationship("Customer", back_populates="statements")
    uploaded_by = db.relationship("User")
    transactions = db.relationship(
        "Transaction",
        back_populates="statement",
        cascade="all, delete-orphan",
        lazy="dynamic",
        order_by="Transaction.row_index.asc(), Transaction.transaction_date.asc()",
    )
    analysis_results = db.relationship(
        "AnalysisResult",
        back_populates="statement",
        cascade="all, delete-orphan",
        lazy="dynamic",
        order_by="AnalysisResult.created_at.desc()",
    )

    def to_dict(self, include_counts=True):
        import json

        data = {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_reference": self.customer.customer_reference if self.customer else None,
            "customer_name": self.customer.customer_name if self.customer else None,
            "application_reference": self.customer.application_reference if self.customer else None,
            "uploaded_by_id": self.uploaded_by_id,
            "uploaded_by_username": self.uploaded_by.username if self.uploaded_by else None,
            "bank_name": self.bank_name,
            "account_holder_name": self.account_holder_name,
            "account_type": self.account_type,
            "masked_account_number": self.masked_account_number,
            "ifsc_code": self.ifsc_code,
            "statement_start_date": self.statement_start_date.isoformat() if self.statement_start_date else None,
            "statement_end_date": self.statement_end_date.isoformat() if self.statement_end_date else None,
            "expected_period": self.expected_period,
            "original_filename": self.original_filename,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "page_count": self.page_count,
            "is_ocr_used": self.is_ocr_used,
            "opening_balance": self.opening_balance,
            "closing_balance": self.closing_balance,
            "processing_status": self.processing_status,
            "processing_stage": self.processing_stage,
            "processing_progress": self.processing_progress,
            "error_message": self.error_message,
            "validation_summary": json.loads(self.validation_summary_json) if self.validation_summary_json else None,
            "extraction_notes": json.loads(self.extraction_notes_json) if self.extraction_notes_json else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_counts:
            data["transaction_count"] = self.transactions.count()
            latest = self.analysis_results.first()
            data["latest_analysis_id"] = latest.id if latest else None
            if latest:
                data["total_credits"] = latest.total_credits
                data["total_debits"] = latest.total_debits
                data["average_balance"] = latest.average_balance
                data["bounce_count"] = latest.bounce_count
                data["total_emi"] = latest.total_emi
                data["risk_indicator_count"] = latest.risk_indicator_count
                data["llm_status"] = latest.llm_status
        return data


class Transaction(db.Model):
    __tablename__ = "transactions"
    __table_args__ = (
        db.Index("ix_tx_statement_date", "statement_id", "transaction_date"),
        db.Index("ix_tx_statement_category", "statement_id", "category"),
    )

    id = db.Column(db.Integer, primary_key=True)
    statement_id = db.Column(db.Integer, db.ForeignKey("bank_statements.id", ondelete="CASCADE"), nullable=False, index=True)

    transaction_date = db.Column(db.Date, nullable=True, index=True)
    value_date = db.Column(db.Date, nullable=True)
    narration = db.Column(db.Text, nullable=False, default="")
    original_narration = db.Column(db.Text, nullable=False, default="")
    reference_number = db.Column(db.String(160), nullable=True)

    debit = db.Column(db.Float, nullable=False, default=0.0)
    credit = db.Column(db.Float, nullable=False, default=0.0)
    balance = db.Column(db.Float, nullable=True)
    transaction_type = db.Column(db.String(16), nullable=False, default="DEBIT")  # CREDIT / DEBIT

    category = db.Column(db.String(80), nullable=False, default="UNCLASSIFIED", index=True)
    sub_category = db.Column(db.String(80), nullable=True)
    counterparty = db.Column(db.String(180), nullable=True)

    confidence = db.Column(db.Float, nullable=False, default=0.8)
    source_page = db.Column(db.Integer, nullable=True, default=1)
    row_index = db.Column(db.Integer, nullable=False, default=0)

    is_duplicate = db.Column(db.Boolean, nullable=False, default=False)
    is_edited = db.Column(db.Boolean, nullable=False, default=False)
    is_flagged = db.Column(db.Boolean, nullable=False, default=False)
    original_values_json = db.Column(db.Text, nullable=True)

    validation_status = db.Column(db.String(32), nullable=False, default="VALID", index=True)
    validation_notes = db.Column(db.Text, nullable=True)
    edit_notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    statement = db.relationship("BankStatement", back_populates="transactions")

    def to_dict(self):
        import json

        return {
            "id": self.id,
            "statement_id": self.statement_id,
            "transaction_date": self.transaction_date.isoformat() if self.transaction_date else None,
            "value_date": self.value_date.isoformat() if self.value_date else None,
            "narration": self.narration,
            "original_narration": self.original_narration,
            "reference_number": self.reference_number,
            "debit": round(float(self.debit or 0.0), 2),
            "credit": round(float(self.credit or 0.0), 2),
            "balance": round(float(self.balance), 2) if self.balance is not None else None,
            "transaction_type": self.transaction_type,
            "category": self.category,
            "sub_category": self.sub_category,
            "counterparty": self.counterparty,
            "confidence": round(float(self.confidence or 0.0), 2),
            "source_page": self.source_page,
            "row_index": self.row_index,
            "is_duplicate": self.is_duplicate,
            "is_edited": self.is_edited,
            "is_flagged": self.is_flagged,
            "original_values": json.loads(self.original_values_json) if self.original_values_json else None,
            "validation_status": self.validation_status,
            "validation_notes": self.validation_notes,
            "edit_notes": self.edit_notes,
        }


class AnalysisResult(db.Model):
    __tablename__ = "analysis_results"

    id = db.Column(db.Integer, primary_key=True)
    statement_id = db.Column(db.Integer, db.ForeignKey("bank_statements.id", ondelete="CASCADE"), nullable=False, index=True)

    total_credits = db.Column(db.Float, nullable=False, default=0.0)
    total_debits = db.Column(db.Float, nullable=False, default=0.0)
    net_cash_flow = db.Column(db.Float, nullable=False, default=0.0)
    average_monthly_credits = db.Column(db.Float, nullable=False, default=0.0)
    average_monthly_debits = db.Column(db.Float, nullable=False, default=0.0)
    average_balance = db.Column(db.Float, nullable=True)
    min_balance = db.Column(db.Float, nullable=True)
    max_balance = db.Column(db.Float, nullable=True)
    total_emi = db.Column(db.Float, nullable=False, default=0.0)
    cash_withdrawal_total = db.Column(db.Float, nullable=False, default=0.0)
    cash_withdrawal_ratio = db.Column(db.Float, nullable=False, default=0.0)
    bounce_count = db.Column(db.Integer, nullable=False, default=0)
    risk_indicator_count = db.Column(db.Integer, nullable=False, default=0)

    analysis_json = db.Column(db.Text, nullable=False)
    llm_status = db.Column(db.String(32), nullable=False, default="UNAVAILABLE")
    llm_model = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    statement = db.relationship("BankStatement", back_populates="analysis_results")

    def to_dict(self):
        import json

        return {
            "id": self.id,
            "statement_id": self.statement_id,
            "total_credits": round(float(self.total_credits or 0.0), 2),
            "total_debits": round(float(self.total_debits or 0.0), 2),
            "net_cash_flow": round(float(self.net_cash_flow or 0.0), 2),
            "average_monthly_credits": round(float(self.average_monthly_credits or 0.0), 2),
            "average_monthly_debits": round(float(self.average_monthly_debits or 0.0), 2),
            "average_balance": round(float(self.average_balance), 2) if self.average_balance is not None else None,
            "min_balance": round(float(self.min_balance), 2) if self.min_balance is not None else None,
            "max_balance": round(float(self.max_balance), 2) if self.max_balance is not None else None,
            "total_emi": round(float(self.total_emi or 0.0), 2),
            "cash_withdrawal_total": round(float(self.cash_withdrawal_total or 0.0), 2),
            "cash_withdrawal_ratio": round(float(self.cash_withdrawal_ratio or 0.0), 2),
            "bounce_count": self.bounce_count,
            "risk_indicator_count": self.risk_indicator_count,
            "llm_status": self.llm_status,
            "llm_model": self.llm_model,
            "analysis": json.loads(self.analysis_json) if self.analysis_json else {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = db.Column(db.String(100), nullable=False, index=True)
    resource_type = db.Column(db.String(80), nullable=False)
    resource_id = db.Column(db.String(80), nullable=True)
    details_json = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    timestamp = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = db.relationship("User", back_populates="audit_logs")

    def to_dict(self):
        import json

        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.user.username if self.user else "system",
            "action": self.action,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "details": json.loads(self.details_json) if self.details_json else None,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }
