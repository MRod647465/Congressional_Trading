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
    text = NOISE_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip(" ,")


def parse_text(text, doc_id):
    flat = re.sub(r"\s+", " ", text)
    name = NAME_RE.search(text)
    district = DISTRICT_RE.search(text)
    member = name.group(1).strip() if name else ""
    state = district.group(1) if district else ""
    rows = []
    for m in ROW_RE.finditer(flat):
        # The asset text also carries the previous row's notes, so the owner code
        # (SP/DC/JT) marks where this row's asset starts. Rows with no owner code
        # (self) are not handled yet; see the note in the test.
        asset_raw = m.group("asset")
        owner_code = None
        parts = re.split(r"\b(SP|DC|JT)\s", asset_raw)
        if len(parts) > 1:
            owner_code = parts[-2]
            asset_raw = parts[-1]
        code = CODE_RE.search(asset_raw)
        ticker_m = TICKER_RE.search(asset_raw)
        asset = clean_asset(CODE_RE.sub("", asset_raw))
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
            "asset_name": asset,
            "asset_type": ASSET_TYPE.get(code.group(1) if code else "", "Other"),
            "type": TYPE.get(ttype[0], ttype) + (" (Partial)" if "partial" in ttype else ""),
            "option_type": "",
            "strike_price": "",
            "expiry": "",
            "amount_range": m.group("amount"),
            "source": f"house_ptr_{doc_id}",
            "official": "yes",
            "source_url": f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/{doc_id}.pdf",
        })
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
