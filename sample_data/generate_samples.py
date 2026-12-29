"""Generate realistic synthetic Indian bank statements for development & testing."""

import csv
from datetime import date
from pathlib import Path
import openpyxl
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

OUT_DIR = Path(__file__).resolve().parent


def generate_hdfc_csv():
    path = OUT_DIR / "hdfc_salaried_6months.csv"
    txns = [
        # (date, narration, ref, debit, credit)
        ("01/01/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY DEC", "NEFT260101001", 0.0, 85000.0),
        ("03/01/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26010301", 24500.0, 0.0),
        ("05/01/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26010501", 8200.0, 0.0),
        ("07/01/2026", "UPI/DR/2601071122/SWIGGY FOOD ORDER/OKHDFCBANK", "UPI2601071122", 1450.0, 0.0),
        ("08/01/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26010811", 15000.0, 0.0),
        ("10/01/2026", "ATM WDL NFS/ATM JAIPUR VAISHALI NAGAR", "ATM26011001", 6000.0, 0.0),
        ("12/01/2026", "UPI/DR/2601123344/JVVNL ELECTRICITY BILL/OKAXIS", "UPI2601123344", 3200.0, 0.0),
        ("15/01/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26011501", 10000.0, 0.0),
        ("18/01/2026", "UPI/DR/2601189900/AMAZON INDIA SHOPPING/OKICICI", "UPI2601189900", 4800.0, 0.0),
        ("22/01/2026", "POS/BPCL PETROL PUMP JAIPUR", "POS26012201", 2800.0, 0.0),
        ("25/01/2026", "NEFT CR-SELF TRANSFER FROM OWN A/C ICICI", "SELF26012501", 0.0, 20000.0),
        ("28/01/2026", "UPI/DR/2601285511/DMART SUPERMARKET/OKSBI", "UPI2601285511", 4100.0, 0.0),

        ("01/02/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY JAN", "NEFT260201001", 0.0, 85000.0),
        ("03/02/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26020301", 24500.0, 0.0),
        ("05/02/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26020501", 8200.0, 0.0),
        ("06/02/2026", "NACH RETURN INSUFFICIENT FUNDS CHOLA VEHICLE LOAN", "RET26020601", 7500.0, 0.0),
        ("07/02/2026", "NACH RETURN CHARGES ECS/NACH", "CHG26020701", 590.0, 0.0),
        ("08/02/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26020811", 15000.0, 0.0),
        ("11/02/2026", "ATM WDL NFS/ATM JAIPUR MALVIYA NAGAR", "ATM26021101", 5000.0, 0.0),
        ("12/02/2026", "UPI/DR/2602123344/JVVNL ELECTRICITY BILL/OKAXIS", "UPI2602123344", 2950.0, 0.0),
        ("15/02/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26021501", 10000.0, 0.0),
        ("19/02/2026", "LIC INSURANCE PREMIUM PAYMENT", "LIC26021901", 4500.0, 0.0),
        ("21/02/2026", "UPI/CR/2602210099/AMAZON REFUND ORDER/OKICICI", "REF26022101", 0.0, 1299.0),
        ("24/02/2026", "UPI/DR/2602247711/ZOMATO FOOD DELIVERY/OKHDFCBANK", "UPI2602247711", 1680.0, 0.0),

        ("01/03/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY FEB", "NEFT260301001", 0.0, 86500.0),
        ("03/03/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26030301", 24500.0, 0.0),
        ("05/03/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26030501", 8200.0, 0.0),
        ("06/03/2026", "ACH DR CHOLA VEHICLE LOAN EMI VL3321", "ACH26030601", 7500.0, 0.0),
        ("08/03/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26030811", 15000.0, 0.0),
        ("12/03/2026", "UPI/DR/2603121122/AIRTEL BROADBAND BILL/OKAXIS", "UPI2603121122", 1179.0, 0.0),
        ("14/03/2026", "CREDIT CARD PAYMENT HDFC CARD", "CC26031401", 9200.0, 0.0),
        ("15/03/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26031501", 10000.0, 0.0),
        ("20/03/2026", "ATM WDL NFS/ATM JAIPUR TONK ROAD", "ATM26032001", 4000.0, 0.0),
        ("27/03/2026", "UPI/DR/2603274411/BIGBASKET GROCERY/OKSBI", "UPI2603274411", 3400.0, 0.0),

        ("01/04/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY MAR", "NEFT260401001", 0.0, 86500.0),
        ("03/04/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26040301", 24500.0, 0.0),
        ("05/04/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26040501", 8200.0, 0.0),
        ("06/04/2026", "ACH DR CHOLA VEHICLE LOAN EMI VL3321", "ACH26040601", 7500.0, 0.0),
        ("08/04/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26040811", 15000.0, 0.0),
        ("12/04/2026", "UPI/DR/2604123344/JVVNL ELECTRICITY BILL/OKAXIS", "UPI2604123344", 3650.0, 0.0),
        ("15/04/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26041501", 10000.0, 0.0),
        ("17/04/2026", "POS/HPCL FUEL STATION JAIPUR", "POS26041701", 3100.0, 0.0),
        ("22/04/2026", "SCHOOL FEES DPS JAIPUR", "EDU26042201", 12500.0, 0.0),
        ("26/04/2026", "UPI/DR/2604261199/FLIPKART RETAIL/OKICICI", "UPI2604261199", 5499.0, 0.0),
        ("29/04/2026", "NEFT CR-HOUSE RENT RECEIVED TENANT ROHIT", "RNT26042901", 0.0, 12000.0),

        ("01/05/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY APR", "NEFT260501001", 0.0, 86500.0),
        ("03/05/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26050301", 24500.0, 0.0),
        ("05/05/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26050501", 8200.0, 0.0),
        ("06/05/2026", "ACH DR CHOLA VEHICLE LOAN EMI VL3321", "ACH26050601", 7500.0, 0.0),
        ("08/05/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26050811", 15000.0, 0.0),
        ("11/05/2026", "ATM WDL NFS/ATM JAIPUR", "ATM26051101", 5000.0, 0.0),
        ("15/05/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26051501", 10000.0, 0.0),
        ("19/05/2026", "UPI/DR/2605190011/SWIGGY INSTAMART/OKHDFCBANK", "UPI2605190011", 2240.0, 0.0),
        ("23/05/2026", "SMS CHARGES QUARTERLY BANK", "CHG26052301", 17.70, 0.0),
        ("29/05/2026", "NEFT CR-HOUSE RENT RECEIVED TENANT ROHIT", "RNT26052901", 0.0, 12000.0),

        ("01/06/2026", "NEFT CR-HDFC0001234-AAVAS TECH SOLUTIONS PVT LTD-MONTHLY SALARY MAY", "NEFT260601001", 0.0, 86500.0),
        ("03/06/2026", "NACH DR HDFC HOME LOAN EMI HL99881234", "NACH26060301", 24500.0, 0.0),
        ("05/06/2026", "ACH DR BAJAJ FINANCE PERSONAL LOAN EMI BF4451", "ACH26060501", 8200.0, 0.0),
        ("06/06/2026", "ACH DR CHOLA VEHICLE LOAN EMI VL3321", "ACH26060601", 7500.0, 0.0),
        ("08/06/2026", "NEFT DR HOUSE RENT LANDLORD SURESH", "NEFT26060811", 15000.0, 0.0),
        ("12/06/2026", "UPI/DR/2606123344/JVVNL ELECTRICITY BILL/OKAXIS", "UPI2606123344", 4120.0, 0.0),
        ("15/06/2026", "NACH DR ZERODHA MUTUAL FUND SIP", "SIP26061501", 10000.0, 0.0),
        ("20/06/2026", "ATM WDL NFS/ATM JAIPUR", "ATM26062001", 7000.0, 0.0),
        ("25/06/2026", "UPI/DR/2606253300/DMART GROCERY/OKSBI", "UPI2606253300", 3900.0, 0.0),
        ("29/06/2026", "NEFT CR-HOUSE RENT RECEIVED TENANT ROHIT", "RNT26062901", 0.0, 12000.0),
    ]

    bal = 45000.0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["HDFC BANK LIMITED - ACCOUNT STATEMENT"])
        w.writerow(["Account Holder Name: Rajesh Sharma"])
        w.writerow(["Account No: 50100234567891"])
        w.writerow(["IFSC: HDFC0001234"])
        w.writerow(["Statement Period: 01/01/2026 to 30/06/2026"])
        w.writerow([])
        w.writerow(["Date", "Narration", "Chq./Ref.No.", "Value Date", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"])
        w.writerow(["01/01/2026", "Opening Balance", "", "01/01/2026", "", "", f"{bal:,.2f}"])
        for d, nar, ref, dr, cr in txns:
            bal = round(bal + cr - dr, 2)
            w.writerow([d, nar, ref, d, f"{dr:,.2f}" if dr else "", f"{cr:,.2f}" if cr else "", f"{bal:,.2f}"])
        w.writerow(["30/06/2026", "Closing Balance", "", "30/06/2026", "", "", f"{bal:,.2f}"])
    print(f"Created {path} ({len(txns)} txns, closing={bal:,.2f})")


def generate_icici_business_excel():
    path = OUT_DIR / "icici_business_statement.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Account Statement"

    ws.append(["ICICI BANK - CURRENT ACCOUNT STATEMENT"])
    ws.append(["Account Holder: Meera Textiles Pvt Ltd"])
    ws.append(["Account Number: 001205009876"])
    ws.append(["IFSC: ICIC0000012"])
    ws.append([])
    ws.append(["Txn Date", "Particulars", "Ref No", "Debit Amount", "Credit Amount", "Balance"])

    bal = 120000.0
    ws.append(["01-03-2026", "Opening Balance", "", None, None, bal])
    txns = [
        ("02-03-2026", "NEFT CR INVOICE #1041 SHREE GARMENTS", "INV1041", 0, 145000),
        ("04-03-2026", "CASH DEPOSIT CDM JAIPUR MARKET", "CDM001", 0, 55000),
        ("06-03-2026", "ATM CASH WITHDRAWAL SELF", "ATM301", 40000, 0),
        ("08-03-2026", "ACH DR TATA CAPITAL BUSINESS LOAN EMI", "TC301", 28500, 0),
        ("12-03-2026", "CHEQUE BOUNCE INWARD CHQ RET 445512", "CHQ445512", 35000, 0),
        ("12-03-2026", "CHQ RTN CHG INWARD RETURN CHARGES", "CHG445512", 750, 0),
        ("15-03-2026", "UPI/CR/MERCHANT SETTLEMENT BHARATPE", "BP315", 0, 62000),
        ("18-03-2026", "ATM CASH WITHDRAWAL SELF", "ATM318", 35000, 0),
        ("24-03-2026", "ELECTRICITY BILL FACTORY TATA POWER", "ELEC324", 18400, 0),
        ("03-04-2026", "NEFT CR INVOICE #1055 RAJPUTANA FABRICS", "INV1055", 0, 92000),
        ("07-04-2026", "ATM CASH WITHDRAWAL SELF", "ATM407", 50000, 0),
        ("08-04-2026", "ACH DR TATA CAPITAL BUSINESS LOAN EMI", "TC408", 28500, 0),
        ("14-04-2026", "CASH DEPOSIT BNA BRANCH", "BNA414", 0, 38000),
        ("20-04-2026", "NEFT CR RAZORPAY MERCHANT SETTLEMENT", "RZP420", 0, 74500),
        ("25-04-2026", "ATM CASH WITHDRAWAL SELF", "ATM425", 45000, 0),
        ("04-05-2026", "NEFT CR INVOICE #1069 KOTA EXPORTS", "INV1069", 0, 210000),
        ("08-05-2026", "ACH DR TATA CAPITAL BUSINESS LOAN EMI", "TC508", 28500, 0),
        ("11-05-2026", "NACH RETURN ECS FAIL SUPPLIER", "RET511", 22000, 0),
        ("12-05-2026", "ECS/NACH RETURN CHARGES", "CHG512", 590, 0),
        ("19-05-2026", "ATM CASH WITHDRAWAL SELF", "ATM519", 60000, 0),
        ("28-05-2026", "NEFT CR INVOICE #1082 SHREE GARMENTS", "INV1082", 0, 118000),
        ("05-06-2026", "NEFT CR MERCHANT SETTLEMENT PAYTM", "PTM605", 0, 48000),
        ("08-06-2026", "ACH DR TATA CAPITAL BUSINESS LOAN EMI", "TC608", 28500, 0),
        ("15-06-2026", "ATM CASH WITHDRAWAL SELF", "ATM615", 55000, 0),
    ]
    for d, nar, ref, dr, cr in txns:
        bal = round(bal + cr - dr, 2)
        ws.append([d, nar, ref, dr if dr else None, cr if cr else None, bal])
    wb.save(path)
    print(f"Created {path} ({len(txns)} txns, closing={bal:,.2f})")


def generate_sbi_pdf():
    path = OUT_DIR / "sbi_digital_statement.pdf"
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("<b>STATE BANK OF INDIA — STATEMENT OF ACCOUNT</b>", styles["Heading2"]),
        Paragraph("Account Holder Name: Vikram Verma<br/>Account No: 30981234567<br/>IFSC: SBIN0001423<br/>Branch: Malviya Nagar, Jaipur", styles["Normal"]),
        Spacer(1, 10),
    ]
    txns = [
        ("01 Apr 2026", "NEFT SALARY CREDIT INFOSYS LTD", "SBIN260401", 0.0, 62000.0),
        ("05 Apr 2026", "NACH DR LIC HOUSING LOAN EMI", "HL260405", 18500.0, 0.0),
        ("09 Apr 2026", "UPI/DR/SWIGGY DINING/OKSBI", "UPI260409", 980.0, 0.0),
        ("12 Apr 2026", "ELECTRICITY BILL BESCOM", "UTIL260412", 2150.0, 0.0),
        ("18 Apr 2026", "ATM WDL CASH SBI ATM", "ATM260418", 5000.0, 0.0),
        ("22 Apr 2026", "CREDIT CARD PAYMENT SBI CARD", "CC260422", 6400.0, 0.0),
        ("01 May 2026", "NEFT SALARY CREDIT INFOSYS LTD", "SBIN260501", 0.0, 62000.0),
        ("05 May 2026", "NACH DR LIC HOUSING LOAN EMI", "HL260505", 18500.0, 0.0),
        ("10 May 2026", "HOUSE RENT PAYMENT", "RNT260510", 11000.0, 0.0),
        ("15 May 2026", "MUTUAL FUND SIP GROWW", "SIP260515", 8000.0, 0.0),
        ("24 May 2026", "POS/IOCL PETROL PUMP", "POS260524", 2400.0, 0.0),
        ("01 Jun 2026", "NEFT SALARY CREDIT INFOSYS LTD", "SBIN260601", 0.0, 62000.0),
        ("05 Jun 2026", "NACH DR LIC HOUSING LOAN EMI", "HL260605", 18500.0, 0.0),
        ("11 Jun 2026", "AIRTEL BROADBAND BILL", "UTIL260611", 999.0, 0.0),
        ("19 Jun 2026", "ATM WDL CASH SBI ATM", "ATM260619", 4000.0, 0.0),
    ]
    bal = 28500.0
    data = [["Txn Date", "Description", "Ref No.", "Debit", "Credit", "Balance"]]
    data.append(["01 Apr 2026", "Opening Balance", "", "", "", f"{bal:,.2f}"])
    for d, nar, ref, dr, cr in txns:
        bal = round(bal + cr - dr, 2)
        data.append([d, nar, ref, f"{dr:,.2f}" if dr else "", f"{cr:,.2f}" if cr else "", f"{bal:,.2f}"])

    tbl = Table(data, colWidths=[24 * mm, 66 * mm, 24 * mm, 22 * mm, 22 * mm, 24 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F294A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(tbl)
    doc.build(story)
    print(f"Created {path} ({len(txns)} txns, closing={bal:,.2f})")


def generate_edge_case_csv():
    path = OUT_DIR / "edge_case_discrepancy.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Date", "Description", "Debit", "Credit", "Balance"])
        w.writerow(["01/05/2026", "NEFT SALARY CREDIT ACME", "", "50000.00", "60000.00"])
        w.writerow(["01/05/2026", "NEFT SALARY CREDIT ACME", "", "50000.00", "60000.00"])  # Duplicate
        w.writerow(["05/05/2026", "EMI HDFC HOME LOAN", "15000.00", "", "42000.00"])  # Balance discrepancy (should be 45000)
        w.writerow(["BAD_DATE", "UNKNOWN DEBIT ENTRY", "1000.00", "", "41000.00"])  # Invalid date
    print(f"Created {path}")


if __name__ == "__main__":
    generate_hdfc_csv()
    generate_icici_business_excel()
    generate_sbi_pdf()
    generate_edge_case_csv()
