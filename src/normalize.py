"""Normalize congressional trade disclosures from multiple sources into one CSV.

Each source gets an adapter that yields dicts with the COLUMNS keys below.
Add adapters as you collect raw data into data/raw/.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "trades.csv"

COLUMNS = [
    "member", "chamber", "party", "state", "transaction_date", "disclosure_date",
    "ticker", "asset_name", "type", "amount_range", "source", "source_url",
]


def adapter_example_csv(path):
    """Example adapter: reads a CSV whose headers already match COLUMNS."""
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row["source"] = path.stem
            yield {c: row.get(c, "") for c in COLUMNS}


ADAPTERS = {
    # "house_ptr_pdf": adapter_house_ptr_pdf,   # TODO
    # "senate_efd": adapter_senate_efd,         # TODO
    "csv": adapter_example_csv,
}


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        key = (r["member"], r["transaction_date"], r["ticker"], r["type"], r["amount_range"])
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
