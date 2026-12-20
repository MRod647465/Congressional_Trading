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


TRADE_RE = re.compile(
    r"(?P<type>S \(partial\)|S \(full\)|S|P|E)\s+"
    r"(?P<tdate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<ndate>\d{2}/\d{2}/\d{4})\s+"
    r"(?P<amount>\$[\d,]+(?:\s*-\s*(?:\$[\d,]+)?)?|Over \$[\d,]+)\s*$"
)
NOTE_RE = re.compile(r"^F\s*S\s*:|^S\s*O\s*:|^L\s*:|^I\s+V\s+D|^C\s+S|^I\s+P\s+O")
MONEY_RE = re.compile(r"\$[\d,]+")


def parse_text(text, doc_id):
    """Parse extracted report text.

    pdfplumber puts each trade's type, dates and amount on one line, with the
    asset name before them and sometimes after (wrapped). Notes ("F S:", "S O:")
    follow each row and mark its end.
    """
    # pdfplumber pads some spaces with NUL characters; replace them before matching
    text = text.replace("\x00", " ")
    name = NAME_RE.search(text)
    district = DISTRICT_RE.search(text)
    member = name.group(1).strip() if name else ""
    state = district.group(1) if district else ""

    lines = [re.sub(r"\s+", " ", l).strip() for l in text.splitlines() if l.strip()]
    # skip the header block: start after the line that ends the table header
    begin = 0
    for idx, l in enumerate(lines):
        if l.startswith("ID Owner"):
            begin = idx + 1
            while begin < len(lines) and not lines[begin].endswith("$200?"):
                begin += 1
            begin += 1
            break
    rows, pending = [], None

    def finish(row):
        if row is None:
            return
        asset = " ".join(row.pop("_asset")).strip()
        owner_code = None
        om = re.match(r"^(SP|DC|JT)\s+(.*)$", asset)
        if om:
            owner_code, asset = om.group(1), om.group(2)
        code = CODE_RE.search(asset)
        ticker_m = TICKER_RE.search(asset)
        row.update({
            "owner": OWNER.get(owner_code or "", "Self"),
            "ticker": ticker_m.group(1) if ticker_m else "",
            "asset_name": clean_asset(CODE_RE.sub("", asset)),
            "asset_type": ASSET_TYPE.get(code.group(1) if code else "", "Other"),
        })
        rows.append(row)

    i = begin
    while i < len(lines):
        line = lines[i]
        m = TRADE_RE.search(line)
        if m and not NOTE_RE.match(line):
            finish(pending)
            prefix = line[: m.start()].strip()
            ttype = m.group("type")
            amount = m.group("amount")
            pending = {
                "member": member, "chamber": "House", "party": "", "state": state,
                "transaction_date": m.group("tdate"), "disclosure_date": m.group("ndate"),
                "type": TYPE.get(ttype[0], ttype) + (" (Partial)" if "partial" in ttype else ""),
                "option_type": "", "strike_price": "", "expiry": "",
                "amount_range": amount, "_amount_open": amount.rstrip().endswith("-"),
                "_asset": [prefix] if prefix else [],
                "source": f"house_ptr_{doc_id}", "official": "yes",
                "source_url": f"https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/2026/{doc_id}.pdf",
            }
        elif NOTE_RE.match(line):
            finish(pending)
            pending = None
        elif pending is not None:
            if pending.get("_amount_open"):
                mm = MONEY_RE.search(line)
                if mm:
                    pending["amount_range"] = pending["amount_range"].rstrip() + " " + mm.group(0)
                    pending["_amount_open"] = False
                    before = line[: mm.start()].strip()
                    if before:
                        pending["_asset"].append(before)
                    i += 1
                    continue
            pending["_asset"].append(line)
        i += 1
    finish(pending)
    for r in rows:
        r.pop("_amount_open", None)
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
