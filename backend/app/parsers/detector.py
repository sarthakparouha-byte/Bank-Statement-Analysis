"""Document type detection and modular parser dispatcher."""

from pathlib import Path
from app.parsers.base import ParsedStatement
from app.parsers.csv_parser import CSVStatementParser
from app.parsers.excel_parser import ExcelStatementParser
from app.parsers.ocr_parser import OCRStatementParser
from app.parsers.pdf_parser import PDFStatementParser, inspect_pdf_text_density


def detect_document_type(file_path: str, original_filename: str = "") -> str:
    ext = Path(original_filename or file_path).suffix.lower().lstrip(".")
    if ext == "csv":
        return "csv"
    if ext in {"xlsx", "xls"}:
        return "xlsx"
    if ext == "pdf":
        page_count, avg_chars, _ = inspect_pdf_text_density(file_path)
        if page_count > 0 and avg_chars < 60:
            return "scanned_pdf"
        return "pdf"
    raise ValueError(f"Unsupported file format: .{ext}")


def parse_bank_statement(
    file_path: str,
    original_filename: str = "",
    tesseract_cmd: str = "",
    ocr_dpi: int = 250,
) -> ParsedStatement:
    doc_type = detect_document_type(file_path, original_filename)

    if doc_type == "csv":
        return CSVStatementParser().parse(file_path)
    if doc_type == "xlsx":
        return ExcelStatementParser().parse(file_path)
    if doc_type == "scanned_pdf":
        result = OCRStatementParser(tesseract_cmd=tesseract_cmd, dpi=ocr_dpi).parse(file_path)
        result.file_type = "scanned_pdf"
        return result

    # Digital PDF first, with automatic OCR fallback if no transactions extracted
    pdf_result = PDFStatementParser().parse(file_path)
    if not pdf_result.transactions:
        ocr_result = OCRStatementParser(tesseract_cmd=tesseract_cmd, dpi=ocr_dpi).parse(file_path)
        if ocr_result.transactions:
            ocr_result.notes = pdf_result.notes + ocr_result.notes
            if not ocr_result.metadata.get("bank_name") and pdf_result.metadata.get("bank_name"):
                ocr_result.metadata = {**pdf_result.metadata, **{k: v for k, v in ocr_result.metadata.items() if v}}
            return ocr_result
        pdf_result.notes.extend(ocr_result.notes)
    return pdf_result
