"""Normalize congressional trade disclosures from multiple sources into one CSV.

Each source gets an adapter that yields dicts with the COLUMNS keys below.
Official sources (House Clerk, Senate eFD, OGE) are marked official="yes".
Non-official sources are marked official="*" so they are visibly flagged.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "trades.csv"

COLUMNS = [
    "member", "chamber", "party", "state", "owner", "transaction_date",
    "disclosure_date", "ticker", "asset_name", "asset_type", "type",
    "option_type", "strike_price", "expiry", "amount_range",
    "source", "official", "source_url",
]

# Tickers are often written in parentheses in the asset name, e.g. "AIA Group Limited (AAGIY)".
TICKER_IN_NAME = re.compile(r"\(([A-Z]{1,5}(?:Y)?)\)")


def fill_ticker(row):
    """Use the filed ticker; if it is blank or '--', take it from the asset name."""
    t = (row.get("ticker") or "").strip()
    if t in ("", "--"):
        m = TICKER_IN_NAME.search(row.get("asset_name") or "")
        t = m.group(1) if m else ""
    row["ticker"] = t.upper()
    return row


def adapter_example_csv(path):
    """Adapter for a CSV whose headers already match COLUMNS."""
    official = "*" if path.stem.startswith("nonofficial_") else "yes"
    with open(path, newline="", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            row = {c: raw.get(c, "") for c in COLUMNS}
            row["source"] = path.stem
            row["official"] = official
            yield fill_ticker(row)


ADAPTERS = {
    # "house_ptr_pdf": adapter_house_ptr_pdf,   # TODO: needs sample filing
    # "senate_efd": adapter_senate_efd,         # TODO: needs sample filing
    "csv": adapter_example_csv,
}


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        key = (r["member"], r["owner"], r["transaction_date"], r["ticker"],
               r["asset_name"], r["type"], r["amount_range"])
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


def main():
    rows = []
    for path in sorted(RAW.glob("*.csv")):
        rows.extend(ADAPTERS["csv"](path))
    rows = dedupe(rows)
    rows.sort(key=lambda r: (r["transaction_date"], r["member"]), reverse=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
