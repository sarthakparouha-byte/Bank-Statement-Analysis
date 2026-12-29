"""Generic CSV bank statement parser supporting metadata headers and multiple encodings."""

import csv
from app.parsers.base import BaseStatementParser, ParsedStatement, extract_rows_from_table
from app.utils.formatters import extract_account_metadata


class CSVStatementParser(BaseStatementParser):
    parser_name = "generic_csv"

    def parse(self, file_path: str) -> ParsedStatement:
        result = ParsedStatement(file_type="csv", page_count=1)
        raw_text = None
        for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
            try:
                with open(file_path, "r", encoding=enc, errors="strict") as f:
                    raw_text = f.read()
                break
            except UnicodeDecodeError:
                continue

        if raw_text is None:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                raw_text = f.read()
            result.notes.append("CSV encoding fallback used; verify special characters.")

        lines = raw_text.splitlines()
        if not lines:
            result.notes.append("CSV file appears empty.")
            return result

        # Detect delimiter using first 30 lines
        sample = "\n".join(lines[:30])
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ","

        reader = csv.reader(lines, delimiter=delimiter)
        rows = list(reader)

        # Extract header metadata from top rows
        header_text = "\n".join(lines[:15])
        result.metadata = extract_account_metadata(header_text)

        txns, mapping, open_bal, close_bal, notes = extract_rows_from_table(
            rows, source_page=1, base_confidence=0.95
        )
        result.notes.extend(notes)

        if not mapping:
            result.notes.append(
                "Could not confidently detect CSV column headers (expected Date, Narration/Description, Debit/Credit or Amount, Balance)."
            )
            return result

        result.transactions = txns
        result.opening_balance = open_bal
        result.closing_balance = close_bal
        return result
