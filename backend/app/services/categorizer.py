"""Rule-based and pattern-aware Indian bank transaction categorisation engine."""

import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple
from app.utils.formatters import parse_indian_date

# All canonical categories supported by the system
CREDIT_CATEGORIES = [
    "SALARY",
    "BUSINESS_INCOME",
    "RENTAL_INCOME",
    "PENSION",
    "OTHER_REGULAR_INCOME",
    "INTERNAL_TRANSFER",
    "CASH_DEPOSIT",
    "REFUND",
    "UNCLASSIFIED_CREDIT",
]

DEBIT_CATEGORIES = [
    "HOME_LOAN_EMI",
    "PERSONAL_LOAN_EMI",
    "VEHICLE_LOAN_EMI",
    "OTHER_LOAN_EMI",
    "RENT",
    "UTILITIES",
    "INSURANCE",
    "SHOPPING",
    "FOOD_GROCERIES",
    "FUEL_TRANSPORT",
    "EDUCATION",
    "CASH_WITHDRAWAL",
    "CREDIT_CARD_PAYMENT",
    "INVESTMENTS",
    "INTERNAL_TRANSFER",
    "BANK_CHARGES",
    "RETURN_FAILURE",
    "OTHER_EXPENSE",
]

ALL_CATEGORIES = sorted(set(CREDIT_CATEGORIES + DEBIT_CATEGORIES))

# Regex rules ordered from highest specificity to lowest
RETURN_PATTERNS = [
    (r"\b(NACH\s*(?:RET(?:URN)?|RTN|BOUNCE|REJECT|FAIL))", "NACH Return"),
    (r"\b(ECS\s*(?:RET(?:URN)?|RTN|BOUNCE|REJECT|FAIL))", "ECS Return"),
    (r"\b(ACH\s*(?:RET(?:URN)?|RTN|BOUNCE|REJECT|FAIL))", "ACH Return"),
    (r"\b(CH(?:E?Q(?:UE)?)?\s*(?:RET(?:URN)?|RTN|BOUNCE|DISHONOU?R))", "Cheque Bounce"),
    (r"\b(INSUFFICIENT\s*(?:FUNDS?|BAL(?:ANCE)?)|FUNDS?\s*INSUFFICIENT)", "Insufficient Funds"),
    (r"\b(INWARD\s*CH(?:E?Q(?:UE)?)?\s*RET|OUTWARD\s*CH(?:E?Q(?:UE)?)?\s*RET)", "Cheque Return"),
    (r"\b(AUTO[\s\-]?DEBIT\s*(?:FAIL|RET|REJECT)|SI\s*(?:FAIL|REJECT|RETURN))", "Auto-Debit Failure"),
    (r"\b(ECS\s*/?\s*NACH\s*RETURN\s*CHG|RETURN\s*CH(?:A?R)?G(?:ES)?|BOUNCE\s*CH(?:A?R)?G(?:ES)?|CHQ\s*RTN\s*CHG)", "Return Charge"),
    (r"\b(REV(?:ERSAL)?\s*.*(?:EMI|NACH|ECS|ACH|FAILED)|FAILED\s*PAYMENT\s*REV)", "Payment Reversal"),
]

INTERNAL_TRANSFER_PATTERNS = [
    r"\bSELF\s*(?:TRF|TRANSFER|A/C|ACCOUNT)?\b",
    r"\bOWN\s*A/C\b",
    r"\bTRANSFER\s*(?:TO|FROM)\s*SELF\b",
    r"\bINTER[\s\-]?ACCOUNT\b",
    r"\bSWEEP\s*(?:IN|OUT|TRF|TRANSFER)\b",
    r"\bFD\s*(?:AUTO\s*)?(?:SWEEP|CLOSURE|MATURITY)\b",
    r"\bMOD\s*TRANSFER\b",
]

CREDIT_RULES: List[Tuple[str, str, float]] = [
    (r"\b(SALARY|SAL\s*CR|PAYROLL|SAL\s*FOR|STIPEND|NEFT\s+SAL|MONTHLY\s*SAL)\b", "SALARY", 0.94),
    (r"\b(PENSION|PPO|EPFO\s*PENSION|FAMILY\s*PENSION|SUPERANNUATION)\b", "PENSION", 0.93),
    (r"\b(RENT(?:AL)?\s*(?:RECD|RECEIVED|INCOME|CR)?|LEASE\s*RENT|HOUSE\s*RENT\s*CR)\b", "RENTAL_INCOME", 0.88),
    (r"\b(CASH\s*DEP(?:OSIT)?|CDM\s*DEP|CAM\s*DEP|BY\s*CASH|CASH\s*CR|CSH\s*DEP|BNA\s*DEP)\b", "CASH_DEPOSIT", 0.95),
    (r"\b(REFUND|CASHBACK|REVERSAL|REV\b|CHARGEBACK|SUBSIDY|IT\s*REFUND|INCOME\s*TAX\s*REFUND)\b", "REFUND", 0.88),
    (r"\b(INVOICE|INV\s*#?\d|CLIENT\s*PAY|RAZORPAY|PAYU|STRIPE|PHONEPE\s*MERCHANT|BHARATPE|PAYTM\s*MERCHANT|POS\s*SETTLEMENT|MERCHANT\s*SETTLE|SALES|BUSINESS|CONSULTANCY|RETAINERSHIP|COMMISSION|DIVIDEND|INTEREST\s*(?:PAID|CR)|INT\.\s*PD)\b", "BUSINESS_INCOME", 0.84),
]

DEBIT_RULES: List[Tuple[str, str, float]] = [
    (r"\b(HOME\s*LOAN|HOUSING\s*LOAN|HL\s*EMI|AAVAS\s*(?:FIN|HOUSING)|HDFC\s*LTD\s*HL|LIC\s*HFL|PNB\s*HOUSING|GRUH|CAN\s*FIN|INDIABULLS\s*HOUSING|DEWAN\s*HOUSING)\b", "HOME_LOAN_EMI", 0.94),
    (r"\b(PERSONAL\s*LOAN|PL\s*EMI|INSTA\s*LOAN|BAJAJ\s*FIN(?:SERV|ANCE)?|TATA\s*CAP(?:ITAL)?|HERO\s*FINCORP|FULLERTON|SMFG|KREDITBEE|MONEYVIEW|NAVI\s*FIN|IDFC\s*FIRST\s*LOAN)\b", "PERSONAL_LOAN_EMI", 0.90),
    (r"\b(AUTO\s*LOAN|CAR\s*LOAN|VEHICLE\s*LOAN|TWO\s*WHEELER\s*LOAN|BIKE\s*LOAN|VL\s*EMI|MARUTI\s*FIN|CHOLA(?:MANDALAM)?\s*FIN|SHRIRAM\s*TRANS|MAHINDRA\s*FIN)\b", "VEHICLE_LOAN_EMI", 0.92),
    (r"\b(EMI|LOAN\s*(?:REPAY|REC|RECOVERY|EMI|A/C)|NACH\s*.*(?:FIN|LOAN|CREDIT|CAP|NBFC|EMI)|ECS\s*.*(?:FIN|LOAN|EMI)|ACH\s*(?:DR|D).*?(?:FIN|LOAN|EMI|BANK\s*LOAN|HDFC\s*LOAN|ICICI\s*LOAN|SBI\s*LOAN|AXIS\s*LOAN|KOTAK\s*LOAN|NBFC)|L&T\s*FIN|MUTHOOT|MANAPPURAM|PIRAMAL\s*FIN)\b", "OTHER_LOAN_EMI", 0.85),
    (r"\b(ATM\s*(?:WDL|WITHDRAWAL|CASH)|CASH\s*(?:WDL|WITHDRAWAL)|NFS[\s/]ATM|CWDR|SELF\s*CHQ\s*CASH|TO\s*CASH)\b", "CASH_WITHDRAWAL", 0.96),
    (r"\b(CREDIT\s*CARD|CC\s*(?:PAY|BILL|PAYMENT)|CRED\b|CARD\s*PAYMENT|SBI\s*CARD|HDFC\s*CARD|ICICI\s*CARD|AXIS\s*CARD|AMEX)\b", "CREDIT_CARD_PAYMENT", 0.92),
    (r"\b(RENT(?:AL)?|HOUSE\s*RENT|LANDLORD|TO\s*RENT|NOBROKER\s*RENT)\b", "RENT", 0.89),
    (r"\b(ELECTRIC(?:ITY)?|BESCOM|JVVNL|AVVNL|JDVVNL|TATA\s*POWER|ADANI\s*POWER|BSES|MSEDCL|CESC|WATER\s*BILL|GAS\s*BILL|IGL|MGL|INDANE|HP\s*GAS|BHARAT\s*GAS|BROADBAND|AIRTEL|JIO|VI\s*POSTPAID|ACT\s*FIBERNET|WIFI|TELECOM|MOBILE\s*BILL|UTILITY|BBPS)\b", "UTILITIES", 0.88),
    (r"\b(LIC\b|INSURANCE|HDFC\s*LIFE|ICICI\s*PRU|SBI\s*LIFE|MAX\s*LIFE|BAJAJ\s*ALLIANZ|STAR\s*HEALTH|CARE\s*HEALTH|NIVA\s*BUPA|DIGIT\s*INS|ACKO|POLICYBAZAAR|TATA\s*AIA|PREMIUM)\b", "INSURANCE", 0.90),
    (r"\b(SIP\b|MUTUAL\s*FUND|ZERODHA|GROWW|UPSTOX|ANGEL\s*ONE|KUVERA|COIN\b|CAMS|KFINTECH|PPF\b|NPS\b|FD\s*OPEN|FIXED\s*DEPOSIT|RD\s*INSTALLMENT|RECURRING\s*DEP|ETF|SHARES|STOCK|DEMAT|EQUITY|SGB|NSC)\b", "INVESTMENTS", 0.90),
    (r"\b(SCHOOL|COLLEGE|UNIVERSITY|TUITION|FEES?|EDUCATION|BYJUS|UNACADEMY|COURSERA|UDEMY|COACHING|ALLEN|AAKASH|HOSTEL)\b", "EDUCATION", 0.89),
    (r"\b(PETROL|DIESEL|FUEL|HPCL|BPCL|IOCL|INDIAN\s*OIL|SHELL|UBER|OLA|RAPIDO|METRO|IRCTC|RAILWAY|INDIGO|AIR\s*INDIA|MAKEMYTRIP|FASTAG|TOLL|PARKING|CAB|AUTO)\b", "FUEL_TRANSPORT", 0.87),
    (r"\b(SWIGGY|ZOMATO|BIGBASKET|BLINKIT|ZEPTO|INSTAMART|DMART|RELIANCE\s*SMART|MORE\s*MEGA|GROCERY|SUPERMARKET|RESTAURANT|CAFE|STARBUCKS|DOMINOS|MCDONALD|KFC|FOOD|DINING|HALDIRAM|BAKERY|DAIRY)\b", "FOOD_GROCERIES", 0.87),
    (r"\b(AMAZON|FLIPKART|MYNTRA|AJIO|MEESHO|NYKAA|TATA\s*CLIQ|CROMA|RELIANCE\s*DIGITAL|DECATHLON|IKEA|SHOPPERS\s*STOP|WESTSIDE|PANTALOONS|ZUDIO|MALL|RETAIL|APPAREL|ELECTRONICS)\b", "SHOPPING", 0.85),
    (r"\b(SMS\s*CH(?:A?R)?G|MIN(?:IMUM)?\s*BAL\s*CH(?:A?R)?G|MAINT(?:ENANCE)?\s*CH(?:A?R)?G|ANNUAL\s*FEE|DEBIT\s*CARD\s*FEE|PENAL\s*CH(?:A?R)?G|SERVICE\s*CH(?:A?R)?G|GST\s*ON\s*CHG|IMPS\s*CHG|BANK\s*CH(?:A?R)?G|FOLIO\s*CHG|LOCKER\s*RENT)\b", "BANK_CHARGES", 0.89),
]


def detect_return_failure(narration: str) -> Optional[str]:
    """Return the failure type label if narration indicates a bounce/return/failed payment."""
    upper = (narration or "").upper()
    for pat, label in RETURN_PATTERNS:
        if re.search(pat, upper):
            return label
    return None


def _is_internal_transfer(narration: str, holder_name: Optional[str] = None) -> bool:
    upper = (narration or "").upper()
    if any(re.search(p, upper) for p in INTERNAL_TRANSFER_PATTERNS):
        return True
    if holder_name and len(holder_name.strip()) >= 5:
        tokens = [t.upper() for t in holder_name.split() if len(t) >= 3]
        if len(tokens) >= 2 and all(t in upper for t in tokens[:2]):
            if re.search(r"\b(NEFT|IMPS|RTGS|UPI|TRF|TRANSFER)\b", upper):
                return True
    return False


def categorize_single_transaction(
    tx: Dict[str, Any], holder_name: Optional[str] = None
) -> Tuple[str, Optional[str], float]:
    narration = (tx.get("narration") or "").strip()
    upper = narration.upper()
    debit = float(tx.get("debit") or 0.0)
    credit = float(tx.get("credit") or 0.0)
    is_credit = credit > debit

    # Return/bounce check (avoid tagging loan repayments unless clearly failed/returned)
    return_label = detect_return_failure(narration)
    if return_label:
        # Return charges vs actual returned payment are kept distinct via sub_category
        if re.search(r"(CH(?:A?R)?G(?:ES)?|FEE|PENAL)", upper):
            return "BANK_CHARGES", f"Return Charge ({return_label})", 0.91
        return "RETURN_FAILURE", return_label, 0.92

    # Internal/self-transfer check (applies to both credits and debits)
    if _is_internal_transfer(narration, holder_name):
        return "INTERNAL_TRANSFER", "Self/Own Account Transfer", 0.86

    if is_credit:
        for pat, cat, conf in CREDIT_RULES:
            if re.search(pat, upper):
                return cat, None, conf
        # Regular cheque/NEFT/RTGS credit without clear category stays unclassified
        return "UNCLASSIFIED_CREDIT", None, 0.55

    for pat, cat, conf in DEBIT_RULES:
        if re.search(pat, upper):
            return cat, None, conf

    return "OTHER_EXPENSE", None, 0.60


def categorize_transactions(
    transactions: List[Dict[str, Any]],
    holder_name: Optional[str] = None,
    preserve_manual_edits: bool = True,
) -> List[Dict[str, Any]]:
    """Categorize all transactions and boost recurring unclassified credits."""
    for tx in transactions:
        if preserve_manual_edits and tx.get("is_edited"):
            continue
        cat, sub, rule_conf = categorize_single_transaction(tx, holder_name=holder_name)
        tx["category"] = cat
        tx["sub_category"] = sub
        # Blend extraction confidence with rule confidence
        ext_conf = float(tx.get("confidence", 0.85) or 0.85)
        tx["confidence"] = round(min(ext_conf, rule_conf) if ext_conf < 0.7 else (ext_conf * 0.4 + rule_conf * 0.6), 2)

    # Secondary pass: detect recurring monthly credits with similar amount & counterparty
    _promote_recurring_income(transactions, preserve_manual_edits=preserve_manual_edits)
    return transactions


def _promote_recurring_income(transactions: List[Dict[str, Any]], preserve_manual_edits: bool = True):
    groups = defaultdict(list)
    for tx in transactions:
        if tx.get("transaction_type") != "CREDIT":
            continue
        if preserve_manual_edits and tx.get("is_edited"):
            continue
        if tx.get("category") != "UNCLASSIFIED_CREDIT":
            continue
        cp = (tx.get("counterparty") or "").strip().upper()
        if len(cp) < 3:
            continue
        amt = float(tx.get("credit") or 0.0)
        if amt < 2000:
            continue
        groups[cp].append(tx)

    for cp, items in groups.items():
        if len(items) < 2:
            continue
        dates = sorted([d for d in (parse_indian_date(i.get("transaction_date")) for i in items) if d])
        if len(dates) < 2:
            continue
        months = {(d.year, d.month) for d in dates}
        amounts = [float(i.get("credit") or 0.0) for i in items]
        avg_amt = sum(amounts) / len(amounts)
        max_dev = max(abs(a - avg_amt) / avg_amt for a in amounts) if avg_amt > 0 else 1.0
        if len(months) >= 2 and max_dev <= 0.20:
            for item in items:
                item["category"] = "OTHER_REGULAR_INCOME"
                item["sub_category"] = "Recurring Credit Pattern"
                item["confidence"] = max(float(item.get("confidence", 0.6)), 0.76)
