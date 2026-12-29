"""Generic digital PDF bank statement parser using PyMuPDF + pdfplumber."""

import re
from typing import Dict, List, Optional
import pymupdf as fitz
import pdfplumber
from app.parsers.base import (
    BaseStatementParser,
    ParsedStatement,
    extract_rows_from_table,
)
from app.utils.formatters import (
    DATE_REGEX,
    clean_narration,
    extract_account_metadata,
    parse_indian_amount,
    parse_indian_date,
)

AMOUNT_TOKEN_RE = re.compile(r"(?:\(?-?(?:Rs\.?|₹|INR)?\s*\d{1,3}(?:,\d{2,3})*\.\d{2}\)?(?:\s*(?:CR|DR))?|\(?-?\d+\.\d{2}\)?(?:\s*(?:CR|DR))?)", re.IGNORECASE)


def inspect_pdf_text_density(file_path: str) -> tuple[int, int, str]:
    """Return (page_count, avg_chars_per_page, first_page_text)."""
    doc = fitz.open(file_path)
    try:
        page_count = len(doc)
        if page_count == 0:
            return 0, 0, ""
        total_chars = 0
        first_text = ""
        for i, page in enumerate(doc):
            txt = page.get_text("text") or ""
            total_chars += len(txt.strip())
            if i == 0:
                first_text = txt
        return page_count, total_chars // page_count, first_text
    finally:
        doc.close()


class PDFStatementParser(BaseStatementParser):
    parser_name = "generic_pdf"

    def parse(self, file_path: str) -> ParsedStatement:
        result = ParsedStatement(file_type="pdf")
        page_count, avg_chars, first_text = inspect_pdf_text_density(file_path)
        result.page_count = page_count
        result.metadata = extract_account_metadata(first_text)

        if page_count == 0:
            result.notes.append("PDF contains no pages.")
            return result

        # Strategy 1: pdfplumber table extraction (bordered tables then text-based tables)
        txns_table, open_bal, close_bal, notes_table = self._extract_via_pdfplumber(file_path)
        if txns_table:
            result.transactions = txns_table
            result.opening_balance = open_bal
            result.closing_balance = close_bal
            result.notes.extend(notes_table)
            return result

        # Strategy 2: structured text-line regex extraction (for borderless/columnar PDFs)
        txns_text, notes_text = self._extract_via_text_lines(file_path)
        result.notes.extend(notes_text)
        if txns_text:
            result.transactions = txns_text
            result.notes.append("Extracted using text-layout fallback (review extracted columns carefully).")
            return result

        if avg_chars < 60:
            result.notes.append("Low embedded text density detected; OCR fallback recommended.")
        else:
            result.notes.append("Could not extract structured transactions from PDF tables or text lines.")
        return result

    def _extract_via_pdfplumber(self, file_path: str):
        all_txns: List[Dict] = []
        notes: List[str] = []
        opening_bal: Optional[float] = None
        closing_bal: Optional[float] = None
        active_mapping = None

        table_strategies = [
            {},  # Default line-based
            {"vertical_strategy": "text", "horizontal_strategy": "text", "snap_tolerance": 4},
        ]

        with pdfplumber.open(file_path) as pdf:
            for strat_idx, settings in enumerate(table_strategies):
                if all_txns:
                    break
                active_mapping = None
                for page_num, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables(table_settings=settings) if settings else page.extract_tables()
                    for tbl in tables or []:
                        if not tbl or len(tbl) < 2:
                            continue
                        cleaned_rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in tbl]
                        txns, mapping, ob, cb, t_notes = extract_rows_from_table(
                            cleaned_rows,
                            source_page=page_num,
                            initial_mapping=active_mapping if not self._has_own_header(cleaned_rows) else None,
                            base_confidence=0.92 if strat_idx == 0 else 0.80,
                        )
                        if mapping:
                            active_mapping = mapping
                        if ob is not None and opening_bal is None:
                            opening_bal = ob
                        if cb is not None:
                            closing_bal = cb
                        all_txns.extend(txns)
                        notes.extend(t_notes)

        return all_txns, opening_bal, closing_bal, notes

    @staticmethod
    def _has_own_header(rows: List[List[str]]) -> bool:
        from app.parsers.base import map_header_columns

        for r in rows[:4]:
            _, score = map_header_columns(r)
            if score >= 6:
                return True
        return False

    def _extract_via_text_lines(self, file_path: str):
        txns: List[Dict] = []
        notes: List[str] = []
        doc = fitz.open(file_path)
        try:
            for page_num, page in enumerate(doc, start=1):
                lines = (page.get_text("text") or "").splitlines()
                for line in lines:
                    s = clean_narration(line)
                    if not s:
                        continue
                    d_match = DATE_REGEX.match(s)
                    if not d_match:
                        # Continuation line appended to previous txn narration
                        if txns and len(s) > 2 and not re.match(r"^(page|statement|opening|closing|total)\b", s, re.I):
                            txns[-1]["narration"] = clean_narration(f"{txns[-1]['narration']} {s}")
                            txns[-1]["original_narration"] = txns[-1]["narration"]
                        continue

                    tx_date = parse_indian_date(d_match.group(1))
                    if not tx_date:
                        continue

                    amounts = list(AMOUNT_TOKEN_RE.finditer(s))
                    if not amounts:
                        continue

                    # Last amount is typically running balance if >= 2 amounts exist
                    bal = None
                    debit_val = 0.0
                    credit_val = 0.0
                    if len(amounts) >= 2:
                        bal = parse_indian_amount(amounts[-1].group(0))
                        amt_raw = amounts[-2].group(0)
                    else:
                        amt_raw = amounts[0].group(0)

                    amt = parse_indian_amount(amt_raw)
                    if amt is None:
                        continue

                    narration_end = amounts[-2].start() if len(amounts) >= 2 else amounts[0].start()
                    narration = clean_narration(s[d_match.end():narration_end])

                    upper_line = s.upper()
                    if "CR" in amt_raw.upper() or re.search(r"\b(SALARY|CREDIT|CR/|DEP|REFUND|BY )\b", upper_line):
                        credit_val = abs(amt)
                    elif "DR" in amt_raw.upper() or amt < 0:
                        debit_val = abs(amt)
                    else:
                        debit_val = abs(amt)
                        notes.append(f"Inferred debit/credit direction on page {page_num} text line; review recommended.")

                    txns.append(
                        {
                            "transaction_date": tx_date.isoformat(),
                            "value_date": None,
                            "narration": narration or s[:180],
                            "original_narration": narration or s[:180],
                            "reference_number": None,
                            "debit": round(debit_val, 2),
                            "credit": round(credit_val, 2),
                            "balance": round(bal, 2) if bal is not None else None,
                            "transaction_type": "CREDIT" if credit_val > debit_val else "DEBIT",
                            "confidence": 0.65,
                            "source_page": page_num,
                        }
                    )
        finally:
            doc.close()
        return txns, notes
