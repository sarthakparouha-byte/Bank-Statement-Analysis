"""Utility helpers for Indian number parsing, multi-format dates, masking, and path safety."""

import re
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from dateutil import parser as date_parser


DATE_FORMATS = [
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d.%m.%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d %b %Y",
    "%d %B %Y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%d-%B-%Y",
    "%d/%b/%Y",
    "%d/%b/%y",
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
]

DATE_REGEX = re.compile(
    r"\b("
    r"\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}"
    r"|\d{1,2}[\s\-/](?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*[\s\-/,]*\d{2,4}"
    r"|\d{4}[/\-]\d{1,2}[/\-]\d{1,2}"
    r")\b",
    re.IGNORECASE,
)

IFSC_REGEX = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
ACCOUNT_REGEX = re.compile(
    r"(?:Account\s*(?:No\.?|Number|#)|A/C\s*(?:No\.?|Number)?|Acc\s*No\.?)[\s:\-]*([X\*0-9]{6,20})",
    re.IGNORECASE,
)


def parse_indian_date(value) -> Optional[date]:
    """Parse dates across common Indian bank statement formats into a date object."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = str(value).strip()
    if not text or text.lower() in {"nan", "nat", "none", "-", "--", "null"}:
        return None

    # Strip trailing time if present (e.g. "05/01/2026 14:22:01")
    text_clean = re.sub(r"\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?$", "", text)
    text_clean = re.sub(r"\s+", " ", text_clean).strip()

    for fmt in DATE_FORMATS:
        try:
            dt = datetime.strptime(text_clean, fmt).date()
            if 1990 <= dt.year <= 2100:
                return dt
        except ValueError:
            continue

    try:
        dt = date_parser.parse(text_clean, dayfirst=True, fuzzy=False).date()
        if 1990 <= dt.year <= 2100:
            return dt
    except (ValueError, OverflowError, TypeError):
        return None
    return None


def parse_indian_amount(value) -> Optional[float]:
    """Parse currency amounts in Indian/standard format (e.g., '1,23,456.78 Cr', '(5,000.00)', '₹45,000')."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        if value != value:  # NaN check
            return None
        return round(float(value), 2)

    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "none", "null", "-", "--", "—", "n/a", "nil"}:
        return None

    sign = 1.0
    upper = raw.upper()

    # Handle Dr/Cr suffixes or accounting parentheses
    if re.search(r"\bDR\b\.?$", upper) or upper.endswith("(DR)"):
        sign = -1.0
        raw = re.sub(r"(\(?\s*DR\s*\)?\.?)$", "", raw, flags=re.IGNORECASE).strip()
    elif re.search(r"\bCR\b\.?$", upper) or upper.endswith("(CR)"):
        sign = 1.0
        raw = re.sub(r"(\(?\s*CR\s*\)?\.?)$", "", raw, flags=re.IGNORECASE).strip()

    if raw.startswith("(") and raw.endswith(")"):
        sign = -1.0
        raw = raw[1:-1].strip()

    # Remove currency symbols and whitespace
    raw = re.sub(r"[₹$,\s]|INR|RS\.?", "", raw, flags=re.IGNORECASE).strip()
    if not raw or raw in {"-", "."}:
        return None

    if raw.startswith("-"):
        sign *= -1.0
        raw = raw[1:]
    elif raw.startswith("+"):
        raw = raw[1:]

    if not re.match(r"^\d+(\.\d+)?$", raw):
        return None

    try:
        return round(sign * float(raw), 2)
    except ValueError:
        return None


def extract_dr_cr_flag(value) -> Optional[str]:
    """Return 'DEBIT' or 'CREDIT' if a string explicitly carries a DR/CR marker."""
    if not value:
        return None
    upper = str(value).upper()
    if re.search(r"\bDR\b\.?$|\(DR\)", upper):
        return "DEBIT"
    if re.search(r"\bCR\b\.?$|\(CR\)", upper):
        return "CREDIT"
    return None


def clean_narration(text: str) -> str:
    """Normalize whitespace and control chars while keeping semantic text intact."""
    if not text:
        return ""
    cleaned = re.sub(r"[\r\n\t]+", " ", str(text))
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def mask_account_number(acc: Optional[str]) -> Optional[str]:
    """Mask all but the last 4 characters of an account number."""
    if not acc:
        return None
    digits = re.sub(r"[^A-Za-z0-9]", "", str(acc))
    if len(digits) <= 4:
        return digits
    return "X" * max(4, len(digits) - 4) + digits[-4:]


def mask_sensitive_text(text: str) -> str:
    """Redact potential 10-18 digit account numbers or PANs before sending to logs/LLM."""
    if not text:
        return ""
    # Redact long account-like digit sequences while preserving last 4 digits
    text = re.sub(r"\b\d{6,14}(\d{4})\b", r"XXXXXX\1", text)
    # Redact PAN numbers
    text = re.sub(r"\b[A-Z]{5}\d{4}[A-Z]\b", "[PAN_REDACTED]", text)
    return text


def format_inr(amount: Optional[float]) -> str:
    """Format a float as Indian Rupee string (e.g., ₹1,23,456.78)."""
    if amount is None:
        return "N/A"
    neg = amount < 0
    val = abs(float(amount))
    int_part, dec_part = f"{val:.2f}".split(".")
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        int_formatted = ",".join(groups) + "," + last3
    else:
        int_formatted = int_part
    prefix = "-Rs. " if neg else "Rs. "
    return f"{prefix}{int_formatted}.{dec_part}"


def safe_resolve_upload_path(upload_folder: str, stored_filename: str) -> Path:
    """Prevent path traversal when accessing stored uploaded documents."""
    base = Path(upload_folder).resolve()
    target = (base / Path(stored_filename).name).resolve()
    if base not in target.parents and target != base:
        raise ValueError("Invalid file path detected.")
    return target


def extract_account_metadata(text: str) -> dict:
    """Extract account metadata (IFSC, masked account number, holder name, bank name) from header text."""
    meta = {
        "ifsc_code": None,
        "masked_account_number": None,
        "account_holder_name": None,
        "bank_name": None,
    }
    if not text:
        return meta

    ifsc_match = IFSC_REGEX.search(text.upper())
    if ifsc_match:
        meta["ifsc_code"] = ifsc_match.group(1)

    acc_match = ACCOUNT_REGEX.search(text)
    if acc_match:
        meta["masked_account_number"] = mask_account_number(acc_match.group(1))

    holder_patterns = [
        r"(?:Account\s*Holder(?:\s*Name)?|Customer\s*Name|Name\s*of\s*Account\s*Holder)\s*[:\-]\s*([A-Za-z][A-Za-z\s\.]{2,60})",
        r"(?:M/s\.?|Mr\.?|Mrs\.?|Ms\.?)\s+([A-Z][A-Za-z\s\.]{2,55})",
    ]
    for pat in holder_patterns:
        m = re.search(pat, text)
        if m:
            candidate = clean_narration(m.group(1)).split("  ")[0].strip(" .,-:")
            # Stop at common trailing labels
            candidate = re.split(r"\b(?:IFSC|Branch|Account|Customer|Address|Period|Date|PAN|CIF)\b", candidate, flags=re.IGNORECASE)[0].strip()
            if 3 <= len(candidate) <= 60:
                meta["account_holder_name"] = candidate
                break

    bank_keywords = [
        ("HDFC BANK", "HDFC Bank"),
        ("ICICI BANK", "ICICI Bank"),
        ("STATE BANK OF INDIA", "State Bank of India"),
        ("SBI", "State Bank of India"),
        ("AXIS BANK", "Axis Bank"),
        ("KOTAK MAHINDRA", "Kotak Mahindra Bank"),
        ("PUNJAB NATIONAL BANK", "Punjab National Bank"),
        ("BANK OF BARODA", "Bank of Baroda"),
        ("CANARA BANK", "Canara Bank"),
        ("INDUSIND BANK", "IndusInd Bank"),
        ("YES BANK", "Yes Bank"),
        ("IDFC FIRST", "IDFC FIRST Bank"),
        ("UNION BANK", "Union Bank of India"),
        ("FEDERAL BANK", "Federal Bank"),
        ("BANDHAN BANK", "Bandhan Bank"),
        ("AU SMALL FINANCE", "AU Small Finance Bank"),
        ("RBL BANK", "RBL Bank"),
        ("INDIAN BANK", "Indian Bank"),
    ]
    upper_head = text[:2000].upper()
    for kw, label in bank_keywords:
        if kw in upper_head:
            meta["bank_name"] = label
            break

    return meta
