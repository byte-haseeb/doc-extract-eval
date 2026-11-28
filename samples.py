"""A small labelled set of synthetic invoices.

Every company, number and amount here is made up. The documents are
deliberately uneven: different labels and date formats, decimal commas,
a missing total, an OCR typo, a line that doesn't add up. That's what
real supplier documents look like.
"""

SAMPLES = [
    {
        "id": "s01-clean-usd",
        "text": """NORTHWIND TRADERS LTD
12 Harbour Road, Bristol

INVOICE
Invoice No: NW-2026-0142
Invoice Date: 2026-03-14
Bill To: Contoso Retail

Description            Qty   Unit price   Amount
Office chairs          4     120.00       480.00
Standing desk          1     350.00       350.00

Subtotal: USD 830.00
VAT (20%): USD 166.00
Total: USD 996.00
""",
        "expected": {
            "invoice_number": "NW-2026-0142", "invoice_date": "2026-03-14",
            "supplier": "Northwind Traders Ltd", "currency": "USD",
            "subtotal": "830.00", "tax": "166.00", "total": "996.00",
        },
    },
    {
        "id": "s02-decimal-comma-eur",
        "text": """Rechnung / Invoice
From: Kessler Maschinenbau GmbH
Invoice #: KM-88213
Date: 03.02.2026
Customer: Fabrikam AG

Item | Qty | Unit price | Amount
Hydraulic pump | 2 | 1.250,00 | 2.500,00
Service visit | 1 | 180,00 | 180,00

Net total: 2.680,00 EUR
VAT 19%: 509,20 EUR
Total due: 3.189,20 EUR
""",
        "expected": {
            "invoice_number": "KM-88213", "invoice_date": "2026-02-03",
            "supplier": "Kessler Maschinenbau GmbH", "currency": "EUR",
            "subtotal": "2680.00", "tax": "509.20", "total": "3189.20",
        },
    },
    {
        "id": "s03-total-cut-off",
        "text": """Brightline Print Co.
Invoice number: BP/2026/077
Issue date: March 9, 2026

Description            Qty   Unit price   Amount
Business cards         500   0.12         60.00
Flyers A5              1000  0.08         80.00

Subtotal               £140.00
Tax (20%)              £28.00
""",
        "expected": {
            "invoice_number": "BP/2026/077", "invoice_date": "2026-03-09",
            "supplier": "Brightline Print Co.", "currency": "GBP",
            "subtotal": "140.00", "tax": "28.00", "total": "168.00",
        },
    },
    {
        "id": "s04-no-tax-line-pkr",
        "text": """TAX INVOICE
Supplier: Indus Cloud Services (Pvt) Ltd
Bill No. ICS-5531
Dated: 21/01/2026

Description | Qty | Unit price | Amount
Managed Kubernetes (monthly) | 1 | 85,000.00 | 85,000.00
Support hours | 10 | 4,500.00 | 45,000.00

Sub-total: PKR 130,000.00
Total: PKR 153,400.00
""",
        "expected": {
            "invoice_number": "ICS-5531", "invoice_date": "2026-01-21",
            "supplier": "Indus Cloud Services (Pvt) Ltd", "currency": "PKR",
            "subtotal": "130000.00", "tax": "23400.00", "total": "153400.00",
        },
    },
    {
        "id": "s05-unusual-labels-aed",
        "text": """Gulf Fresh Foods LLC
Ref: GFF-INV-9920
Date: 14th March 2026
Bill to: Northwind Cafe

Item                 Qty   Price    Total
Olive oil 5L         6     95.00    570.00
Basmati rice 10kg    4     82.50    330.00

Subtotal: AED 900.00
VAT 5%: AED 45.00
Amount due: AED 945.00
""",
        "expected": {
            "invoice_number": "GFF-INV-9920", "invoice_date": "2026-03-14",
            "supplier": "Gulf Fresh Foods LLC", "currency": "AED",
            "subtotal": "900.00", "tax": "45.00", "total": "945.00",
        },
    },
    {
        "id": "s06-no-subtotal-usd",
        "text": """INVOICE
Vendor: Pixelworks Studio
Inv #: PW-1189
Invoice date: Jan 5, 2026

Description                 Qty   Unit price   Amount
Landing page design         1     $1,800.00    $1,800.00
Illustrations               3     $150.00      $450.00

Sales tax (8%): $180.00
Grand Total: $2,430.00
""",
        "expected": {
            "invoice_number": "PW-1189", "invoice_date": "2026-01-05",
            "supplier": "Pixelworks Studio", "currency": "USD",
            "subtotal": "2250.00", "tax": "180.00", "total": "2430.00",
        },
    },
    {
        "id": "s07-ocr-typo",
        "text": """SUNRISE LOGISTICS
Invoice No. SL 20431
Date 2026-02-27

Freight Karachi-Dubai   1   2,400.00   2,400.00
Customs handling        1   350.00     350.00

Subtotal  USD 2,750.00
Tax       USD 0.00
T0tal     USD 2,750.00
""",
        "expected": {
            "invoice_number": "SL 20431", "invoice_date": "2026-02-27",
            "supplier": "Sunrise Logistics", "currency": "USD",
            "subtotal": "2750.00", "tax": "0.00", "total": "2750.00",
        },
    },
    {
        "id": "s08-currency-in-note",
        "text": """Atlas Consulting BV
Invoice number: AC-2026-015
Invoice date: 2026-01-31

Description | Qty | Unit price | Amount
Architecture review (days) | 5 | 900.00 | 4,500.00

Subtotal: EUR 4,500.00
VAT 21%: EUR 945.00
Total: EUR 5,445.00
Note: payable in EUR only; USD transfers are returned.
""",
        "expected": {
            "invoice_number": "AC-2026-015", "invoice_date": "2026-01-31",
            "supplier": "Atlas Consulting BV", "currency": "EUR",
            "subtotal": "4500.00", "tax": "945.00", "total": "5445.00",
        },
    },
    {
        "id": "s09-line-does-not-add-up",
        "text": """INVOICE
Billed by: Cedar Electrical Services
Invoice No: CES-3307
Date of issue: 12 February 2026

Description           Qty   Unit price   Amount
Cable tray (m)        40    12.50        500.00
Labour (hours)        16    45.00        702.00

Subtotal: GBP 1,202.00
VAT (20%): GBP 240.40
Total: GBP 1,442.40
""",
        "expected": {
            "invoice_number": "CES-3307", "invoice_date": "2026-02-12",
            "supplier": "Cedar Electrical Services", "currency": "GBP",
            "subtotal": "1202.00", "tax": "240.40", "total": "1442.40",
        },
    },
    {
        "id": "s10-no-table",
        "text": """Invoice
Supplier: Blue Harbor Hosting
Invoice Number: BHH-000981
Invoice Date: 2026-03-01
Monthly VPS plan (March) - USD 40.00
Subtotal: USD 40.00
Tax: USD 0.00
Total: USD 40.00
""",
        "expected": {
            "invoice_number": "BHH-000981", "invoice_date": "2026-03-01",
            "supplier": "Blue Harbor Hosting", "currency": "USD",
            "subtotal": "40.00", "tax": "0.00", "total": "40.00",
        },
    },
    {
        "id": "s11-us-date-format",
        "text": """Redwood Analytics Inc.
Invoice #: RA-7781
Date: 03/14/2026

Description            Qty   Unit price   Amount
Dashboard build        1     2,000.00     2,000.00
Data pipeline setup    1     1,500.00     1,500.00

Subtotal: $3,500.00
Tax: $0.00
Total: $3,500.00
""",
        "expected": {
            "invoice_number": "RA-7781", "invoice_date": "2026-03-14",
            "supplier": "Redwood Analytics Inc.", "currency": "USD",
            "subtotal": "3500.00", "tax": "0.00", "total": "3500.00",
        },
    },
    {
        "id": "s12-bilingual-sar",
        "text": """فاتورة ضريبية / Tax Invoice
From: Al Noor Trading Est.
Invoice No: ANT-4410
Invoice Date: 2026-02-10

Description | Qty | Unit price | Amount
Steel pipes (bundle) | 3 | 1,100.00 | 3,300.00
Delivery | 1 | 200.00 | 200.00

Subtotal: SAR 3,500.00
VAT 15%: SAR 525.00
Balance due: SAR 4,025.00
""",
        "expected": {
            "invoice_number": "ANT-4410", "invoice_date": "2026-02-10",
            "supplier": "Al Noor Trading Est.", "currency": "SAR",
            "subtotal": "3500.00", "tax": "525.00", "total": "4025.00",
        },
    },
]
