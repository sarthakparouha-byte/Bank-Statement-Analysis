"""Pydantic validation schemas for transactions, updates, and LLM outputs."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class ExtractedTransactionSchema(BaseModel):
    transaction_date: Optional[str] = None
    value_date: Optional[str] = None
    narration: str = ""
    reference_number: Optional[str] = None
    debit: float = Field(default=0.0, ge=0.0)
    credit: float = Field(default=0.0, ge=0.0)
    balance: Optional[float] = None
    transaction_type: Literal["CREDIT", "DEBIT"] = "DEBIT"
    category: str = "UNCLASSIFIED"
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    source_page: int = Field(default=1, ge=1)


class TransactionUpdateSchema(BaseModel):
    transaction_date: Optional[str] = None
    narration: Optional[str] = None
    reference_number: Optional[str] = None
    debit: Optional[float] = Field(default=None, ge=0.0)
    credit: Optional[float] = Field(default=None, ge=0.0)
    balance: Optional[float] = None
    category: Optional[str] = None
    is_flagged: Optional[bool] = None
    validation_status: Optional[Literal["VALID", "WARNING", "NEEDS_REVIEW", "FLAGGED", "INVALID"]] = None
    edit_notes: Optional[str] = None


class LLMObservationItem(BaseModel):
    observation: str = Field(..., min_length=3, max_length=600)
    evidence: str = Field(default="Based on backend-computed summary metrics.", max_length=500)
    confidence: Literal["High", "Medium", "Low", "Insufficient Evidence"] = "Medium"


class LLMPaymentFailureItem(BaseModel):
    observation: str = Field(..., min_length=3, max_length=600)
    evidence: str = Field(default="Based on detected return records.", max_length=500)
    confidence: Literal["High", "Medium", "Low", "Insufficient Evidence"] = "Medium"


class LLMResponseSchema(BaseModel):
    financial_summary: str = Field(..., min_length=5, max_length=1500)
    income_observations: List[LLMObservationItem] = Field(default_factory=list)
    expenditure_observations: List[LLMObservationItem] = Field(default_factory=list)
    emi_observations: List[LLMObservationItem] = Field(default_factory=list)
    banking_behaviour_observations: List[LLMObservationItem] = Field(default_factory=list)
    payment_failures: List[LLMPaymentFailureItem] = Field(default_factory=list)
    risk_indicators: List[LLMObservationItem] = Field(default_factory=list)
    manual_review_required: List[str] = Field(default_factory=list)
    overall_assessment: str = Field(default="Requires analyst review", max_length=500)

    @field_validator("overall_assessment")
    @classmethod
    def forbid_auto_decision(cls, v: str) -> str:
        lower = v.lower()
        forbidden = ["loan approved", "automatically rejected", "reject loan", "approve loan", "auto-reject", "auto-approve"]
        if any(phrase in lower for phrase in forbidden):
            return "Requires analyst review (automated credit decisions are not permitted)."
        return v
