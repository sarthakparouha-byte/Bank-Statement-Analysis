"""OCR fallback parser for scanned PDFs using PyMuPDF + OpenCV + Tesseract."""

import os
import re
from typing import Dict, List
import cv2
import pymupdf as fitz
import numpy as np
import pytesseract
from app.parsers.base import BaseStatementParser, ParsedStatement
from app.utils.formatters import (
    DATE_REGEX,
    clean_narration,
    extract_account_metadata,
    parse_indian_amount,
    parse_indian_date,
)

OCR_AMOUNT_RE = re.compile(r"\d{1,3}(?:,\d{2,3})*\.\d{2}|\d+\.\d{2}")


def _resolve_tesseract_cmd(configured_cmd: str = "") -> str:
    if configured_cmd and os.path.exists(configured_cmd):
        return configured_cmd
    common_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ]
    for path in common_paths:
        if os.path.exists(path):
            return path
    return configured_cmd or "tesseract"


def preprocess_image_for_ocr(image_bgr: np.ndarray) -> np.ndarray:
    """Apply grayscale, denoising, and adaptive thresholding to improve OCR quality."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh


class OCRStatementParser(BaseStatementParser):
    parser_name = "ocr_fallback"

    def __init__(self, tesseract_cmd: str = "", dpi: int = 250):
        self.tesseract_cmd = _resolve_tesseract_cmd(tesseract_cmd)
        self.dpi = dpi

    def parse(self, file_path: str) -> ParsedStatement:
        result = ParsedStatement(file_type="scanned_pdf", is_ocr_used=True)
        pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

        try:
            _ = pytesseract.get_tesseract_version()
        except Exception:
            result.notes.append(
                "Tesseract OCR is unavailable. Please install Tesseract or upload a digital PDF/CSV/XLSX statement."
            )
            return result

        doc = fitz.open(file_path)
        all_txns: List[Dict] = []
        first_page_text = ""
        try:
            result.page_count = len(doc)
            zoom = self.dpi / 72.0
            mat = fitz.Matrix(zoom, zoom)

            for page_num, page in enumerate(doc, start=1):
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                processed = preprocess_image_for_ocr(img_bgr)

                ocr_text = pytesseract.image_to_string(processed, config="--oem 3 --psm 6")
                if page_num == 1:
                    first_page_text = ocr_text

                page_txns = self._parse_ocr_lines(ocr_text.splitlines(), page_num)
                all_txns.extend(page_txns)
        finally:
            doc.close()

        result.metadata = extract_account_metadata(first_page_text)
        result.transactions = all_txns
        if all_txns:
            result.notes.append(
                "Transactions were extracted via OCR from a scanned document. Manual verification of amounts and balances is strongly recommended."
            )
        else:
            result.notes.append(
                "OCR completed but could not extract structured transactions reliably. Manual review required."
            )
        return result

    def _parse_ocr_lines(self, lines: List[str], page_num: int) -> List[Dict]:
        txns: List[Dict] = []
        for line in lines:
            s = clean_narration(line)
            if len(s) < 10:
                continue
            d_match = DATE_REGEX.search(s[:20])
            if not d_match:
                continue
            tx_date = parse_indian_date(d_match.group(1))
            if not tx_date:
                continue

            amounts = list(OCR_AMOUNT_RE.finditer(s))
            if not amounts:
                continue

            bal = parse_indian_amount(amounts[-1].group(0)) if len(amounts) >= 2 else None
            amt = parse_indian_amount(amounts[-2].group(0) if len(amounts) >= 2 else amounts[0].group(0))
            if amt is None:
                continue

            nar_end = amounts[-2].start() if len(amounts) >= 2 else amounts[0].start()
            narration = clean_narration(s[d_match.end():nar_end])
            upper = s.upper()
            if re.search(r"\b(SALARY|CREDIT|CR|DEPOSIT|NEFT\s+CR|REFUND|BY)\b", upper):
                credit_val, debit_val = abs(amt), 0.0
            else:
                debit_val, credit_val = abs(amt), 0.0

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
                    "confidence": 0.55,
                    "source_page": page_num,
                }
            )
        return txns
