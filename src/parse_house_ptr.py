"""Parse House Periodic Transaction Report PDFs into rows for normalize.py.

Writes data/raw/house_ptr_parsed.csv (picked up by normalize.py as an official source).
Capital-gains checkboxes are not in the extracted text, so that column stays blank.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_PDFS = ROOT / "data" / "raw" / "house"
OUT = ROOT / "data" / "raw" / "house_ptr_parsed.csv"

COLUMNS = [
    "member", "chamber", "party", "state", "owner", "transaction_date",
    "disclosure_date", "ticker", "asset_name", "asset_type", "type",
    "option_type", "strike_price", "expiry", "amount_range",
    "source", "official", "source_url",
]

OWNER = {"SP": "Spouse", "DC": "Dependent Child", "JT": "Joint"}
ASSET_TYPE = {"ST": "Stock", "GS": "Government Security", "OP": "Stock Option", "OT": "Other"}
TYPE = {"S": "Sale", "P": "Purchase", "E": "Exchange"}

NAME_RE = re.compile(r"Name:\s*(.+)")
DISTRICT_RE = re.compile(r"State/District:\s*([A-Z]{2})(\d+|\d{2}|AL)")
ROW_RE = re.compile(
    r"(?P<asset>.+?)\s+"
    r"(?P<type>S \(partial\)|S \(full\)|S|P|E)\s+"
    r"(?P<tdate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<ndate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<amount>(?:Over )?\$[\d,]+(?:\s*-\s*\$[\d,]+)?)"
)
TICKER_RE = re.compile(r"\(([A-Z]{1,5})\)")
CODE_RE = re.compile(r"\[([A-Z]{2})\]")
NOISE_RE = re.compile(r"(FILING STATUS:.*|SUBHOLDING OF:.*|\bDESCRIPTION:.*)$", re.IGNORECASE)


def clean_asset(text):
    text = re.sub(r"\s+", " ", text).strip(" ,")
    return text


TRADE_LINE = re.compile(
    r"^(?P<type>S \(partial\)|S \(full\)|S|P|E)\s+"
    r"(?P<tdate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<ndate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<amount>.+)$"
)
NOTE_LINE = re.compile(r"^(F S:|S O:|S C:|L:)")
HEADER_LINE = re.compile(r"^(ID Owner|Transactions|Filer Information|Name:|Status:|State/District:|Transaction Type)")


def parse_text(text, doc_id):
    """Walk the report line by line.

    Each row is: asset lines, then a trade line (type, dates, amount), then
    note lines (F S: / S O:). Asset lines sit between the previous row's notes
    and this row's trade line, so we collect them in a buffer and reset it
    at each note line.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    name = NAME_RE.search(text)
    district = DISTRICT_RE.search(text)
    member = name.group(1).strip() if name else ""
    state = district.group(1) if district else ""
    rows, buf, i = [], [], 0
    while i < len(lines):
        line = lines[i]
        if HEADER_LINE.match(line):
            buf = []
        elif TRADE_LINE.match(line):
            m = TRADE_LINE.match(line)
            amount = m.group("amount")
            if amount.rstrip().endswith("-") and i + 1 < len(lines):
                i += 1
                amount = amount + " " + lines[i]
            asset_text = " ".join(buf)
            owner_code = None
            om = re.match(r"^(SP|DC|JT)\s+(.*)$", asset_text)
            if om:
                owner_code, asset_text = om.group(1), om.group(2)
            code = CODE_RE.search(asset_text)
            ticker_m = TICKER_RE.search(asset_text)
            ttype = m.group("type")
            rows.append({
                "member": member,
                "chamber": "House",
                "party": "",
                "state": state,
                "owner": OWNER.get(owner_code or "", "Self"),
                "transaction_date": m.group("tdate"),
                "disclosure_date": m.group("ndate"),
                "ticker": ticker_m.group(1) if ticker_m else "",
                "asset_name": clean_asset(CODE_RE.sub("", asset_text)),
                "asset_type": ASSET_TYPE.get(code.group(1) if code else "", "Other"),
                "type": TYPE.get(ttype[0], ttype) + (" (Partial)" if "partial" in ttype else ""),
                "option_type": "",
                "strike_price": "",
                "expiry": "",
                "amount_range": re.sub(r"\s+", " ", amount).strip(),
                "source": f"house_ptr_{doc_id}",
                "official": "yes",
                "source_url": f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/{doc_id}.pdf",
            })
            buf = []
            # skip this row's note lines; they end at the next "S O:" line
            while i + 1 < len(lines) and not lines[i + 1].startswith("S O:") and not TRADE_LINE.match(lines[i + 1]):
                i += 1
            if i + 1 < len(lines) and lines[i + 1].startswith("S O:"):
                i += 1  # consume the single "S O:" line; the next row's asset starts after it
        elif NOTE_LINE.match(line):
            buf = []
        else:
            buf.append(line)
        i += 1
    return rows


def main():
    import pdfplumber  # installed in the workflow
    all_rows = []
    for pdf in sorted(RAW_PDFS.glob("*.pdf")):
        with pdfplumber.open(pdf) as doc:
            text = "\n".join((p.extract_text() or "") for p in doc.pages)
        all_rows.extend(parse_text(text, pdf.stem))
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(all_rows)
    print(f"Parsed {len(all_rows)} trades from {len(list(RAW_PDFS.glob('*.pdf')))} PDFs")


if __name__ == "__main__":
    main()
