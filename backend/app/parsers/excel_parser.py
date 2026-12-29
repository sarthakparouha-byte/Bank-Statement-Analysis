"""Generic Excel (.xlsx/.xls) bank statement parser."""

import openpyxl
from app.parsers.base import (
    BaseStatementParser,
    ParsedStatement,
    extract_rows_from_table,
    map_header_columns,
)
from app.utils.formatters import extract_account_metadata


class ExcelStatementParser(BaseStatementParser):
    parser_name = "generic_excel"

    def parse(self, file_path: str) -> ParsedStatement:
        result = ParsedStatement(file_type="xlsx", page_count=1)
        wb = openpyxl.load_workbook(file_path, data_only=True, read_only=True)
        try:
            best_sheet = None
            best_rows = None
            best_score = -1

            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                rows = [list(r) for r in ws.iter_rows(values_only=True)]
                if not rows:
                    continue
                for r in rows[:30]:
                    _, score = map_header_columns(r)
                    if score > best_score:
                        best_score = score
                        best_sheet = sheet_name
                        best_rows = rows

            if not best_rows or best_score < 6:
                result.notes.append(
                    "Could not locate a valid bank statement transaction table in the Excel workbook."
                )
                return result

            result.page_count = len(wb.sheetnames)
            header_text = "\n".join(
                " ".join(str(c) for c in row if c is not None) for row in best_rows[:15]
            )
            result.metadata = extract_account_metadata(header_text)

            txns, _mapping, open_bal, close_bal, notes = extract_rows_from_table(
                best_rows, source_page=1, base_confidence=0.95
            )
            result.transactions = txns
            result.opening_balance = open_bal
            result.closing_balance = close_bal
            result.notes.extend(notes)
            if best_sheet:
                result.notes.append(f"Extracted from Excel sheet '{best_sheet}'.")
            return result
        finally:
            wb.close()
