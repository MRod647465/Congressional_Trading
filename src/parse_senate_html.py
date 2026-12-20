"""Parse Senate periodic transaction report pages saved as HTML.

How to use: open a Senate eFD report in your browser, use File > Save Page As
(or Save as HTML), and put the file in data/senate_html/ and commit it. The filename without
.html is used as the member name, e.g. "Jane Doe.html".
Output goes to data/raw/senate_ptr_parsed.csv, picked up by normalize.py.
"""
import csv
import re
from io import StringIO
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "senate_html"
OUT = ROOT / "data" / "raw" / "senate_ptr_parsed.csv"

COLUMNS = [
    "member", "chamber", "party", "state", "owner", "transaction_date",
    "disclosure_date", "ticker", "asset_name", "asset_type", "type",
    "option_type", "strike_price", "expiry", "amount_range",
    "source", "official", "source_url",
]

# Header names as they appear on the Senate report tables.
WANT = {
    "transaction date": "transaction_date", "owner": "owner", "ticker": "ticker",
    "asset name": "asset_name", "asset type": "asset_type", "type": "type",
    "amount": "amount_range", "comment": "comment",
}


def clean(v):
    if pd.isna(v):
        return ""
    v = str(v).strip()
    return "" if v in ("--", "nan") else v


def parse_file(path):
    member = path.stem
    rows = []
    for table in pd.read_html(StringIO(path.read_text(encoding="utf-8", errors="ignore"))):
        cols = {str(c).strip().lower(): c for c in table.columns}
        if "transaction date" not in cols or "asset name" not in cols:
            continue
        for _, r in table.iterrows():
            out = {c: "" for c in COLUMNS}
            for key, field in WANT.items():
                if key in cols:
                    out[field] = clean(r[cols[key]])
            if not out["transaction_date"]:
                continue
            out.update({
                "member": member, "chamber": "Senate", "owner": out["owner"] or "Self",
                "ticker": out["ticker"].upper(),
                "type": out["type"],
                "source": f"senate_ptr_{path.stem}", "official": "yes",
                "source_url": "",
            })
            # Option rows show the option type, strike and expiry in the asset name.
            m = re.search(r"Option Type:\s*(Call|Put)", out["asset_name"], re.I)
            if m:
                out["option_type"] = m.group(1).title()
            m = re.search(r"Strike price:\s*\$?([\d.,]+)", out["asset_name"], re.I)
            if m:
                out["strike_price"] = m.group(1)
            m = re.search(r"Expires:\s*([\d-]+)", out["asset_name"], re.I)
            if m:
                out["expiry"] = m.group(1)
            rows.append(out)
    return rows


def main():
    all_rows = []
    files = sorted(RAW.glob("*.html"))
    for f in files:
        all_rows.extend(parse_file(f))
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(all_rows)
    print(f"Parsed {len(all_rows)} Senate trades from {len(files)} files")


if __name__ == "__main__":
    main()
